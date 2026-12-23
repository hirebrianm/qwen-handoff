"""Native permissions and private sessions."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import retry_guard
import runtime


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

    def test_only_native_permissions_cross_into_isolated_settings(self):
        settings = self.base / "settings.json"
        settings.write_text(
            json.dumps(
                {
                    "permissions": {"deny": ["Read(./private)"], "ask": ["Edit(./manual)"]},
                    "hooks": {"test": "unapproved"},
                    "env": {"OTHER": "secret"},
                    "tools": {
                        "exclude": ["agent"],
                        "disabled": ["run_shell_command"],
                        "approvalMode": "yolo",
                    },
                }
            )
        )
        project = self.repo / ".qwen"
        project.mkdir()
        (project / "settings.json").write_text(
            json.dumps({"$version": 4, "permissions": {"deny": ["Edit(./file)"]}})
        )
        with patch.dict(os.environ, QWEN_HOME=str(self.base)):
            self.assertIsNone(runtime.native_settings(None, self.repo))
            result = json.loads(runtime.native_settings(None, self.repo, True))
            self.assertEqual(
                result,
                {
                    "permissions": {"deny": ["Read(./private)"], "ask": ["Edit(./manual)"]},
                    "tools": {"exclude": ["agent"], "disabled": ["run_shell_command"]},
                },
            )
            self.assertEqual(
                json.loads((project / "settings.json").read_text())["permissions"], {"deny": ["Edit(./file)"]}
            )
