"""Offline regressions for the portable worker-launch support library."""

import hashlib
import json
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import checkout
import runtime


def expected_work(identity):
    canonical = json.dumps(identity, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


class RuntimeTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.home = self.base / "home"
        self.home.mkdir()
        self.repo = self._checkout(self.base / "Code" / "my checkout")
        self.identity = checkout.identify(self.repo)

    def _checkout(self, path):
        path.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=path, check=True)
        return path

    def write_launcher(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("#!/bin/sh\nexit 0\n")
        path.chmod(0o755)
        return path

    def executable(self, configured=None):
        return runtime.executable(configured, root=self.repo)

    # -- executable ---------------------------------------------------------

    def test_alias_cannot_supply_executables_or_artifact_paths(self):
        alias = self.repo.with_name(self.repo.name.upper())
        if not alias.exists():
            alias.symlink_to(self.repo)
        self.assertTrue(alias.samefile(self.repo))
        self.write_launcher(self.repo / "bin" / "worker")
        with self.assertRaisesRegex(ValueError, "inside the current checkout"):
            self.executable(alias / "bin" / "worker")
        with self.assertRaisesRegex(ValueError, "overlaps"):
            runtime.work_directory(self.identity, alias / "not-yet-created")
        self.assertFalse((self.repo / "not-yet-created").exists())
        with mock.patch.dict(os.environ, PATH=self.full_path(alias / "bin")):
            with self.assertRaisesRegex(ValueError, "PATH must exclude"):
                runtime.check_path(self.repo)

    def test_executable_rejects_malformed_configured(self):
        for value in (42, "", "qwen", "bin/qwen", "/bin/\0qwen", b"/bin/qwen"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.executable(value)

    def test_executable_rejects_missing_directory_and_nonexecutables(self):
        with self.assertRaises(ValueError):
            self.executable(str(self.base / "missing" / "qwen"))
        with self.assertRaises(ValueError):
            self.executable(str(self.base))
        plain = self.base / "plain"
        plain.write_text("data")
        plain.chmod(0o644)
        with self.assertRaises(ValueError):
            self.executable(str(plain))

    def test_executable_rejects_binaries_inside_cwd_checkout(self):
        launcher = self.write_launcher(self.repo / "bin" / "qwen")
        link = self.base / "links" / "qwen"
        link.parent.mkdir()
        link.symlink_to(launcher)
        with self.assertRaises(ValueError):
            self.executable(str(launcher))
        with self.assertRaises(ValueError):
            self.executable(str(link))

    def test_executable_allows_outside_preserves_symlink_and_spaces(self):
        launcher = self.write_launcher(self.base / "my bin" / "qwen cli")
        link = self.base / "links" / "qwen"
        link.parent.mkdir()
        link.symlink_to(launcher)
        self.assertEqual(self.executable(str(launcher)), str(launcher))
        self.assertEqual(self.executable(launcher), str(launcher))
        # The symlink target resolves for validation but the original path is kept.
        self.assertEqual(self.executable(str(link)), str(link))
        self.assertEqual(self.executable(link), str(link))

    def full_path(self, tools):
        """PATH with the fixture directory first, keeping git resolvable for identity."""
        return str(tools) + os.pathsep + os.environ["PATH"]

    def test_path_selection_prefers_qwen_over_qwen_project(self):
        tools = self.base / "tools"
        self.write_launcher(tools / "qwen-project")
        qwen = self.write_launcher(tools / "qwen")
        with mock.patch.dict(os.environ, {"PATH": self.full_path(tools)}):
            self.assertEqual(self.executable(), str(qwen))
        (tools / "qwen").unlink()
        with mock.patch.dict(os.environ, {"PATH": str(tools)}):
            with self.assertRaisesRegex(ValueError, "qwen launcher not found"):
                self.executable()

    def test_path_skips_nonexecutables(self):
        first = self.write_launcher(self.base / "first" / "qwen")
        first.chmod(0o600)
        second = self.write_launcher(self.base / "second" / "qwen")
        with mock.patch.dict(os.environ, PATH=os.pathsep.join([str(first.parent), str(second.parent)])):
            self.assertEqual(self.executable(), str(second))

    def test_path_selection_requires_absolute_entries(self):
        tools = self.base / "tools"
        self.write_launcher(tools / "qwen")
        for path in ("relative/bin", str(tools) + os.pathsep + "rel", "rel" + os.pathsep + str(tools)):
            with self.subTest(path=path), mock.patch.dict(os.environ, {"PATH": path}):
                with self.assertRaisesRegex(ValueError, "PATH entries must be absolute"):
                    self.executable()
        with mock.patch.dict(os.environ, {"PATH": os.pathsep + self.full_path(tools)}):
            with self.assertRaisesRegex(ValueError, "PATH entries must be absolute"):
                self.executable()

    def test_path_selection_rejects_project_binary_via_symlink(self):
        launcher = self.write_launcher(self.repo / "bin" / "qwen")
        tools = self.base / "tools"
        tools.mkdir()
        (tools / "qwen").symlink_to(launcher)
        with mock.patch.dict(os.environ, {"PATH": self.full_path(tools)}):
            with self.assertRaises(ValueError):
                self.executable()

    # -- work_directory -----------------------------------------------------

    def test_work_directory_default_base_is_private_and_isolated(self):
        with mock.patch.dict(os.environ, {"HOME": str(self.home)}):
            work = runtime.work_directory(self.identity)
        base = self.home / ".local" / "state" / "qwen-handoff"
        self.assertEqual(work, base / expected_work(self.identity))
        for part in (self.home / ".local", self.home / ".local/state", base, work):
            self.assertEqual(part.stat().st_mode & 0o777, 0o700)
        self.assertEqual(list(work.iterdir()), [work / "assignments"])
        self.assertTrue((work / "assignments").is_dir())
        self.assertEqual((work / "assignments").stat().st_mode & 0o777, 0o700)

    def test_work_directory_isolates_checkouts_under_one_base(self):
        other = self._checkout(self.base / "Code" / "other checkout")
        with mock.patch.dict(os.environ, {"HOME": str(self.home)}):
            first = runtime.work_directory(self.identity)
            second = runtime.work_directory(checkout.identify(other))
        self.assertEqual(first.parent, second.parent)
        self.assertNotEqual(first, second)
        # Repeating the call is stable and does not chmod or recreate anything.
        with mock.patch.dict(os.environ, {"HOME": str(self.home)}):
            self.assertEqual(runtime.work_directory(self.identity), first)

    def test_work_directory_explicit_root_with_spaces(self):
        root = self.base / "art ifacts" / "deep space"
        work = runtime.work_directory(self.identity, artifact_root=root)
        self.assertEqual(work, root / expected_work(self.identity))
        self.assertTrue(work.is_dir())

    def test_work_directory_rejects_malformed_identity_and_relative_root(self):
        for identity in (None, "string", {}, {"root": "rel", "git_dir": "/a", "common_dir": "/b"}):
            with self.subTest(identity=identity), self.assertRaises(ValueError):
                runtime.work_directory(identity)
        with self.assertRaises(ValueError):
            runtime.work_directory(self.identity, artifact_root="relative/artifacts")

    def test_work_directory_rejects_overlap_with_checkout_or_git_dirs(self):
        for root in (self.repo, self.repo / "inner", self.repo / ".git", self.base):
            with self.subTest(root=root), self.assertRaisesRegex(ValueError, "overlaps"):
                runtime.work_directory(self.identity, artifact_root=root)

    def test_work_directory_rejects_symlinked_components(self):
        real = self.base / "real"
        real.mkdir()
        link = self.base / "link"
        link.symlink_to(real, target_is_directory=True)
        for root in (link, link / "deep"):
            with self.subTest(root=root), self.assertRaisesRegex(ValueError, "symlinked"):
                runtime.work_directory(self.identity, artifact_root=root)

    def test_work_directory_rejects_writable_ancestor_but_allows_sticky(self):
        chain = self.base / "chain"
        chain.mkdir()
        chain.chmod(0o777)
        with self.assertRaisesRegex(ValueError, "writable ancestor"):
            runtime.work_directory(self.identity, artifact_root=chain / "state")
        sticky = self.base / "sticky"
        sticky.mkdir()
        sticky.chmod(0o777 | stat.S_ISVTX)
        work = runtime.work_directory(self.identity, artifact_root=sticky / "state")
        self.assertTrue(work.is_dir())

    def test_work_directory_never_chmods_existing_directories(self):
        public = self.base / "state"
        public.mkdir()
        public.chmod(0o755)
        with self.assertRaises(ValueError):
            runtime.work_directory(self.identity, artifact_root=public)
        self.assertEqual(public.stat().st_mode & 0o777, 0o755)
        loose = self.base / "loose"
        loose.mkdir()
        loose.chmod(0o700)
        work_dir = loose / expected_work(self.identity)
        work_dir.mkdir()
        work_dir.chmod(0o777)
        with self.assertRaises(ValueError):
            runtime.work_directory(self.identity, artifact_root=loose)
        self.assertEqual(work_dir.stat().st_mode & 0o777, 0o777)

    # -- worker_environment -------------------------------------------------

    def test_reasoning_override_is_local_to_the_native_launch(self):
        key = "QWEN_HANDOFF_REASONING_EFFORT"
        with mock.patch.dict(os.environ, {key: "ambient"}):
            default = runtime.client_environment(self.base)
            selected = runtime.client_environment(self.base, "deliberate")
            self.assertEqual(selected, {**default, key: "deliberate"})
            self.assertEqual(default[key], "ambient")
            self.assertEqual(os.environ[key], "ambient")
            self.assertNotIn(key, runtime.worker_environment(self.base))

    def test_worker_environment_sanitizes_copy_without_global_mutation(self):
        batch = self.base / "batch"
        extra = {
            "GIT_DIR": "/tmp/evil",  # noqa: S108 - synthetic regression fixture
            "GIT_WORK_TREE": "/tmp/tree",  # noqa: S108 - synthetic regression fixture
            "BASH_ENV": "/b",
            "ENV": "/e",
            "KEEP": "1",
            "GITDIR": "not-prefixed",
        }
        with mock.patch.dict(os.environ, extra):
            env = runtime.worker_environment(batch)
            self.assertIsNot(env, os.environ)
            self.assertEqual(os.environ["GIT_DIR"], "/tmp/evil")  # noqa: S108 - synthetic regression fixture
        self.assertNotIn("GIT_DIR", env)
        self.assertNotIn("GIT_WORK_TREE", env)
        self.assertNotIn("BASH_ENV", env)
        self.assertNotIn("ENV", env)
        self.assertNotIn("KEEP", env)
        self.assertNotIn("GITDIR", env)
        self.assertNotIn("QWEN_WORK_DIR", env)
        self.assertEqual(env["PATH"], os.environ["PATH"])
        tmp = str(batch / "tmp")
        self.assertEqual(env["TMPDIR"], tmp)
        self.assertEqual(env["TMP"], tmp)
        self.assertEqual(env["TEMP"], tmp)
        self.assertTrue((batch / "tmp").is_dir())
        self.assertEqual((batch / "tmp").stat().st_mode & 0o777, 0o700)

    def test_worker_environment_refuses_symlinked_or_unsafe_tmp(self):
        batch = self.base / "batch"
        batch.mkdir()
        real = self.base / "real-tmp"
        real.mkdir()
        (batch / "tmp").symlink_to(real, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "symlinked"):
            runtime.worker_environment(batch)
        self.assertEqual(list(real.iterdir()), [])
        (batch / "tmp").unlink()
        (batch / "tmp").mkdir()
        (batch / "tmp").chmod(0o755)
        with self.assertRaises(ValueError):
            runtime.worker_environment(batch)
        self.assertEqual((batch / "tmp").stat().st_mode & 0o777, 0o755)

    def test_worker_environment_refuses_symlinked_batch(self):
        real = self.base / "real-batch"
        real.mkdir()
        link = self.base / "link-batch"
        link.symlink_to(real, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "symlinked"):
            runtime.worker_environment(link)


if __name__ == "__main__":
    unittest.main()
