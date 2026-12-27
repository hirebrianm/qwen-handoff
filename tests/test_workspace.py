"""Offline regressions for the streaming workspace snapshot helpers."""

import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import run
import test_repos
import workspace


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        test_repos.initialize(self.root)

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
        self.assertIn("pkg/__pycache__/m.pyc", state)
        self.assertIn(".qwen/work/legacy.txt", state)
        self.assertIn(".qwen/settings.json", state)
        self.assertIn(".gitignore", state)
        self.assertNotIn("build.log", state)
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
        # Git omits FIFOs. A required input must still refuse one without blocking.
        with self.assertRaisesRegex(ValueError, "special file"):
            workspace.snapshot(self.root, ["pipe"])

    def test_root_must_be_a_real_directory(self):
        other = self.root / "target"
        other.mkdir()
        link = self.root / "alias"
        link.symlink_to(other, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "real directory"):
            workspace.snapshot(link)
        with self.assertRaises(ValueError):
            workspace.snapshot(self.root / "missing")

    def listing(self, script):
        spawn = subprocess.Popen

        def replace_git(cmd, **kwargs):
            return spawn([sys.executable, "-I", "-B", "-c", script], **kwargs)

        return patch.object(workspace.sp, "Popen", side_effect=replace_git)

    def test_streamed_paths_cross_buffers_and_old_count_limit(self):
        # Exercise the real pipe and name selection without creating 50,001 files.
        script = r"import sys; sys.stdout.buffer.write(b''.join(b'dir/%05d\0' % i for i in range(50001)))"
        with self.listing(script):
            selected, required = workspace._selection(self.root, ["ignored/a"], lambda: 10, 5)
        self.assertEqual(len(selected), 50004)
        self.assertTrue({"dir", "dir/00000", "dir/50000", "ignored/a"} <= selected)
        self.assertEqual(required, {"ignored", "ignored/a"})

    def test_listing_must_finish_successfully_with_complete_records(self):
        for script in ("print('partial')", r"print('\0')", "raise SystemExit(1)"):
            with self.listing(script), self.assertRaisesRegex(ValueError, "listing failed"):
                workspace.snapshot(self.root)

    def test_stalled_listing_is_reaped(self):
        spawn = subprocess.Popen
        children = []

        def stall(cmd, **kwargs):
            child = spawn([sys.executable, "-I", "-B", "-c", "import signal; signal.pause()"], **kwargs)
            children.append(child)
            return child

        with (
            patch.object(workspace.sp, "Popen", side_effect=stall),
            self.assertRaisesRegex(ValueError, "listing timed out"),
        ):
            workspace.snapshot(self.root, deadline=time.monotonic() + 5, idle=0.1)
        self.assertLess(children[0].returncode, 0)

    def test_elapsed_scan_time_does_not_replace_batch_deadline(self):
        path = self.root / "large"
        path.write_bytes(b"a" * 131072)
        expected = workspace.snapshot(self.root)
        original = workspace.os.fdopen
        now = time.monotonic()

        def advance(*args, **kwargs):
            nonlocal now
            now += 20
            return original(*args, **kwargs)

        with (
            patch.object(workspace.os, "fdopen", side_effect=advance),
            patch.object(workspace.time, "monotonic", side_effect=lambda: now),
        ):
            self.assertEqual(workspace.snapshot(self.root, deadline=now + 90), expected)
            with self.assertRaisesRegex(ValueError, "deadline"):
                workspace.snapshot(self.root, deadline=now + 10)

    def test_preflight_git_and_snapshot_share_remaining_time(self):
        with (
            patch.object(workspace.time, "monotonic", return_value=100),
            patch.object(workspace.sp, "run") as spawn,
        ):
            spawn.return_value.returncode = 0
            spawn.return_value.stdout = "commit\nmain\n"
            workspace.checkout.head(self.root, deadline=100.5)
            self.assertEqual(spawn.call_args.kwargs["timeout"], 0.5)
            with patch.object(workspace.selectors, "DefaultSelector") as watch:
                select = watch.return_value.__enter__.return_value.select
                select.side_effect = KeyboardInterrupt
                with self.assertRaises(KeyboardInterrupt):
                    workspace.snapshot(self.root, deadline=100.25)
                select.assert_called_once_with(0.25)
            with patch.object(workspace.sp, "Popen") as listing:
                with self.assertRaisesRegex(ValueError, "deadline"):
                    workspace.snapshot(self.root, deadline=100)
                listing.assert_not_called()

    def test_include_discovery_budget(self):
        (self.root / "Makefile").write_text("include rules.mk\n")
        with self.assertRaisesRegex(ValueError, "deadline"):
            workspace.make_inputs(self.root, deadline=0)
        self.patch("MAKE_MAX_ENTRIES", 3)
        with self.assertRaisesRegex(ValueError, "entry budget"):
            workspace.make_inputs(self.root)

        self.patch("MAKE_MAX_ENTRIES", 10)
        self.patch("MAKE_MAX_BYTES", 1)
        with self.assertRaisesRegex(ValueError, "byte budget"):
            workspace.make_inputs(self.root)
        self.patch("MAKE_MAX_SECONDS", -1)
        with self.assertRaisesRegex(ValueError, "deadline"):
            workspace.make_inputs(self.root)
        self.assertIn("Makefile", workspace.snapshot(self.root))

    def test_exhaustion_does_not_return_a_partial_snapshot(self):
        (self.root / "file").write_bytes(b"data")
        with patch.object(workspace.hashlib, "sha256", side_effect=MemoryError):
            with self.assertRaisesRegex(ValueError, "insufficient memory"):
                workspace.snapshot(self.root)

    def test_stop_during_audit_discards_stale_changes_and_releases_lock(self):
        (self.root / "file").write_bytes(b"a" * 131072)
        timeline = time.monotonic()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        args = SimpleNamespace(
            checkout=workspace.checkout.identify(self.root),
            deadline=timeline + 60,
            rules={"inputs": []},
            idle=5,
        )
        with patch.object(Path, "cwd", return_value=self.root):
            batch = run.Batch(args, Path(folder.name))
        batch.state.update(changed_count=0, changed_paths=[])
        opened = os.fdopen

        def request_stop(*args, **kwargs):
            (batch.folder / "STOP").touch()
            clock.monotonic.return_value += 2
            return opened(*args, **kwargs)

        with (
            patch.object(Path, "cwd", return_value=self.root),
            patch.object(workspace.os, "fdopen", side_effect=request_stop),
            patch.object(workspace, "time") as clock,
        ):
            clock.monotonic.return_value = timeline
            with (
                self.assertRaisesRegex(run.Stop, "stop requested"),
                workspace.checkout.locked_checkout(self.root),
            ):
                batch.audit()
        self.assertTrue(batch.state["audit_incomplete"])
        self.assertNotIn("changed_paths", batch.state)
        with workspace.checkout.locked_checkout(self.root):
            self.assertIn("file", workspace.snapshot(self.root))

    def test_same_size_edit_and_concurrent_replacement(self):
        path = self.root / "input"
        path.write_bytes(b"abc")
        original = workspace.snapshot(self.root)
        path.write_bytes(b"def")
        self.assertEqual(workspace.changes(original, workspace.snapshot(self.root)), ["input"])
        real = os.fstat

        def swap(fd):
            result = real(fd)
            if os.path.samestat(result, path.stat()):
                path.rename(self.root / "saved")
                path.write_bytes(b"def")
            return result

        with patch.object(workspace.os, "fstat", side_effect=swap):
            with self.assertRaisesRegex(ValueError, "changed during snapshot"):
                workspace.snapshot(self.root)

    def test_directory_swapped_for_link_cannot_hide_required_input(self):
        sub = self.root / "sub"
        sub.mkdir()
        (sub / "input").touch()
        walk = os.fwalk

        def swap(*args, **kwargs):
            for row in walk(*args, **kwargs):
                yield row
                sub.rename(self.root / "saved")
                sub.symlink_to("saved")

        with patch.object(workspace.os, "fwalk", side_effect=swap):
            with self.assertRaisesRegex(ValueError, "directory disappeared"):
                workspace.snapshot(self.root, ["sub/input"])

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
        rules = workspace.policy(state, ["Makefile", "repo/rules.mk", "go.mod", "Café.py"])
        for name in list(state)[:4]:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "infrastructure"):
                workspace.verify(dict(state, **{name: "changed"}), rules)
        workspace.verify(dict(state, **{"other.py": "changed"}), rules)

    def test_reject_metadata_before_reading_a_literal_include(self):
        for name in (".git/config", ".GIT/config", "nested/.Git/HEAD"):
            with self.subTest(name=name):
                (self.root / "Makefile").write_text(f"sinclude {name}\n")
                with patch.object(workspace.os, "open", wraps=os.open) as opened:
                    with self.assertRaisesRegex(ValueError, "outside .git"):
                        workspace.make_inputs(self.root)
                opened.assert_called_once()
                self.assertTrue(opened.call_args.args[0].samefile(self.root / "Makefile"))
                with self.assertRaisesRegex(ValueError, "outside .git"):
                    workspace.snapshot(self.root, [name])

    def test_literal_include_chain_and_validation_inputs(self):
        (self.root / "Makefile").write_text("include rules\n")
        (self.root / "rules").write_text("-include optional\n")
        inputs = workspace.make_inputs(self.root)
        inputs += ["tools/qa.py", "x.lock", ".pymarkdown.json", "tests/offline.py", "install.py"]
        rules = workspace.policy(workspace.snapshot(self.root, inputs), inputs)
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
            self.assertNotIn(value, workspace.make_inputs(self.root))

    def test_ordinary_changes_are_visible_and_do_not_change_authority(self):
        names = [
            "tools/helper.py",
            "docs/samples/demo.lock",
            "tests/offline.py",
            "go.mod",
            "install.py",
            "Dockerfile.qa",
            ".gitlab-ci.yml",
            "rules.mk",
            "lib/Makefile",
        ]
        for name in names:
            (self.root / name).parent.mkdir(exist_ok=True, parents=True)
            (self.root / name).write_text("dirty")
        before = workspace.snapshot(self.root)
        rules = workspace.policy(before, [])
        for name in names:
            (self.root / name).write_text("updated")
        after = workspace.snapshot(self.root)
        workspace.verify(after, rules)
        self.assertEqual(workspace.changes(before, after), sorted(names))
        with self.assertRaisesRegex(ValueError, "infrastructure"):
            workspace.verify(after, workspace.policy(before, ["tools/helper.py"]))

    def test_large_ignored_tree_still_observes_tracked_and_declared_inputs(self):
        build = self.root / "generated"
        build.mkdir()
        (self.root / ".gitignore").write_text("generated/\n")
        with (build / "blob").open("wb") as handle:
            handle.truncate(257 * 1024**2)
        tracked = build / "tracked"
        tracked.write_text("original")
        subprocess.run(["git", "add", "-f", "generated/tracked"], cwd=self.root, check=True)
        tracked.write_text("dirty")
        protected = build / "check"
        protected.write_text("check")
        inputs = ["generated/check"]
        before = workspace.snapshot(self.root, inputs)
        self.assertNotIn("generated/blob", before)
        self.assertIn("generated/tracked", before)
        self.assertIn("generated/check", before)
        rules = workspace.policy(before, inputs)
        tracked.write_text("dirty again")
        (self.root / "added").touch()
        current = workspace.snapshot(self.root, inputs)
        workspace.verify(current, rules)
        self.assertEqual(workspace.changes(before, current), ["added", "generated/tracked"])
        protected.write_text("altered")
        with self.assertRaisesRegex(ValueError, "infrastructure"):
            workspace.verify(workspace.snapshot(self.root, inputs), rules)
        observed = workspace.snapshot(self.root, ["generated/blob"])
        self.assertIn("generated/blob", observed)
        with (build / "blob").open("r+b") as handle:
            handle.seek(-1, os.SEEK_END)
            handle.write(b"x")
        with self.assertRaisesRegex(ValueError, "infrastructure"):
            workspace.verify(
                workspace.snapshot(self.root, ["generated/blob"]),
                workspace.policy(observed, ["generated/blob"]),
            )

    def test_ignored_input_cannot_hide_behind_link(self):
        (self.root / ".gitignore").write_text("generated\n")
        (self.root / "generated").symlink_to(self.root.parent, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "linked"):
            workspace.snapshot(self.root, ["generated/check"])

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
        self.assertEqual(workspace.protected(state), {})
        extra = list(state)[:12]
        view = workspace.protected(state, extra)
        self.assertNotIn("README.md", view)
        self.assertNotIn("src/main.py", view)
        self.assertNotIn("sub/pyproject.toml", view)
        self.assertEqual(set(view), set(state) - {"README.md", "src/main.py", "sub/pyproject.toml"})
        self.assertEqual(
            set(workspace.protected(state, extra=[*extra, "README.md"])), set(view) | {"README.md"}
        )
        after = dict(view)
        del after["Makefile"]
        after["Makefile"] = "changed"
        after["new.mk"] = "16"
        self.assertEqual(workspace.changes(view, after), ["Makefile", "new.mk"])


if __name__ == "__main__":
    unittest.main()
