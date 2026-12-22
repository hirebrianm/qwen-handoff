"""Offline regressions for canonical checkout identity and its root lock."""

import fcntl
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import checkout


class CheckoutTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.repo = self.base / "Code" / "example project"
        self.repo.mkdir(parents=True)
        self.git("init", "-q", "-b", "main")
        self.commit("fixture")

    def git(self, *args, cwd=None):
        subprocess.run(["git", *args], cwd=cwd or self.repo, check=True)

    def commit(self, message):
        self.git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "--allow-empty",
            "-qm",
            message,
        )

    def external_lock(self, path):
        """Take the same nonblocking flock another writer would take."""
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fd

    def assertRefused(self, *args, **kwargs):
        """Lock acquisition must fail before entering the body."""
        with self.assertRaises(ValueError):
            with checkout.locked_checkout(*args, **kwargs):
                self.fail("locked_checkout accepted a refused checkout")

    def test_identity_shape_and_nested_directory(self):
        nested = self.repo / "src" / "deep"
        nested.mkdir(parents=True)
        alias = self.base / "alias-ünïcode"
        alias.symlink_to(self.repo, target_is_directory=True)
        expected = {
            "root": str(self.repo),
            "git_dir": str(self.repo / ".git"),
            "common_dir": str(self.repo / ".git"),
            "dev": self.repo.stat().st_dev,
            "ino": self.repo.stat().st_ino,
            "git_dev": (self.repo / ".git").stat().st_dev,
            "git_ino": (self.repo / ".git").stat().st_ino,
        }
        for path in (self.repo, nested, alias):
            with self.subTest(path=path):
                self.assertEqual(checkout.identify(path), expected)

    def test_identity_values_are_canonical_absolute(self):
        identity = checkout.identify(self.repo)
        self.assertEqual(set(identity), {"root", "git_dir", "common_dir", "dev", "ino", "git_dev", "git_ino"})
        for key in ("root", "git_dir", "common_dir"):
            value = identity[key]
            self.assertIsInstance(value, str)
            self.assertTrue(value.startswith("/"))
            self.assertEqual(os.path.normpath(value), value)
        for key in ("dev", "ino", "git_dev", "git_ino"):
            self.assertIsInstance(identity[key], int)
            self.assertGreaterEqual(identity[key], 0)

    def test_invalid_paths_are_refused(self):
        plain = self.base / "plain"
        plain.mkdir()
        target = self.base / "target.txt"
        target.write_text("not a directory")
        for path in (self.base / "missing", plain, target, None, 1):
            with self.subTest(path=path), self.assertRaises(ValueError):
                checkout.identify(path)

    def test_combined_observation_matches_independent_queries(self):
        expected = (checkout.identify(self.repo), checkout.head(self.repo))
        self.assertEqual(checkout.observe(self.repo), expected)
        self.git("switch", "-q", "--detach")
        bound, revision = checkout.observe(self.repo)
        self.assertEqual(bound, expected[0])
        self.assertEqual(revision, (expected[1][0], "HEAD"))

    def test_bare_repository_is_refused(self):
        bare = self.base / "bare.git"
        subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
        with self.assertRaises(ValueError):
            checkout.identify(bare)

    def test_newline_paths_are_refused(self):
        newline = self.base / "am\nbiguous"
        newline.mkdir()
        self.git("init", "-q", cwd=newline)
        with self.assertRaises(ValueError):
            checkout.identify(newline)
        cwd = os.getcwd()
        os.chdir(newline)
        self.addCleanup(os.chdir, cwd)
        with self.assertRaises(ValueError):
            checkout.identify(Path("."))

    def test_detached_head_keeps_identity(self):
        before = checkout.identify(self.repo)
        self.commit("second")
        sha = subprocess.check_output(["git", "rev-parse", "HEAD~1"], cwd=self.repo, text=True).strip()
        self.git("checkout", "-q", "--detach", sha)
        detached = subprocess.run(["git", "symbolic-ref", "-q", "HEAD"], cwd=self.repo, check=False)
        self.assertNotEqual(detached.returncode, 0)
        self.assertEqual(checkout.identify(self.repo), before)
        with checkout.locked_checkout(self.repo) as identity:
            self.assertEqual(identity, before)

    def test_linked_worktree_has_distinct_identity(self):
        worktree = self.base / "Code" / "wt"
        self.git("worktree", "add", "-q", "-b", "side", str(worktree))
        main = checkout.identify(self.repo)
        linked = checkout.identify(worktree)
        self.assertEqual(linked["root"], str(worktree))
        self.assertEqual(linked["git_dir"], str(self.repo / ".git" / "worktrees" / "wt"))
        self.assertEqual(linked["common_dir"], str(self.repo / ".git"))
        self.assertEqual(linked["dev"], main["dev"])
        self.assertNotEqual((linked["ino"], linked["git_ino"]), (main["ino"], main["git_ino"]))
        self.assertRefused(worktree, expected=main)
        with checkout.locked_checkout(worktree) as identity:
            self.assertEqual(identity, linked)

    def test_locks_are_per_worktree_and_released(self):
        worktree = self.base / "Code" / "wt"
        self.git("worktree", "add", "-q", "-b", "side", str(worktree))
        held = self.external_lock(self.repo)
        self.assertRefused(self.repo)
        with checkout.locked_checkout(worktree) as identity:
            self.assertEqual(identity["root"], str(worktree))
            fd = os.open(worktree, os.O_RDONLY | os.O_DIRECTORY)
            try:
                with self.assertRaises(BlockingIOError):
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            finally:
                os.close(fd)
        fd = os.open(worktree, os.O_RDONLY | os.O_DIRECTORY)
        self.addCleanup(os.close, fd)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        os.close(held)
        with checkout.locked_checkout(self.repo) as identity:
            self.assertEqual(identity["root"], str(self.repo))

    def test_lock_is_held_and_no_artifact_is_created(self):
        before = sorted(item.name for item in self.repo.iterdir())
        with checkout.locked_checkout(self.repo) as identity:
            self.assertEqual(identity, checkout.identify(self.repo))
            fd = os.open(self.repo, os.O_RDONLY | os.O_DIRECTORY)
            self.addCleanup(os.close, fd)
            with self.assertRaises(BlockingIOError):
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.assertEqual(sorted(item.name for item in self.repo.iterdir()), before)

    def test_expected_identity_must_match(self):
        identity = checkout.identify(self.repo)
        with checkout.locked_checkout(self.repo, expected=identity) as held:
            self.assertEqual(held, identity)
        stale = dict(identity, ino=identity["ino"] + 1)
        self.assertRefused(self.repo, expected=stale)
        self.assertRefused(self.repo, expected=dict(identity, root="/tmp/other"))  # noqa: S108 - synthetic regression fixture
        self.assertRefused(self.repo, expected=dict(identity, extra_key=1))

    def test_same_name_checkouts_and_replacement_are_distinct(self):
        first = checkout.identify(self.repo)
        other = self.base / "Other" / "example project"
        other.mkdir(parents=True)
        self.git("init", "-q", "-b", "main", cwd=other)
        second = checkout.identify(other)
        self.assertNotEqual(first, second)
        self.assertEqual(second["root"], str(other))
        self.assertRefused(other, expected=first)
        with checkout.locked_checkout(other, expected=second) as held:
            self.assertEqual(held, second)
        moved = self.base / "relocated"
        other.rename(moved)
        relocated = checkout.identify(moved)
        self.assertNotEqual(second, relocated)
        self.assertEqual(relocated["root"], str(moved))
        self.assertEqual(relocated["ino"], second["ino"])
        self.assertRefused(moved, expected=second)
        other.mkdir()
        self.git("init", "-q", "-b", "main", cwd=other)
        replaced = checkout.identify(other)
        self.assertNotEqual(replaced["ino"], relocated["ino"])
        self.assertRefused(other, expected=second)
        self.assertRefused(other, expected=relocated)
        with checkout.locked_checkout(other) as held:
            self.assertEqual(held, replaced)

    def test_injected_git_environment_is_ignored(self):
        other = self.base / "elsewhere"
        other.mkdir()
        self.git("init", "-q", cwd=other)
        saved = dict(os.environ)

        def restore():
            os.environ.clear()
            os.environ.update(saved)

        self.addCleanup(restore)
        os.environ["GIT_DIR"] = str(other / ".git")
        os.environ["GIT_WORK_TREE"] = str(other)
        os.environ["GIT_OBJECT_DIRECTORY"] = str(other / "objects")
        os.environ["GIT_CONFIG_PARAMETERS"] = "core.bare=true"
        identity = checkout.identify(self.repo)
        self.assertEqual(identity["root"], str(self.repo))
        with checkout.locked_checkout(self.repo, expected=identity) as held:
            self.assertEqual(held, identity)

    def test_repository_scripts_are_never_invoked(self):
        marker = self.base / "fsmonitor-ran"
        script = self.base / "fsmonitor.sh"
        script.write_text(f"#!/bin/sh\n: > '{marker}'\n")
        script.chmod(0o700)
        self.git("config", "core.fsmonitor", str(script))
        nested = self.repo / "nested"
        nested.mkdir()
        self.assertEqual(checkout.identify(nested)["root"], str(self.repo))
        with checkout.locked_checkout(nested) as identity:
            self.assertEqual(identity["root"], str(self.repo))
        self.assertFalse(marker.exists())


if __name__ == "__main__":
    unittest.main()
