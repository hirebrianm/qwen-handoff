"""Offline assertions for the direct route and the exceptional publication handoff."""

import contextlib
import io
import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from test_image import DIGEST, ENV, image

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / ".gitlab-ci.yml").read_text()


class PipelineTest(unittest.TestCase):
    def test_routing_uses_reviewed_inputs_and_literal_digest(self):
        paths = SOURCE.split("          paths:\n")[1].split("\n\n")[0]
        self.assertEqual(tuple(line.strip()[2:] for line in paths.splitlines()), image.INPUTS)
        self.assertRegex(SOURCE, r"compare_to: '[0-9a-f]{40,64}'")
        direct = SOURCE.split("\nqa:\n")[1].split("\n\n")[0]
        self.assertRegex(direct, r'name: "\$CI_REGISTRY_IMAGE/qa@sha256:[0-9a-f]{64}"')
        self.assertIn("pull_policy: always", direct)
        self.assertIn("changes: *unpinned\n      when: never", direct)
        self.assertRegex(direct, r"image.py check [0-9a-f]{64}\n")
        self.assertTrue(direct.endswith("    - make qa"))
        self.assertNotIn("trigger:", direct)
        self.assertNotIn("install-tools", direct)
        self.assertIn("on_new_commit: interruptible", SOURCE)
        self.assertIn("interruptible: true", SOURCE)
        self.assertIn("CI_OPEN_MERGE_REQUESTS", SOURCE)
        self.assertEqual(SOURCE.count("rules: *maintenance"), 2)
        self.assertIn("resource_group: qa-image-publisher", (ROOT / ".gitlab/qa-builder.yml").read_text())

    def test_default_branch_keeps_publication_when_it_is_itself_an_mr_source(self):
        workflow = SOURCE.split("stages:")[0]
        reject, allow = workflow.split("when: never", 1)
        self.assertIn('CI_PIPELINE_SOURCE == "merge_request_event"', reject)
        self.assertIn("$CI_MERGE_REQUEST_SOURCE_BRANCH_NAME == $CI_DEFAULT_BRANCH", reject)
        self.assertIn("$CI_MERGE_REQUEST_SOURCE_PROJECT_ID == $CI_MERGE_REQUEST_TARGET_PROJECT_ID", reject)
        self.assertIn('CI_PIPELINE_SOURCE == "merge_request_event"', allow)
        self.assertIn("$CI_OPEN_MERGE_REQUESTS && $CI_COMMIT_BRANCH != $CI_DEFAULT_BRANCH", allow)

    def test_direct_validation_rejects_stale_or_wrong_architecture_without_network(self):
        current = image.key(ROOT, "amd64")
        with patch.object(image, "get") as network, contextlib.redirect_stdout(io.StringIO()):
            with patch.object(image.platform, "machine", return_value="x86_64"):
                image.main("check", {}, current)
                for args in [(), ("",), (current, "extra"), (image.key(ROOT, "arm64"),)]:
                    with self.assertRaises(image.Unavailable):
                        image.main("check", {}, *args)
            with patch.object(image.platform, "machine", return_value="aarch64"):
                with self.assertRaises(image.Unavailable):
                    image.main("check", {}, current)
            network.assert_not_called()

    def test_candidate_changes_only_three_pin_lines(self):
        result = image.pin_patch(SOURCE, "a" * 40, "b" * 64, DIGEST)
        additions = [line[1:] for line in result.splitlines() if line.startswith("+ ")]
        self.assertEqual(len(additions), 3)
        self.assertIn("a" * 40, additions[0])
        self.assertIn("/qa@" + DIGEST, additions[1])
        self.assertIn("check " + "b" * 64, additions[2])
        self.assertNotIn("fixture", result)
        for source in ("", SOURCE * 2):
            with self.assertRaises(ValueError):
                image.pin_patch(source, "a" * 40, "b" * 64, DIGEST)
        for i in range(3):
            values = ["a" * 40, "b" * 64, DIGEST]
            values[i] += "\n$CI_JOB_TOKEN"
            with self.assertRaises(ValueError):
                image.pin_patch(SOURCE, *values)

    def test_proposal_requires_matching_project_key_and_publisher(self):
        with TemporaryDirectory() as tmp:
            cwd = Path.cwd()
            try:
                os.chdir(tmp)
                for name in [*image.INPUTS, ".gitlab-ci.yml"]:
                    Path(name).parent.mkdir(exist_ok=True, parents=True)
                    Path(name).write_bytes((ROOT / name).read_bytes())
                env = dict(ENV, CI_COMMIT_SHA="d" * 40)
                record = dict(key=image.key(Path.cwd(), "amd64"), digest=DIGEST, project=env["CI_PROJECT_ID"])
                with patch.object(image.platform, "machine", return_value="x86_64"):
                    for change in ({"key": "stale"}, {"project": "other"}, {}):
                        Path("qa-image.json").write_text(json.dumps(record | change))
                        with self.assertRaises(ValueError):
                            image.main("propose", env if change else dict(env, CI_COMMIT_BRANCH="other"))
                    with contextlib.redirect_stdout(io.StringIO()) as output:
                        image.main("propose", env)
                    self.assertTrue(output.getvalue().startswith("--- a/.gitlab-ci.yml"))
                    self.assertNotIn(ENV["CI_REGISTRY_PASSWORD"], output.getvalue())
                    self.assertEqual(Path(".gitlab-ci.yml").read_text(), SOURCE)
            finally:
                os.chdir(cwd)
