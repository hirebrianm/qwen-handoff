"""Exercise resolver and generated child with synthetic endpoints and public data."""

import hashlib
import io
import json
import os
import ssl
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import image

MANIFEST = b'{"schemaVersion":2,"layers":[]}'
DIGEST = "sha256:" + hashlib.sha256(MANIFEST).hexdigest()
BASE = "python:3.12@" + DIGEST
ENV = dict(
    CI_PROJECT_ID="77",
    CI_DEFAULT_BRANCH="main",
    CI_COMMIT_BRANCH="main",
    CI_COMMIT_REF_PROTECTED="true",
    CI_PIPELINE_SOURCE="push",
    CI_SERVER_URL="https://ci.example.invalid",
    CI_REGISTRY="registry.example.invalid:5040",
    CI_REGISTRY_IMAGE="registry.example.invalid:5040/group/project",
    CI_API_V4_URL="https://ci.example.invalid/api/v4",
    CI_REGISTRY_USER="fixture",
    CI_REGISTRY_PASSWORD="fixture-secret",  # noqa: S106 - synthetic credentials
    CI_JOB_TOKEN="fixture-api-token",  # noqa: S106 - synthetic credentials
    CI_COMMIT_BEFORE_SHA="1" * 40,
)
TOKEN = (200, b'{"token":"fixture-token"}')
MISSING = (404, b'{"errors":[{"code":"MANIFEST_UNKNOWN"}]}')


class LifecycleTest(unittest.TestCase):
    def setUp(self):
        # Synthetic service diagnostics must not be confused with the real CI resolver.
        capture = patch("sys.stdout", new_callable=io.StringIO)
        output = capture.start()
        self.addCleanup(capture.stop)
        self.addCleanup(lambda: self.assertNotIn("fixture", output.getvalue()))
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.root)
        for name in image.INPUTS:
            path = Path(name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("FROM " + BASE + "\n")
        self.key = image.key(self.root, "amd64")
        self.approved = (200, json.dumps(dict(key=self.key, project="77", digest=DIGEST)).encode())

    def resolve(self, responses, **changes):
        with patch.object(image, "get", side_effect=responses):
            return image.resolve(ENV | changes, self.key)

    def test_inputs_and_architecture(self):
        for name in image.INPUTS:
            path = Path(name)
            data = path.read_bytes()
            path.write_bytes(data + b"#")
            self.assertNotEqual(image.key(self.root, "amd64"), self.key)
            path.write_bytes(data)
        Path("README.md").touch()
        Path("tools/image.py").touch()
        self.assertEqual(image.key(self.root, "amd64"), self.key)
        self.assertNotEqual(image.key(self.root, "arm64"), self.key)
        with self.assertRaises(ValueError):
            image.key(self.root, "incompatible")

    def test_build_once_and_reuse_after_approval(self):
        for env in ({}, {"CI_PIPELINE_SOURCE": "schedule"}):
            with patch.object(image, "get", side_effect=[self.approved, TOKEN, (200, MANIFEST)]) as get:
                self.assertEqual(image.resolve(ENV | env, self.key), DIGEST)
                self.assertTrue(
                    get.call_args_list[0].args[0].endswith("/main/raw/qa-image.json?job=select-qa")
                )
                self.assertTrue(get.call_args_list[1].args[0].startswith(ENV["CI_SERVER_URL"] + "/jwt/auth?"))
                self.assertTrue(
                    get.call_args_list[2].args[0].endswith("/group/project/qa/manifests/" + DIGEST)
                )
                self.assertEqual(get.call_args_list[2].args[1]["Authorization"], "Bearer fixture-token")
        self.assertEqual(self.resolve([(404, b"")]), "build")
        self.assertEqual(self.resolve([self.approved, TOKEN, MISSING]), "build")
        record = json.loads(self.approved[1])
        for stale in (dict(record, key="a" * 64), dict(record, project="78")):
            self.assertEqual(self.resolve([(200, json.dumps(stale).encode())]), "build")
        for bad in (
            None,
            {},
            {"key": "old"},
            dict(record, key="old"),
            dict(record, digest=None),
            dict(record, key="a" * 64, digest=None),
            dict(record, project=77),
            dict(record, extra=""),
        ):
            with self.assertRaises(ValueError):
                self.resolve([(200, json.dumps(bad).encode())])
        with self.assertRaises(ValueError):
            self.resolve([(200, b'{"key":"old",' + self.approved[1][1:])])
        for source in ("web", "schedule"):
            self.assertEqual(self.resolve([], CI_PIPELINE_SOURCE=source, QA_IMAGE_ACTION="refresh"), "build")
        with self.assertRaises(ValueError):
            self.resolve([], QA_IMAGE_ACTION="bootstrap")

    def test_only_unambiguous_registry_absence_selects_build(self):
        missing = b'{"code":"NAME_UNKNOWN","message":"absent","detail":{"name":"qa"}}'
        for body in (
            b"",
            b"{",
            b"null",
            b'{"errors":[]}',
            b'{"errors":{}}',
            b'{"errors":[null]}',
            b'{"errors":[{"message":"absent"}]}',
            b'{"errors":[{"code":"NAME_UNKNOWN","message":2}]}',
            b'{"errors":[{"code":"DENIED","code":"NAME_UNKNOWN"}]}',
            b'{"errors":[{"code":"NAME_UNKNOWN","code":"DENIED"}]}',
            b'{"errors":[{"code":"NAME_UNKNOWN","code":"NAME_UNKNOWN"}]}',
            b'{"errors":[],"errors":[' + missing + b"]}",
            b'{"errors":[{"code":"NAME_UNKNOWN","detail":{"a":1,"a":2}}]}',
            b'{"errors":[{"code":"NAME_UNKNOWN","detail":NaN}]}',
            b'{"errors":[' + missing + b',{"code":"DENIED"}]}',
            b'{"errors":[{"code":"UNAUTHORIZED"}]}',
            b'{"errors":[' + missing + b'],"error":"denied"}',
        ):
            with self.subTest(body=body), self.assertRaises((image.Unavailable, ValueError)):
                self.resolve([self.approved, TOKEN, (404, body)])
        for status in (401, 403, 500):
            with self.assertRaises(image.Unavailable):
                self.resolve([self.approved, TOKEN, (status, MISSING[1])])
        for response in (MISSING, (404, b'{"errors":[' + missing + b"]}")):
            self.assertEqual(self.resolve([self.approved, TOKEN, response]), "build")
        self.assertEqual(self.resolve([self.approved, TOKEN, (200, MANIFEST)]), DIGEST)

    def test_untrusted_never_publishes(self):
        for changes in (
            dict(CI_COMMIT_BRANCH="feature"),
            dict(CI_COMMIT_REF_PROTECTED="false"),
            dict(CI_PIPELINE_SOURCE="merge_request_event"),
            dict(CI_COMMIT_BRANCH=""),
            dict(CI_PIPELINE_SOURCE="api"),
        ):
            with self.assertRaises(ValueError):
                self.resolve([], QA_IMAGE_ACTION="refresh", **changes)
        with self.assertRaises(image.Unavailable):
            self.resolve([], CI_REGISTRY="")

    def test_service_errors_and_invalid_digest_never_mean_missing(self):
        for status in (301, 401, 403, 429, 500):
            for replies in (
                [(status, b"")],
                [self.approved, (status, b"")],
                [self.approved, TOKEN, (status, b"")],
            ):
                with self.assertRaises(image.Unavailable):
                    self.resolve(replies)
        with self.assertRaises(image.Unavailable):
            self.resolve([self.approved, TOKEN, (404, b'{"errors":[{"code":"DENIED"}]}')])
        with self.assertRaises(ValueError):
            self.resolve([self.approved, TOKEN, (200, MANIFEST + b" ")])
        with self.assertRaises(image.Unavailable):
            image.get("http://example.invalid", {})
        for error, reason in ((ssl.SSLError("bad cert"), "TLS"), (TimeoutError(), "unreachable")):
            with patch.object(image.http.client, "HTTPSConnection") as connect:
                connect.return_value.request.side_effect = error
                with self.assertRaisesRegex(image.Unavailable, reason):
                    image.get("https://example.invalid", {})

    def test_cold_child_uses_verified_digest_and_no_credentials(self):
        with patch.object(image.platform, "machine", return_value="x86_64"):
            with patch.object(image, "get", return_value=(404, b"")):
                image.main("resolve", ENV)
            with self.assertRaises(OSError):
                image.main("select", ENV)
            Path("qa-digest.txt").write_text(DIGEST)
            with patch.object(image, "get", side_effect=[TOKEN, (200, MANIFEST)]):
                image.main("select", ENV)
            for name in ("qa-plan.txt", "qa-child.yml", "qa-image.json"):
                data = Path(name).read_text()
                for secret in ("fixture", ENV["CI_REGISTRY"], "CI_REGISTRY_PASSWORD="):
                    self.assertNotIn(secret, data)
            self.assertEqual(json.loads(Path("qa-image.json").read_text())["digest"], DIGEST)
            child = json.loads(Path("qa-child.yml").read_text())["qa"]
            self.assertEqual(
                child["image"].replace("$CI_REGISTRY_IMAGE", ENV["CI_REGISTRY_IMAGE"]),
                ENV["CI_REGISTRY_IMAGE"] + "/qa@" + DIGEST,
            )
            self.assertEqual(child["script"][-1], "make qa")
            self.assertNotIn("make install-tools", child["script"])
            Path("Dockerfile.qa").write_text("different")
            with self.assertRaises(ValueError):
                image.main("select", ENV)

    def test_only_verified_digest_child_and_injection_rejection(self):
        child = image.child(ENV, DIGEST)["qa"]
        self.assertEqual(child["variables"]["QA_BASE"], "1" * 40)
        for args in ((ENV, "edge"), (ENV, None), (ENV | {"CI_COMMIT_BEFORE_SHA": "$CI_JOB_TOKEN"}, DIGEST)):
            with self.assertRaises(ValueError):
                image.child(*args)

    def test_builder_refuses_wrong_branch_before_auth(self):
        import subprocess

        script = Path(__file__).resolve().parents[1] / "tools/build-qa.sh"
        Path("qa-plan.txt").write_text(self.key + " amd64 build\n")
        p = subprocess.run(
            ["/bin/sh", script], env=dict(ENV, CI_COMMIT_BRANCH="feature"), capture_output=True
        )
        self.assertNotEqual(p.returncode, 0)
        self.assertNotIn(b"fixture-secret", p.stderr)
        Path("qa-plan.txt").write_text(self.key + " amd64 " + DIGEST + "\n")
        result = subprocess.run(["/bin/sh", script], env={}, check=True, capture_output=True)
        self.assertIn(b"No build requested", result.stdout)
