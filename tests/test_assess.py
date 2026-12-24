"""Offline regressions for the passive read-only assessment CLI."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import checkout

SCRIPT = Path(__file__).resolve().parents[1] / "skill" / "scripts" / "assess.py"


class AssessTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()

    def make_repo(self, name="repo"):
        repo = self.base / name
        repo.mkdir()
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo, check=True)
        return repo

    def run_cli(self, *args, env=None, cwd=None):
        return subprocess.run(
            [sys.executable, "-I", "-B", str(SCRIPT), *args],
            env=env,
            cwd=cwd or self.base,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )

    def report(self, *args, **kwargs):
        proc = self.run_cli(*args, **kwargs)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, "")
        return json.loads(proc.stdout)

    def refuse(self, *args, **kwargs):
        proc = self.run_cli(*args, **kwargs)
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, "")
        self.assertIn("assess:", proc.stderr)
        return proc

    def snapshot(self, repo):
        state = {}
        for root, dirs, files in os.walk(repo):
            dirs[:] = [d for d in dirs if d != ".git"]
            for name in files:
                path = Path(root) / name
                info = path.lstat()
                state[str(path.relative_to(repo))] = (
                    info.st_mode,
                    info.st_size,
                    path.read_bytes() if info.st_size <= 4096 else None,
                )
        return state, sorted(os.listdir(repo))

    def assert_unchanged(self, repo, before):
        self.assertEqual(self.snapshot(repo), before)

    def test_identity_only_proposal(self):
        repo = self.make_repo()
        (repo / "go.mod").write_text("module example.invalid\n\ngo 1.22\n")
        (repo / "package.json").write_text("{}\n")
        (repo / "QWEN.md").write_text("# native guidance\n")
        (repo / "AGENTS.md").write_text("# guidance\n")
        (repo / ".golangci.yml").write_text('version: "2"\n')
        (repo / "tests").mkdir()
        (repo / ".github" / "workflows").mkdir(parents=True)
        (repo / ".github" / "workflows" / "ci.yml").write_text("on: push\n")
        (repo / "Makefile").write_text(
            ".PHONY: all test qa\n"
            "all:\n\t@echo all\n"
            "test:\n\t@echo test\n"
            "qa:\n\t@echo qa\n"
            "weird-target:\n\t@echo weird\n"
        )
        report = self.report(str(repo))
        self.assertEqual(report["version"], 1)
        self.assertEqual(report["identity"], checkout.identify(repo))
        self.assertEqual(
            set(report["identity"]), {"root", "git_dir", "common_dir", "dev", "ino", "git_dev", "git_ino"}
        )
        self.assertEqual(report["profile"], {"version": 2, "identity": report["identity"]})
        self.assertNotIn("checks", report["identity"])
        self.assertNotIn("guidance", report["identity"])
        indicators = report["indicators"]
        self.assertEqual(indicators["manifests"], ["go.mod", "package.json"])
        self.assertNotIn("go", indicators)
        self.assertNotIn("python", indicators)
        self.assertNotIn("generic", indicators)
        self.assertIn("AGENTS.md", indicators["guidance"])
        self.assertIn("QWEN.md", indicators["guidance"])
        self.assertEqual(indicators["formatting"], [".golangci.yml"])
        self.assertEqual(indicators["tests"], ["tests"])
        self.assertEqual(indicators["ci"]["workflows"], ["ci.yml"])
        self.assertTrue(indicators["make"]["present"])
        self.assertIn("weird-target", indicators["make"]["targets"])
        self.assertNotIn(".PHONY", indicators["make"]["targets"])
        self.assertEqual(indicators["make"]["plausible"], ["test", "qa"])
        suggestions = report["suggestions"]
        self.assertIs(suggestions["trusted"], False)
        self.assertEqual(suggestions["argv"], [["make", "test"], ["make", "qa"]])
        self.assertNotIn("pytest", json.dumps(report))

    def test_manifests_are_flat_and_suggest_no_consumer_tools(self):
        """Manifests are filename observations, never approved vectors."""
        for name, with_make in (("mixed-bare", False), ("mixed-make", True)):
            with self.subTest(with_make=with_make):
                repo = self.make_repo(name)
                (repo / "go.mod").write_text("module example.invalid\n")
                (repo / "pyproject.toml").write_text("[project]\nname = 'demo'\n")
                (repo / "package.json").write_text('{"name": "demo"}\n')
                (repo / "README.md").write_text("# mixed\n")
                if with_make:
                    (repo / "Makefile").write_text(
                        "test:\n\t@: > EXECUTED\nqa:\n\t@echo qa\nweird-target:\n\t@echo weird\n"
                    )
                report = self.report(str(repo))
                indicators = report["indicators"]
                self.assertEqual(
                    indicators["manifests"],
                    ["go.mod", "pyproject.toml", "package.json"],
                )
                self.assertNotIn("example.invalid", json.dumps(report))
                plausible = ["test", "qa"] if with_make else []
                self.assertEqual(indicators["make"]["plausible"], plausible)
                self.assertEqual(report["suggestions"]["argv"], [["make", t] for t in plausible])
                self.assertIs(report["suggestions"]["trusted"], False)
                self.assertNotIn("pytest", json.dumps(report))
                self.assertFalse((repo / "EXECUTED").exists())

    def test_modifying_targets_are_inventoried_never_proposed(self):
        """Potentially modifying targets stay indicators, never argv."""
        repo = self.make_repo("modifying")
        (repo / "Makefile").write_text(
            "test:\n\t@: > PLAUSIBLE-RAN\n"
            "qa-fast:\n\t@: > QAFAST-RAN\n"
            "fmt-check:\n\t@: > FMTCHECK-RAN\n"
            "fmt:\n\t@: > FMT-RAN\n"
            "format:\n\t@: > FORMAT-RAN\n"
            "build:\n\t@: > BUILD-RAN\n"
            "clean:\n\t@: > CLEAN-RAN\n"
            "install:\n\t@: > INSTALL-RAN\n"
        )
        before = self.snapshot(repo)
        report = self.report(str(repo))
        make = report["indicators"]["make"]
        for target in ("test", "qa-fast", "fmt-check", "fmt", "format", "build", "clean", "install"):
            self.assertIn(target, make["targets"])
        self.assertEqual(make["plausible"], ["test", "qa-fast", "fmt-check"])
        self.assertEqual(make["modifying"], ["fmt", "format", "build", "clean", "install"])
        suggestions = report["suggestions"]
        self.assertIs(suggestions["trusted"], False)
        argv = suggestions["argv"]
        self.assertIn(["make", "qa-fast"], argv)
        self.assertIn(["make", "fmt-check"], argv)
        for forbidden in ("fmt", "format", "build", "clean", "install"):
            self.assertNotIn(["make", forbidden], argv)
        self.assertFalse(any(vector[1] in make["modifying"] for vector in argv))
        self.assertIn("safety", suggestions["note"])
        self.assertIn("shallow", suggestions["note"])
        self.assert_unchanged(repo, before)
        for marker in (
            "PLAUSIBLE-RAN",
            "QAFAST-RAN",
            "FMTCHECK-RAN",
            "FMT-RAN",
            "FORMAT-RAN",
            "BUILD-RAN",
            "CLEAN-RAN",
            "INSTALL-RAN",
        ):
            self.assertFalse((repo / marker).exists())

        only_modifying = self.make_repo("only-modifying")
        (only_modifying / "Makefile").write_text("clean:\n\t@echo clean\ninstall:\n\t@echo install\n")
        report = self.report(str(only_modifying))
        make = report["indicators"]["make"]
        self.assertEqual(make["plausible"], [])
        self.assertEqual(make["modifying"], ["clean", "install"])
        self.assertEqual(report["suggestions"]["argv"], [])
        self.assertIs(report["suggestions"]["trusted"], False)

    def test_symlinked_manifest_is_refused_not_followed(self):
        repo = self.make_repo("manifest-symlink")
        (repo / "real.txt").write_text("module example.invalid\n")
        (repo / "go.mod").symlink_to("real.txt")
        before = self.snapshot(repo)
        report = self.report(str(repo))
        self.assertEqual(report["indicators"]["manifests"], [])
        self.assertTrue(any("manifest" in risk and "symlink" in risk for risk in report["risks"]))
        self.assertEqual(report["suggestions"]["argv"], [])
        self.assert_unchanged(repo, before)

    def test_nested_directory_and_default_cwd(self):
        repo = self.make_repo()
        nested = repo / "src" / "deep"
        nested.mkdir(parents=True)
        for args, cwd in (((str(nested),), None), ((), str(repo))):
            with self.subTest(args=args, cwd=cwd):
                report = self.report(*args, cwd=cwd)
                self.assertEqual(report["identity"]["root"], str(repo))

    def test_repo_without_makefile(self):
        repo = self.make_repo("bare")
        (repo / "README.md").write_text("# bare\n")
        report = self.report(str(repo))
        make = report["indicators"]["make"]
        self.assertFalse(make["present"])
        self.assertEqual(make["plausible"], [])
        self.assertFalse(any(argv[0] == "make" for argv in report["suggestions"]["argv"]))

    def test_symlink_and_fifo_makefile_are_refused_not_followed(self):
        repo = self.make_repo("symlinked")
        target = repo / "real.mk"
        target.write_text("test:\n\t@touch EXECUTED\n")
        (repo / "Makefile").symlink_to("real.mk")
        before = self.snapshot(repo)
        report = self.report(str(repo))
        self.assertFalse(report["indicators"]["make"]["plausible"])
        self.assertTrue(any("Makefile" in risk and "symlink" in risk for risk in report["risks"]))
        self.assert_unchanged(repo, before)
        self.assertFalse((repo / "EXECUTED").exists())

        fifo_repo = self.make_repo("fifo")
        os.mkfifo(fifo_repo / "Makefile")
        report = self.report(str(fifo_repo))
        self.assertFalse(report["indicators"]["make"]["plausible"])
        self.assertTrue(any("Makefile" in risk and "non-regular" in risk for risk in report["risks"]))

    def test_ci_symlink_parents_are_refused(self):
        repo = self.make_repo("ci-symlink")
        elsewhere = repo / "elsewhere" / "workflows"
        elsewhere.mkdir(parents=True)
        (elsewhere / "ci.yml").write_text("on: push\n")
        (repo / ".github").symlink_to("elsewhere", target_is_directory=True)
        report = self.report(str(repo))
        self.assertEqual(report["indicators"]["ci"]["workflows"], [])
        self.assertTrue(any(".github" in risk and "symlink" in risk for risk in report["risks"]))

        linked = self.make_repo("ci-linked-file")
        (linked / ".github" / "workflows").mkdir(parents=True)
        real = linked / "ci.yml"
        real.write_text("on: push\n")
        (linked / ".github" / "workflows" / "link.yml").symlink_to("../../ci.yml")
        report = self.report(str(linked))
        self.assertNotIn("link.yml", report["indicators"]["ci"]["workflows"])
        self.assertTrue(any("workflow" in risk and "symlink" in risk for risk in report["risks"]))

    def test_malicious_project_files_are_never_executed(self):
        repo = self.make_repo("malicious")
        marker = repo / "MARKER"
        (repo / "Makefile").write_text("test:\n\t@: > MARKER\nqa:\n\t@: > MARKER\n")
        scripts = repo / "scripts"
        scripts.mkdir()
        evil = scripts / "evil.sh"
        evil.write_text(f"#!/bin/sh\n: > '{marker}'\n")
        evil.chmod(0o755)
        (repo / "go.mod").write_text("module example.invalid\n")
        (repo / ".github" / "workflows").mkdir(parents=True)
        (repo / ".github" / "workflows" / "deploy.yml").write_text("run: evil\n")
        (repo / "pyproject.toml").write_text("")
        (repo / "sitecustomize.py").write_text("open('MARKER', 'w').close()")
        before = self.snapshot(repo)
        report = self.report(cwd=repo)
        self.assertEqual(report["indicators"]["manifests"], ["go.mod", "pyproject.toml"])
        self.assertFalse(marker.exists())
        self.assert_unchanged(repo, before)
        self.assertIn(["make", "test"], report["suggestions"]["argv"])
        self.assertIs(report["suggestions"]["trusted"], False)

    def test_repository_local_git_is_refused(self):
        repo = self.make_repo("local-git")
        marker = repo / "FAKE-RAN"
        tools = repo / "bin"
        tools.mkdir()
        fake = tools / "git"
        fake.write_text(f"#!/bin/sh\n: > '{marker}'\n")
        fake.chmod(0o755)
        env = {**os.environ, "PATH": str(tools)}
        nested = repo / "nested"
        nested.mkdir()
        for directory in (repo, nested):
            proc = self.refuse(str(directory), env=env)
            self.assertIn("inside the checkout", proc.stderr)
        self.assertFalse(marker.exists())

    def test_relative_and_empty_path_are_refused(self):
        repo = self.make_repo("bad-path")
        for value in ("relative/bin", "", "bin:" + os.environ["PATH"].split(":")[0]):
            with self.subTest(path=value):
                proc = self.refuse(str(repo), env={**os.environ, "PATH": value})
                self.assertIn("absolute", proc.stderr)

    def test_untrusted_path_git_failure_is_reported_cleanly(self):
        repo = self.make_repo("failing-git")
        tools = self.base / "failing-bin"
        tools.mkdir()
        fake = tools / "git"
        fake.write_text("#!/bin/sh\necho boom >&2\nexit 3\n")
        fake.chmod(0o755)
        proc = self.refuse(str(repo), env={**os.environ, "PATH": str(tools)})
        self.assertIn("rev-parse", proc.stderr)

    def test_non_repository_and_usage_are_refused(self):
        plain = self.base / "plain"
        plain.mkdir()
        self.refuse(str(plain))
        proc = self.run_cli(str(self.base / "repo"), str(plain), str(self.base))
        self.assertEqual(proc.returncode, 2)
        self.assertIn("usage", proc.stderr)

    def test_workspace_config_and_make_include_risks(self):
        repo = self.make_repo("workspace")
        vscode = repo / ".vscode"
        vscode.mkdir()
        (vscode / "settings.json").write_text("{}\n")
        (repo / ".gitmodules").write_text('[submodule "x"]\n')
        (repo / "deps.mk").write_text("dep:\n\t@echo dep\n")
        (repo / "Makefile").write_text("include deps.mk\ntest:\n\t@echo test\n")
        report = self.report(str(repo))
        joined = " ".join(report["risks"])
        self.assertIn(".vscode/settings.json", joined)
        self.assertIn(".gitmodules", joined)
        self.assertIn("transitive make dependencies", joined)
        self.assertEqual(report["indicators"]["make"]["plausible"], ["test"])

    def test_sinclude_risk(self):
        repo = self.make_repo("optional")
        (repo / "Makefile").write_text("sinclude rules.mk\nqa:\n")
        report = self.report(str(repo))
        self.assertIn("transitive make dependencies", " ".join(report["risks"]))
        self.assertFalse(report["suggestions"]["trusted"])

    def test_oversized_makefile_is_refused(self):
        repo = self.make_repo("oversized")
        (repo / "Makefile").write_text("filler\n" * 10000)
        report = self.report(str(repo))
        make = report["indicators"]["make"]
        self.assertTrue(make["present"])
        self.assertEqual(make["targets"], [])
        self.assertTrue(any("Makefile" in risk and "65536" in risk for risk in report["risks"]))


if __name__ == "__main__":
    unittest.main()
