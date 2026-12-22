"""Offline regressions for the bounded workspace snapshot helpers."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import workspace


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def patch(self, name, value):
        original = getattr(workspace, name)
        self.addCleanup(setattr, workspace, name, original)
        setattr(workspace, name, value)

    def test_snapshot_covers_edits_dotfiles_and_is_deterministic(self):
        (self.root / ".env").write_text("TOKEN=secret\n")
        (self.root / "src").mkdir()
        (self.root / "src" / "main.py").write_text("print('hi')\n")
        before = workspace.snapshot(self.root)
        self.assertEqual(set(before), {".env", "src", "src/main.py"})
        self.assertEqual(before, workspace.snapshot(self.root))
        self.assertTrue(all(len(v) == 64 for v in before.values()))
        (self.root / "src" / "main.py").write_text("print('edited')\n")
        after = workspace.snapshot(self.root)
        self.assertEqual(workspace.changes(before, after), ["src/main.py"])

    def test_ignored_untracked_and_excluded_entries(self):
        (self.root / ".gitignore").write_text("*.log\n")
        (self.root / "build.log").write_text("noise\n")
        (self.root / ".git").mkdir()
        (self.root / ".git" / "config").write_text("[core]\n")
        (self.root / "sub").mkdir()
        (self.root / "sub" / ".git").write_text("gitdir: ../.git\n")
        (self.root / "pkg").mkdir()
        (self.root / "pkg" / "__pycache__").mkdir()
        (self.root / "pkg" / "__pycache__" / "m.pyc").write_bytes(b"\x00")
        (self.root / ".qwen").mkdir()
        (self.root / ".qwen" / "work").mkdir()
        (self.root / ".qwen" / "work" / "legacy.txt").write_text("old\n")
        (self.root / ".qwen" / "settings.json").write_text("{}\n")
        (self.root / "deep").mkdir()
        (self.root / "deep" / ".qwen").mkdir()
        (self.root / "deep" / ".qwen" / "work").mkdir()
        (self.root / "deep" / ".qwen" / "work" / "keep.txt").write_text("k\n")
        state = workspace.snapshot(self.root)
        self.assertNotIn(".git", state)
        self.assertNotIn("sub/.git", state)
        self.assertNotIn("pkg/__pycache__/m.pyc", state)
        self.assertNotIn(".qwen/work/legacy.txt", state)
        self.assertIn(".qwen/settings.json", state)
        self.assertIn(".gitignore", state)
        self.assertIn("build.log", state)
        self.assertIn("deep/.qwen/work/keep.txt", state)

    def test_symlinks_are_recorded_not_followed(self):
        (self.root / "real.txt").write_text("data\n")
        (self.root / "realdir").mkdir()
        (self.root / "realdir" / "inner.txt").write_text("inner\n")
        (self.root / "link.txt").symlink_to("real.txt")
        (self.root / "linkdir").symlink_to("realdir", target_is_directory=True)
        (self.root / "broken").symlink_to("nowhere")
        state = workspace.snapshot(self.root)
        self.assertIn("link.txt", state)
        self.assertIn("linkdir", state)
        self.assertIn("broken", state)
        self.assertIn("realdir/inner.txt", state)
        self.assertNotIn("linkdir/inner.txt", state)
        (self.root / "link.txt").unlink()
        (self.root / "link.txt").symlink_to("realdir")
        retarget = workspace.snapshot(self.root)
        self.assertNotEqual(retarget["link.txt"], state["link.txt"])
        self.assertNotIn("linkdir/inner.txt", retarget)

    def test_mode_and_traversal_errors(self):
        path = self.root / "script"
        path.write_bytes(b"x" * 70000)
        path.chmod(0o600)
        before = workspace.snapshot(self.root)
        path.chmod(0o700)
        self.assertEqual(workspace.changes(before, workspace.snapshot(self.root)), ["script"])

        def fail(*args, **kwargs):
            kwargs["onerror"](PermissionError("unreadable"))

        with patch.object(workspace.os, "fwalk", side_effect=fail):
            with self.assertRaisesRegex(ValueError, "unreadable"):
                workspace.snapshot(self.root)

    def test_special_file_is_refused(self):
        os.mkfifo(self.root / "pipe")
        with self.assertRaisesRegex(ValueError, "special file"):
            workspace.snapshot(self.root)

    def test_root_must_be_a_real_directory(self):
        other = self.root / "target"
        other.mkdir()
        link = self.root / "alias"
        link.symlink_to(other, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "real directory"):
            workspace.snapshot(link)
        with self.assertRaises(ValueError):
            workspace.snapshot(self.root / "missing")

    def test_entry_budget_fails_closed(self):
        for i in range(3):
            (self.root / f"f{i}").write_text("x")
        self.patch("MAX_ENTRIES", 2)
        with self.assertRaisesRegex(ValueError, "entries"):
            workspace.snapshot(self.root)

    def test_byte_budget_fails_closed(self):
        (self.root / "a.bin").write_bytes(b"a" * 64)
        (self.root / "b.bin").write_bytes(b"b" * 64)
        self.patch("MAX_TOTAL_BYTES", 100)
        with self.assertRaisesRegex(ValueError, "bytes"):
            workspace.snapshot(self.root)

    def test_deadline_fails_closed(self):
        (self.root / "a.txt").write_text("x")
        self.patch("MAX_SECONDS", -1.0)
        with self.assertRaisesRegex(ValueError, "deadline"):
            workspace.snapshot(self.root)

    def test_digest_is_sorted_json_and_order_insensitive(self):
        first = {"b": "2", "a": "1"}
        second = {"a": "1", "b": "2"}
        self.assertEqual(workspace.digest(first), workspace.digest(second))
        self.assertNotEqual(workspace.digest(first), workspace.digest({"a": "1", "b": "3"}))
        self.assertRegex(workspace.digest(first), r"^[0-9a-f]{64}$")

    def test_changes_reports_added_modified_removed(self):
        before = {"keep": "1", "gone": "2", "edit": "3"}
        after = {"keep": "1", "edit": "4", "new": "5"}
        self.assertEqual(workspace.changes(before, after), ["edit", "gone", "new"])

    def test_protection_freezes_case_and_unicode_variants(self):
        state = {"MAKEFILE": "1", "repo/RULES.MK": "2", "GO.MOD": "3", "cafe\u0301.py": "4", "other.py": "5"}
        rules = workspace.policy(state, ["Café.py"], [])
        for name in list(state)[:4]:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "infrastructure"):
                workspace.verify(dict(state, **{name: "changed"}), rules)
        workspace.verify(dict(state, **{"other.py": "changed"}), rules)

    def test_literal_include_chain_and_validation_inputs(self):
        (self.root / "Makefile").write_text("include rules\n")
        (self.root / "rules").write_text("-include optional\n")
        inputs = workspace.make_inputs(self.root)
        rules = workspace.policy(workspace.snapshot(self.root), inputs, [])
        for file in (
            "rules",
            "optional",
            "tools/qa.py",
            "x.lock",
            ".pymarkdown.json",
            "tests/offline.py",
            "install.py",
        ):
            with self.assertRaises(ValueError):
                workspace.verify(dict(workspace.snapshot(self.root), **{file: "changed"}), rules)
        for value in ("$(FILES)", "../outside", "/outside", "*.mk"):
            (self.root / "rules").write_text("include " + value)
            with self.assertRaises(ValueError):
                workspace.make_inputs(self.root)

    def test_protected_filters_and_tracks_changes(self):
        state = {
            "Makefile": "1",
            "sub/Makefile": "2",
            "rules.mk": "3",
            "sub/a.mak": "4",
            "GNUmakefile": "5",
            "makefile": "6",
            ".gitmodules": "7",
            "pyproject.toml": "8",
            "go.mod": "9",
            "go.sum": "10",
            "package.json": "11",
            ".qwen/settings.json": "12",
            "README.md": "13",
            "src/main.py": "14",
            "sub/pyproject.toml": "15",
        }
        view = workspace.protected(state)
        self.assertNotIn("README.md", view)
        self.assertNotIn("src/main.py", view)
        self.assertNotIn("sub/pyproject.toml", view)
        self.assertEqual(set(view), set(state) - {"README.md", "src/main.py", "sub/pyproject.toml"})
        self.assertEqual(set(workspace.protected(state, extra=["README.md"])), set(view) | {"README.md"})
        after = dict(view)
        del after["Makefile"]
        after["Makefile"] = "changed"
        after["new.mk"] = "16"
        self.assertEqual(workspace.changes(view, after), ["Makefile", "new.mk"])


if __name__ == "__main__":
    unittest.main()
