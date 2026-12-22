"""Offline regressions for search privacy, subprocess trust and work protection.

Run with make test. Uses disposable repositories and logs outside the repo.
"""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import scoped_search as search


class SearchPrivacyTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.repo = self.base / "repo"
        self.repo.mkdir()
        self.log = self.base / "logs" / "search-events.jsonl"
        self.git("init", "-q")
        # Tracked mix of public and private names, including case variants.
        for rel in (
            "src/ok.go",
            "src/keep.txt",
            ".env.local",
            ".aws/credentials",
            ".gnupg/pub",
            "deep/.QWEN/x.go",
            "sub/.AWS/key",
        ):
            self.write(rel, "content\n")
        self.git("add", "-A")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, check=True)

    def write(self, rel, text):
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def call(self, mode="files", directory=".", roots=None, log=None, **kw):
        return search.search(
            dict(mode=mode, directory=str(directory), **kw), self.repo, roots or [self.repo], log or self.log
        )

    def test_protected_work_derivation(self):
        self.assertIsNone(search.protected_work(self.log))
        log = self.base / "w" / "assignments" / "batch-9" / "search-events.jsonl"
        self.assertEqual(search.protected_work(log), self.base / "w")

    def test_tracked_filters_private_names(self):
        result = self.call("tracked", ".")
        self.assertIn("src/ok.go", result)
        self.assertIn("src/keep.txt", result)
        for secret in (".env.local", ".aws", ".gnupg", ".QWEN", ".AWS"):
            self.assertNotIn(secret, result)

    def test_tracked_filters_whole_names_with_newlines(self):
        # A line-splitting parser would leak the fragment "secret.go" here.
        self.write("deep/.AWS/new\nsecret.go", "s\n")
        self.git("add", "-A")
        result = self.call("tracked", ".")
        self.assertNotIn("secret", result)
        self.write("ok\nname.go", "p\n")
        self.git("add", "ok\nname.go")
        result = self.call("tracked", ".")
        self.assertIn("ok\nname.go", result)

    def test_truncated_output_drops_partial_final_name(self):
        # 8 bytes cuts mid-name; 18 bytes is exactly the first NUL-terminated record.
        for limit in (8, 18):
            with self.subTest(limit=limit), patch.object(search, "OUTPUT_LIMIT", limit):
                result = self.call("tracked", ".")
            self.assertIn("[truncated, narrow search]", result)
            for secret in (".aws", ".gnupg", "ok.go", "keep.txt"):
                self.assertNotIn(secret, result)

    def test_private_directory_targets_rejected(self):
        # One spelling per env case family: macOS filesystems are case-insensitive.
        names = [".SSH", ".Codex", ".QWEN", ".git", ".GNUPG", ".aws", ".Env", ".env.local"]
        for name in names:
            (self.repo / "src" / name).mkdir(exist_ok=True)
            for mode in ("files", "text", "tracked"):
                kw = {"pattern": "x"} if mode == "text" else {}
                with self.subTest(name=name, mode=mode), patch.object(search, "execute") as execute:
                    with self.assertRaises(ValueError):
                        self.call(mode, f"src/{name}", **kw)
                    execute.assert_not_called()
        with patch.object(search, "execute") as execute:
            with self.assertRaises(ValueError):
                self.call("files", "deep/.QWEN")
            execute.assert_not_called()

    def test_files_and_text_exclude_private(self):
        for rel in (
            ".ssh/id_rsa",
            ".codex/auth.json",
            ".env",
            ".qwen/private.txt",
            ".gnupg/untracked.txt",
            ".aws/untracked/keys.txt",
            "src/.ENV.local",
            "sub/.GIT/config",
        ):
            self.write(rel, "TOKEN-secret\n")
        self.write("src/new.txt", "public\n")
        files = self.call("files")
        with_glob = self.call(glob="*")
        text = self.call("text", pattern="TOKEN-secret")
        for leaked in (".ssh", ".codex", ".env", ".qwen", ".gnupg", ".aws", ".GIT"):
            self.assertNotIn(leaked, files)
            self.assertNotIn(leaked, with_glob)
        self.assertIn("src/new.txt", files)
        self.assertEqual(text, "No matches.")

    def test_subprocess_environment_is_sanitized(self):
        overrides = {
            "GIT_DIR": str(self.base / "evil-gitdir"),
            "GIT_WORK_TREE": str(self.base),
            "GIT_CONFIG_PARAMETERS": "'core.bare=true'",
            "RIPGREP_CONFIG_PATH": str(self.base / "evil.rgcfg"),
            "MAKEFLAGS": "--evil",
            "PATH": os.pathsep.join([str(self.repo / "bin"), "relative-bin", os.environ["PATH"]]),
        }
        real_popen = subprocess.Popen
        seen = {}

        def capture(*args, **kwargs):
            seen["env"] = kwargs.get("env")
            return real_popen(*args, **kwargs)

        with patch.dict(os.environ, overrides), patch.object(search.subprocess, "Popen", side_effect=capture):
            result = self.call("tracked", ".")
        env = seen["env"]
        # The inherited GIT_DIR override did not leak, so the search still worked.
        self.assertIn("src/ok.go", result)
        for key in overrides:
            if key != "PATH":
                self.assertNotIn(key, env)
        entries = env["PATH"].split(os.pathsep)
        self.assertTrue(entries)
        self.assertTrue(all(os.path.isabs(entry) for entry in entries))
        for entry in entries:
            resolved = Path(entry).resolve()
            self.assertFalse(resolved.is_relative_to(self.repo), entry)
        self.assertNotIn("relative-bin", entries)

    def test_empty_path_cannot_select_cwd(self):
        self.write("rg", "#!/bin/sh\n: > marker\n").chmod(0o700)
        with patch.dict(os.environ, {"PATH": "."}), self.assertRaises(ValueError):
            self.call()
        self.assertFalse((self.repo / "marker").exists())

    def test_repo_local_tool_is_refused(self):
        marker = self.base / "marker"
        evil = self.repo / "evil"
        evil.mkdir()
        for tool in ("git", "rg"):
            script = evil / tool
            script.write_text(f"#!/bin/sh\n: > '{marker}'\n")
            script.chmod(0o755)
        alias = self.base / "alias-bin"
        alias.mkdir()
        for tool in ("git", "rg"):
            (alias / tool).symlink_to(evil / tool)
        with patch.dict(os.environ, {"PATH": os.pathsep.join([str(alias), os.environ["PATH"]])}):
            for mode in ("tracked", "files"):
                with self.subTest(mode=mode), self.assertRaisesRegex(ValueError, "inside the repository"):
                    self.call(mode)
        self.assertFalse(marker.exists())

    def test_work_area_protected(self):
        # External work directory (custom portable storage) containing the repository.
        external = self.base / "assignments" / "batch-1" / "search-events.jsonl"
        with patch.object(search, "execute") as execute:
            with self.assertRaises(ValueError):
                self.call(log=external)
            execute.assert_not_called()
        self.assertFalse(external.exists())
        # Ancestor and interior targets are rejected even with an explicit grant.
        work = self.base / "w"
        (work / "tmp").mkdir(parents=True)
        log = work / "assignments" / "batch-2" / "search-events.jsonl"
        roots = search.root_policy(self.repo, [self.base], [])
        for target in (str(self.base), str(work), str(work / "tmp")):
            with self.subTest(target=target), patch.object(search, "execute") as execute:
                with self.assertRaisesRegex(ValueError, "supervisor work"):
                    self.call(directory=target, roots=roots, log=log)
                execute.assert_not_called()
        self.assertFalse(log.exists())
        # A granted alias that canonicalizes to the work directory is still refused.
        alias = self.base / "alias-work"
        alias.symlink_to(work)
        roots = search.root_policy(self.repo, [alias], [])
        with patch.object(search, "execute") as execute:
            with self.assertRaisesRegex(ValueError, "supervisor work"):
                self.call(directory=str(alias), roots=roots, log=log)
            execute.assert_not_called()
        # A sibling repository search still works with the same log layout.
        self.assertIn("src/ok.go", self.call("tracked", ".", roots=roots, log=log))
        # A log outside the assignments layout implies no protected area.
        plain = self.base / "events.jsonl"
        roots = search.root_policy(self.repo, [self.base], [])
        self.assertIn("src/ok.go", self.call(directory=str(self.base), roots=roots, log=plain))

    def test_work_area_rejects_alternate_spelling(self):
        work = self.base / "private"
        (work / "logs").mkdir(parents=True)
        alias = self.base / "PRIVATE"
        if not alias.exists():
            alias.symlink_to(work)
        self.assertTrue(alias.samefile(work))
        log = work / "assignments" / "batch-2" / "search-events.jsonl"
        with patch.object(search, "execute") as execute:
            with self.assertRaisesRegex(ValueError, "supervisor work"):
                self.call(directory=alias / "logs", roots=[self.base], log=log)
            execute.assert_not_called()

    def test_nested_work_area_exempts_repository(self):
        nested = self.repo / ".qwen" / "work"
        log = nested / "assignments" / "batch-3" / "search-events.jsonl"
        self.write(".qwen/work/secret.txt", "work-secret\n")
        result = self.call(log=log)
        self.assertIn("src/ok.go", result)
        self.assertNotIn("work-secret", result)
        self.assertNotIn(".qwen", result)

    def test_malformed_globs_and_pathspecs_rejected(self):
        for glob in ("..", "../x", "/x", "~/x", "!*.go", "a/../../b", "a\\*.go"):
            with self.subTest(glob=glob), patch.object(search, "execute") as execute:
                with self.assertRaises(ValueError):
                    self.call(glob=glob)
                execute.assert_not_called()
        with patch.object(search, "execute") as execute:
            with self.assertRaises(ValueError):
                self.call("tracked", ".", glob="*.go")
            execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
