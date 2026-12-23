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
import validation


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

    def test_diagnostics_keep_warning_count_and_redact(self):
        report = self.base / "log"
        n = validation.developer_command(["/bin/echo", "Warning: token=marker"], self.repo, 5, report=report)
        self.assertEqual(n, 1)
        self.assertEqual(report.stat().st_mode & 0o777, 0o600)
        self.assertIn("marker", report.read_text())
        self.assertNotIn("marker", validation.diagnostic(report.read_text() + "/home/marker/test"))

    def test_only_native_permissions_cross_into_isolated_settings(self):
        settings = self.base / "settings.json"
        settings.write_text(
            json.dumps(
                {
                    "permissions": {"deny": ["Read(./private)"], "ask": ["Edit(./manual)"]},
                    "hooks": {"test": "unapproved"},
                    "env": {"OTHER": "secret"},
                    "tools": {"exclude": ["agent"], "approvalMode": "yolo"},
                }
            )
        )
        project = self.repo / ".qwen"
        project.mkdir()
        (project / "settings.json").write_text(
            json.dumps({"$version": 4, "permissions": {"deny": ["Edit(./file)"]}})
        )
        with patch.dict(os.environ, QWEN_HOME=str(self.base)):
            result = json.loads(runtime.native_settings(None, self.repo))
            self.assertEqual(
                result,
                {
                    "permissions": {
                        "deny": ["Read(./private)", "agent", "Edit(./file)"],
                        "ask": ["Edit(./manual)"],
                    }
                },
            )
            for policy in (
                {"$version": 4.0},
                {"permissions": {"deny": "wrong"}},
                {"permissions": {"unknown": []}},
                {"mcpServers": {"extra": {}}},
                {"hooks": {}},
                {"tools": {"approvalMode": "yolo"}},
            ):
                (project / "settings.json").write_text(json.dumps({"$version": 4, **policy}))
                with self.assertRaises(ValueError):
                    runtime.native_settings(None, self.repo)

    def test_native_preflight_cannot_drop_existing_user_restrictions(self):
        with patch.dict(os.environ, QWEN_HOME=str(self.base)):
            for data in (
                {"tools": {"core": ["read_file"]}},
                {"excludeTools": ["edit"]},
                {"coreTools": []},
                {"security": {"folderTrust": {"enabled": True}}},
                {"permissions": {"other": ["edit"]}},
            ):
                (self.base / "settings.json").write_text(json.dumps(data))
                with self.assertRaisesRegex(ValueError, "review|Review|folder trust"):
                    runtime.native_settings(None, self.repo)

    def test_native_preflight_rejects_workspace_bootstrap_and_unsafe_files(self):
        with patch.dict(os.environ, QWEN_HOME=str(self.base)):
            for rel in (
                ".qwen/hooks",
                ".qwen/extensions",
                ".qwen/settings.local.json",
            ):
                target = self.repo / rel
                target.parent.mkdir(exist_ok=True)
                target.touch()
                with self.assertRaises(ValueError):
                    runtime.native_settings(None, self.repo)
                target.unlink()
            (self.base / "settings.json").symlink_to(self.source)
            with self.assertRaises(ValueError):
                runtime.native_settings(None, self.repo)

    def test_native_ordinary_project_configuration_and_exclusions(self):
        project = self.repo / ".qwen"
        project.mkdir()
        (project / "settings.json").write_text(
            json.dumps(
                {
                    "$version": 4,
                    "privacy": {"usageStatisticsEnabled": False},
                    "permissions": {"deny": ["Read(./notes)"]},
                }
            )
        )
        (self.repo / ".mcp.json").write_text('{"mcpServers":{"other":{"command":"unused"}}}')
        with patch.dict(os.environ, QWEN_HOME=str(self.base)):
            for file in [self.repo / ".env", self.base / ".env", project / ".env"]:
                file.touch()
                result = json.loads(runtime.native_settings(None, self.repo))
                self.assertEqual(result["permissions"]["deny"], ["Read(./notes)"])
                self.assertNotIn("mcpServers", result)
                file.unlink()
            for file in [self.repo / ".env", self.base / ".env"]:
                file.write_text("export SERVICE_KEY=fixture-secret\rOTHER.value: fixture-secret\n")
                raw = runtime.native_settings(None, self.repo)
                self.assertNotIn(b"fixture-secret", raw)
                self.assertEqual(
                    set(json.loads(raw)["advanced"]["excludedEnvVars"]),
                    {"DEBUG", "DEBUG_MODE", "SERVICE_KEY", "OTHER.value"},
                )
                file.unlink()

    def test_reserved_mcp_names_and_qwen_specific_dotenv(self):
        with patch.dict(os.environ, QWEN_HOME=str(self.base)):
            path = self.repo / ".mcp.json"
            for key in ("none", "scoped"):
                path.write_text(json.dumps({"mcpServers": {key: {}}}))
                with self.assertRaisesRegex(ValueError, "reserve"):
                    runtime.native_settings(None, self.repo)
            path.unlink()
            (self.repo / ".qwen").mkdir()
            (self.repo / ".qwen/.env").write_text("KEY=fixture")
            with self.assertRaisesRegex(ValueError, "bypasses"):
                runtime.native_settings(None, self.repo)

    def test_reject_client_auto_migration_before_launch(self):
        project = self.repo / ".qwen"
        project.mkdir()
        path = project / "settings.json"
        original = b'{"permissions":{"deny":["Read(./notes)"]}}'
        path.write_bytes(original)
        with patch.dict(os.environ, QWEN_HOME=str(self.base)), self.assertRaisesRegex(ValueError, "rewrite"):
            runtime.native_settings(None, self.repo)
        self.assertEqual(path.read_bytes(), original)
