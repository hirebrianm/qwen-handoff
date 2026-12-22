"""Exact capability and private-session regressions using only temporary files."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import edits
import retry_guard
import runtime
import scoped_search as scope
import validation
import workspace


class FileGrants(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.repo = self.base / "repo"
        self.src = self.repo / "src"
        self.src.mkdir(parents=True)
        self.log = self.base / "events"
        self.source = self.src / "one.txt"
        self.source.write_text("alpha\nbeta\n")
        (self.repo / "hidden").write_text("outside-marker")
        journal = self.base / "recovery"
        edits.prepare(
            self.repo, journal, ["out", "src/one.txt", "out2"], {}, [], workspace.snapshot(self.repo)
        )
        self.policy = dict(reads=["src/one.txt"], edits=["out", "out2"], protect=[], recovery=str(journal))

    def call(self, tool, ok=True, **args):
        result = scope.respond(
            {"method": "tools/call", "params": {"name": tool, "arguments": args}},
            self.repo,
            [self.src],
            self.log,
            access=self.policy,
        )
        self.assertEqual(result["isError"], not ok, result)
        text = result["content"][0]["text"]
        self.assertNotIn("outside-marker", text)
        return text

    def test_distinct_capabilities(self):
        self.assertEqual(self.call("read", path="src/one.txt", start=2, count=1), "beta\n")
        for name in ("hidden", "out", "src/../hidden", "Src/one.txt", "/etc/hosts"):
            self.call("read", False, path=name)
        self.call("write", False, path="src/one.txt", text="x")
        self.call("write", path="out", text="ok")
        self.call("write", False, path="out", old="ok", text="bad")
        self.assertEqual((self.repo / "out").read_text(), "ok")
        self.assertIn("alpha", self.call("search", mode="text", directory="src", pattern="alpha"))
        for directory in (".", "src/..", str(self.base)):
            self.call("search", False, mode="files", directory=directory)

    def test_private_and_linked_files_even_when_named(self):
        for private in (".CoDeX", ".git", ".qwen", ".ssh", ".env.local", ".config", ".agents"):
            folder = self.src / private
            folder.mkdir()
            (folder / "data").write_text("outside-marker")
            name = "src/" + private + "/data"
            self.policy["reads"].append(name)
            self.call("read", False, path=name)
            self.call("search", False, mode="files", directory="src/" + private)
        self.call("search", mode="text", directory="src", pattern="marker", glob="**/*")
        self.source.unlink()
        self.source.symlink_to(self.repo / "hidden")
        self.call("read", False, path="src/one.txt")
        self.source.unlink()
        os.link(self.repo / "hidden", self.source)
        self.call("read", False, path="src/one.txt")
        self.call("search", False, mode="text", directory="src", pattern="marker")

    def test_directory_link_and_grant_substitution(self):
        self.src.rename(self.repo / "backup")
        self.src.symlink_to(self.repo / "backup")
        self.call("read", False, path="src/one.txt")
        self.call("search", False, directory="src", mode="files")
        (self.repo / "out").symlink_to(self.repo / "hidden")
        self.call("write", False, path="out", text="oops")
        self.assertEqual((self.repo / "hidden").read_text(), "outside-marker")

    def test_protected_writes_and_exact_replacement(self):
        self.policy.update(edits=["src/one.txt", "Makefile", "out"], protect=["out"])
        for path in ("Makefile", "out"):
            self.call("write", False, path=path, text="x")
            self.assertFalse((self.repo / path).exists())
        self.call("write", False, path="src/one.txt", old="missing", text="new")
        self.call("write", path="src/one.txt", old="beta", text="two")
        self.assertEqual(self.source.read_text(), "alpha\ntwo\n")

    def test_final_lf_is_explicit(self):
        for name, text in [("out", "blue"), ("out2", "blue\n")]:
            self.call("write", path=name, text=text, final_newline=True)
            self.assertEqual((self.repo / name).read_bytes(), b"blue\n")
        self.call("write", False, path="out", text="blue", final_newline="yes")

    def test_range_and_bounds(self):
        self.source.write_text("x" * 30000)
        self.assertIn("truncated", self.call("read", path="src/one.txt"))
        for args in ({"start": 0}, {"count": True}, {"count": 501}, {"bogus": 1}):
            self.call("read", False, path="src/one.txt", **args)
        self.source.write_bytes(b"\0")
        self.call("read", False, path="src/one.txt")

    def test_concurrent_first_directory_creation_rechecks_winner(self):
        mkdir = os.mkdir
        for mode in ("private", "public", "link", "file"):
            shared = self.base / mode

            def concurrent(path, permissions, mode=mode, shared=shared):
                if path == shared:
                    if mode == "link":
                        shared.symlink_to(self.repo)
                    elif mode == "file":
                        shared.touch()
                    else:
                        mkdir(shared, 0o700)
                        if mode == "public":
                            shared.chmod(0o755)
                mkdir(path, permissions)

            with patch.object(runtime.os, "mkdir", concurrent):
                if mode == "private":
                    self.assertEqual(runtime._private_dir(shared / "child"), shared / "child")
                else:
                    with self.assertRaises(ValueError):
                        runtime._private_dir(shared / "child")
        self.assertFalse((self.repo / "child").exists())

    def test_isolated_routing_and_cleanup(self):
        route = self.base / "route"
        route.write_text(json.dumps({"model": {"name": "approved"}}))
        route.chmod(0o600)
        raw = runtime.routing(str(route), self.repo)
        outer = SimpleNamespace(
            isolate_client=True, routing=raw, worker_env={"PATH": "/bin", "LEGACY": "bad"}
        )
        inner = SimpleNamespace(isolate_client=True, routing=None, worker_env={"PATH": "/bin"})
        with runtime.client_home(outer, self.base):
            first = Path(outer.client_env["QWEN_HOME"])
            self.assertEqual((first / "settings.json").read_bytes(), raw)
            self.assertNotIn("LEGACY", outer.client_env)
            with self.assertRaises(InterruptedError), runtime.client_home(inner, self.base):
                second = Path(inner.client_env["QWEN_HOME"])
                self.assertNotEqual(first, second)
                self.assertFalse((second / "settings.json").exists())
                self.assertEqual(retry_guard.SESSION_HOME.get(), second)
                raise InterruptedError
            self.assertFalse(second.exists())
            self.assertEqual(retry_guard.SESSION_HOME.get(), first)
        self.assertFalse(first.exists())
        self.assertIsNone(retry_guard.SESSION_HOME.get())

    def test_untrusted_client_configuration(self):
        file = self.base / "route"
        for invalid in (
            {"hooks": {}},
            {"env": {"PATH": "."}},
            {"model": {"enableOpenAILogging": True}},
            {"security": {"tools": {}}},
        ):
            file.write_text(json.dumps(invalid))
            file.chmod(0o600)
            with self.assertRaises(ValueError):
                runtime.routing(str(file), self.repo)
        file.write_text("{}")
        file.chmod(0o644)
        with self.assertRaises(ValueError):
            runtime.routing(str(file), self.repo)
        with self.assertRaises(ValueError):
            runtime.routing(str(self.source), self.repo)

    def test_diagnostics_keep_warning_count_and_redact(self):
        report = self.base / "log"
        n = validation.developer_command(["/bin/echo", "Warning: token=marker"], self.repo, 5, report=report)
        self.assertEqual(n, 1)
        self.assertEqual(report.stat().st_mode & 0o777, 0o600)
        self.assertIn("marker", report.read_text())
        self.assertNotIn("marker", validation.diagnostic(report.read_text() + "/home/marker/test"))
