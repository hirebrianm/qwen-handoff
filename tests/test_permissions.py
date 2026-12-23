"""Native permissions and native launch environment."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import runtime


class NativeSettings(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.repo = self.base / "repo"
        self.src = self.repo / "src"
        self.src.mkdir(parents=True)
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

    def test_native_settings_never_read_or_rewritten(self):
        link = self.base / "link"
        link.symlink_to(self.src)
        file = self.src / "settings.json"
        file.write_text("// the client owns this format")
        for home in ("~/policy", "../relative", str(self.src), str(link), str(self.base / "absent")):
            with (
                patch.dict(os.environ, QWEN_HOME=home),
                patch.object(Path, "open", side_effect=AssertionError),
            ):
                self.assertEqual(runtime.client_environment(self.base)["QWEN_HOME"], home)
        self.assertTrue(link.is_symlink())
        self.assertEqual(file.read_text(), "// the client owns this format")

    def test_native_environment_only_changes_checkout_overrides_and_work_dir(self):
        policy = {
            "QWEN_CODE_SYSTEM_SETTINGS_PATH": "/example/system.json",
            "QWEN_CODE_SYSTEM_DEFAULTS_PATH": "/example/defaults.json",
            "QWEN_CODE_SAFE_MODE": "1",
            "QWEN_CODE_DISABLE_WORKFLOWS": "1",
            "QWEN_CODE_DISABLE_LSP": "1",
            "QWEN_SANDBOX": "test",
            "SANDBOX": "fixture",
            "HOME": str(self.base),
            "TMPDIR": str(self.base / "scratch"),
            "GIT_CONFIG_GLOBAL": "/example/git",
            "MAKEFLAGS": "-j2",
        }
        removed = dict.fromkeys(("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"), "other")
        with patch.dict(os.environ, policy | removed, clear=True):
            self.assertEqual(
                runtime.client_environment(self.repo), dict(policy, QWEN_WORK_DIR=str(self.repo))
            )
            self.assertEqual(dict(os.environ), policy | removed)
