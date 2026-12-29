"""Offline regressions for the read-only portable preflight doctor."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import checkout
import doctor
import test_repos

GUIDANCE = "TOPSECRET guidance that must never be echoed"
MODEL = "secret-model-id"


class DoctorTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.home = self.base / "home"
        self.home.mkdir()
        self.repo = self.home / "Code" / "example project"
        self.repo.mkdir(parents=True)
        self.tools = self.base / "bin"
        self.tools.mkdir()
        (self.tools / "git").symlink_to(Path(shutil.which("git")).absolute())
        self.env = dict(
            HOME=str(self.home),
            PATH=str(self.tools),
            TMPDIR=str(self.base),
            GIT_CONFIG_NOSYSTEM="1",
            GIT_ALLOW_PROTOCOL="",
        )
        self.config = self.home / ".config" / "qwen-handoff"
        self.projects = self.config / "projects"
        self.projects.mkdir(parents=True)
        for folder in (self.home / ".config", self.config, self.projects):
            folder.chmod(0o700)
        self.doctor = Path(__file__).resolve().parents[1] / "skill" / "scripts" / "doctor.py"
        test_repos.initialize(self.repo)
        self.launcher = self.write_launcher(self.tools / "qwen")
        self.checker = self.write_launcher(self.tools / "checker")

    def git(self, *args, cwd=None, **kwargs):
        return subprocess.run(["git", *args], cwd=cwd or self.repo, env=self.env, check=True, **kwargs)

    def write_launcher(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("#!/bin/sh\n: > unexpected-launch\nexit 0\n")
        path.chmod(0o755)
        return path

    def write_profile(self, name, **overrides):
        data = {"version": 2, "identity": checkout.identify(self.repo)}
        data.update(overrides)
        path = self.projects / f"{name}.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        path.chmod(0o600)
        return path

    def invoke(self, *args, cwd=None, env=None, code):
        process = subprocess.run(
            [sys.executable, "-I", "-B", str(self.doctor), *args],
            cwd=cwd or self.repo,
            env=env or self.env,
            text=True,
            capture_output=True,
            timeout=15,
        )
        self.assertEqual(process.returncode, code, process.stdout + process.stderr)
        self.assertEqual(process.stderr, "", process.stdout)
        self.assertTrue(
            process.stdout.startswith("ok: checkout identity verified")
            or process.stdout.startswith("fail: not a trusted Git checkout"),
            process.stdout,
        )
        return process.stdout

    def profile(self, **overrides):
        overrides.setdefault("model", MODEL)
        overrides.setdefault("launcher", str(self.launcher))
        overrides.setdefault("checks", [[str(self.checker), "--fast"]])
        overrides.setdefault("final_checks", [[str(self.checker), "--qa"]])
        overrides.setdefault("guidance", GUIDANCE)
        self.write_profile("demo", **overrides)

    # -- success ------------------------------------------------------------

    def test_tuning_note_is_optional_and_does_not_discover_client_configuration(self):
        self.profile()
        settings = self.home / ".qwen/settings.json"
        settings.parent.mkdir()
        settings.write_text("private invalid settings")
        out = self.invoke("--profile", "demo", code=0)
        self.assertIn("Optional Qwen Code 0.32.0", out)
        self.assertIn("contextWindowSize", out)
        self.assertNotIn("private invalid settings", out)
        self.assertEqual(settings.read_text(), "private invalid settings")
        self.assertFalse((self.repo / "unexpected-launch").exists())

    def test_reasoning_diagnostics_are_conditional_and_passive(self):
        args = ("--profile", "demo")
        select = ("--reasoning-effort", "quick")
        self.profile()
        self.assertNotIn("reasoning", self.invoke(*args, code=0))
        self.assertIn("requires a project profile", self.invoke(*args, *select, code=1))
        self.profile(reasoning_effort_env=["quick", "deep"])
        self.assertIn("warn: reasoning unavailable", self.invoke(*args, code=0))
        self.assertIn("fail: reasoning unavailable", self.invoke(*args, *select, code=1))
        native = self.repo / ".qwen"
        native.mkdir()
        (native / ".env").touch()
        (native / "settings.json").write_text(
            '{"model":{"reasoningEffort":"${QWEN_HANDOFF_REASONING_EFFORT}"}}'
        )
        out = self.invoke(*args, *select, code=0)
        self.assertIn("least to most: quick, deep", out)
        self.assertIn("provider support unverified", out)
        self.assertIn("profile model", self.invoke(*args, *select, "--model", "other", code=1))
        self.assertFalse((self.repo / "unexpected-launch").exists())

    def test_required_python_bindings(self):
        self.assertIsNone(doctor.runtime.platform_issue())
        for key in (
            "waitid",
            "WNOWAIT",
            "WNOHANG",
            "CLD_EXITED",
            "CLD_KILLED",
            "CLD_DUMPED",
            "killpg",
            "fwalk",
        ):
            with patch.object(doctor.runtime, "os", spec=[name for name in dir(os) if name != key]):
                result = list(doctor.preflight())
                self.assertEqual(len(result), 1)
                self.assertEqual(result[0][0], "fail")
                self.assertIn(key, result[0][1])

    def test_protected_paths_match_launch_rules(self):
        for path in (".git/config", "nested/.git/HEAD", "src/../config", "src//config"):
            with self.subTest(path=path):
                self.profile(protect=[path])
                self.assertIn("protect", self.invoke("--profile", "demo", code=1))
        self.profile(protect=[".github/workflows/build.yml", "nested/.gitignore"])
        self.invoke("--profile", "demo", code=0)

    def test_artifact_preflight_never_creates_directories(self):
        target = self.home / "new" / "state"
        self.profile(artifact_root=str(target))
        self.invoke("--profile", "demo", code=0)
        self.assertFalse(target.parent.exists())
        link = self.home / "link"
        link.symlink_to(self.home)
        public = self.home / "public"
        public.mkdir()
        public.chmod(0o755)
        for root in (
            self.repo,
            self.repo.parent,
            self.repo / ".git",
            public,
            link / "state",
            self.launcher / "state",
        ):
            with self.subTest(root=root):
                self.profile(artifact_root=str(root))
                self.assertIn("artifact root", self.invoke("--profile", "demo", code=1))
                with self.assertRaises((ValueError, OSError)):
                    doctor.runtime.work_directory(checkout.identify(self.repo), root)
        self.assertFalse((self.home / "state").exists())

    def test_metadata_alias_never_becomes_an_empty_protection(self):
        for path in (".GIT/config", "other/.Git/HEAD"):
            self.profile(protect=[path])
            self.assertIn("protect", self.invoke("--profile", "demo", code=1))
            with self.assertRaisesRegex(ValueError, "outside .git"):
                doctor.config.workspace.policy({}, [path])

    def test_legacy_guidance_warning_does_not_block_or_disclose(self):
        self.profile(guidance="Keep this private. Run mcp__scoped__make_qa.")
        output = self.invoke("--profile", "demo", code=0)
        self.assertIn("warn: review guidance", output)
        self.assertNotIn("Keep this private", output)

    def test_verification_source_and_legacy_migration(self):
        make = str(self.write_launcher(self.tools / "make"))
        user = self.config / "user.json"
        user.write_text(json.dumps(dict(version=1, verification=GUIDANCE)))
        user.chmod(0o600)
        for fields, expected in (
            (dict(checks=[], final_checks=[]), "Qwen uses user verification"),
            (dict(checks=[[make, "qa-fast"]]), "supervisor-only"),
            (dict(verification=GUIDANCE), "Qwen uses project verification"),
            (dict(verification=GUIDANCE, final_checks=[[make, "qa"]]), "remove full Make QA"),
        ):
            self.profile(**fields)
            output = self.invoke("--profile", "demo", code=0)
            self.assertIn(expected, output)
            self.assertNotIn(GUIDANCE, output)
            if "remove" in expected:
                self.assertIn("Qwen owns the legacy", output)
                self.assertIn("protect", output)
        self.assertFalse((self.repo / "unexpected-launch").exists())

    def test_profile_success_is_readonly_and_secret_free(self):
        self.profile()
        output = self.invoke("--profile", "demo", code=0)
        for line in (
            "ok: checkout identity verified",
            "ok: git HEAD exists",
            "ok: external profile loaded; identity matches",
            "ok: model supplied",
            "ok: launcher resolves",
            "ok: all configured validation executables resolve",
        ):
            self.assertIn(line, output.splitlines())
        self.assertNotIn(GUIDANCE, output)
        self.assertNotIn(MODEL, output)
        self.assertNotIn(str(self.launcher), output)
        self.assertNotIn(str(self.checker), output)
        self.assertIn("note:", output.splitlines()[-1])
        for keyword in (
            "stream-json",
            "partial message deltas",
            "--append-system-prompt",
            "structured results",
            "native shell permissions",
            "workspace trust",
            "--max-wall-time",
        ):
            self.assertIn(keyword, output)
        self.assertEqual(self.git("status", "--porcelain", capture_output=True, text=True).stdout, "")

    def test_model_only_success_warns_about_missing_validation(self):
        output = self.invoke("--model", "synthetic", code=0)
        self.assertIn("ok: model supplied", output.splitlines())
        self.assertIn("ok: launcher resolves", output.splitlines())
        self.assertIn("approved plan in the assignment", output)

    # -- refusals -------------------------------------------------------------

    def test_model_or_profile_is_required(self):
        for args in (("--model", ""), ("--model", "   ")):
            with self.subTest(args=args):
                output = self.invoke(*args, code=1)
                self.assertIn(
                    "fail: specify --model or --profile with a configured model", output.splitlines()
                )

    def test_profile_without_model_is_refused(self):
        self.write_profile("demo", identity=checkout.identify(self.repo), launcher=str(self.launcher))
        output = self.invoke("--profile", "demo", code=1)
        self.assertIn("fail: specify --model or --profile with a configured model", output.splitlines())

    def test_not_a_git_checkout(self):
        output = self.invoke("--model", "synthetic", cwd=self.base, code=1)
        self.assertIn("fail: not a trusted Git checkout:", output.splitlines()[0])

    def test_missing_git_head(self):
        repo = self.base / "unborn"
        repo.mkdir()
        self.git("init", "-q", "-b", "main", cwd=repo)
        output = self.invoke("--model", "synthetic", cwd=repo, code=1)
        self.assertIn("fail: git HEAD missing: no commit yet; make an initial commit", output.splitlines())

    def test_missing_ripgrep(self):
        tools = self.base / "bin-no-rg"
        tools.mkdir()
        (tools / "git").symlink_to(Path(shutil.which("git")).absolute())
        self.write_launcher(tools / "qwen")
        env = dict(self.env, PATH=str(tools))
        output = self.invoke("--model", "synthetic", env=env, code=0)
        lines = output.splitlines()
        self.assertNotIn("ripgrep", output)
        self.assertIn("ok: launcher resolves", lines)

    def test_unresolvable_launcher(self):
        self.launcher.unlink()
        output = self.invoke("--model", "synthetic", code=1)
        self.assertIn(
            "fail: launcher must be an absolute normalized executable file outside the checkout",
            output.splitlines(),
        )

    def test_bad_cli_launchers(self):
        for value in ("qwen", str(self.repo / "qwen"), str(self.repo), "bin/qwen"):
            with self.subTest(value=value):
                output = self.invoke("--model", "synthetic", "--launcher", value, code=1)
                self.assertIn(
                    "fail: launcher must be an absolute normalized executable file outside the checkout",
                    output.splitlines(),
                )

    def test_checkout_path_warning_is_fatal(self):
        env = dict(self.env, PATH=os.pathsep.join(map(str, (self.tools, self.repo))))
        output = self.invoke("--model", MODEL, env=env, code=1)
        self.assertIn("PATH must exclude the checkout", output)

    def test_retired_formatter_explains_migration(self):
        self.profile(formatter=str(self.checker))
        self.assertIn("formatter", self.invoke("--profile", "demo", code=1))

    def test_missing_validation_executable(self):
        self.profile(checks=[[str(self.base / "missing" / "checker"), "--fast"]])
        output = self.invoke("--profile", "demo", code=1)
        self.assertIn(
            "fail: validation command 1 is not an executable file outside the checkout", output.splitlines()
        )
        self.assertIn("ok: launcher resolves", output.splitlines())
        self.assertNotIn("ok: all configured validation executables resolve", output)

    # -- profile handling -----------------------------------------------------

    def test_missing_profile(self):
        output = self.invoke("--profile", "ghost", code=1)
        self.assertRegex(output, r"(?m)^fail: external profile rejected: .+")

    def test_malformed_profiles(self):
        cases = (
            ("bad/name", None),
            ("../escape", None),
            ("demo", "not json at all"),
            ("demo", '{"version": 2, "identity": {}}'),
        )
        for index, (name, raw) in enumerate(cases):
            with self.subTest(index=index, name=name):
                if raw is not None:
                    path = self.projects / f"{name}.json"
                    path.write_text(raw, encoding="utf-8")
                    path.chmod(0o600)
                output = self.invoke("--profile", name, code=1)
                self.assertRegex(output, r"(?m)^fail: external profile rejected: .+")

    def test_identity_mismatch(self):
        self.profile(identity={**checkout.identify(self.repo), "root": "/srv/other"})
        output = self.invoke("--profile", "demo", code=1)
        self.assertIn("fail: profile identity does not match this checkout", output.splitlines())

    def test_launcher_conflicts_with_profile(self):
        output = self.invoke("--profile", "demo", "--launcher", str(self.launcher), code=1)
        self.assertIn(
            "fail: a profile owns launcher and validation commands; drop --launcher", output.splitlines()
        )

    def test_configuration_inside_checkout_is_refused(self):
        repo = self.base / "overlap"
        repo.mkdir()
        self.git("init", "-q", "-b", "main", cwd=repo)
        self.git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "--allow-empty",
            "-qm",
            "fixture",
            cwd=repo,
        )
        home = repo / "home"
        home.mkdir()
        env = dict(self.env, HOME=str(home))
        output = self.invoke("--profile", "demo", cwd=repo, env=env, code=1)
        self.assertIn(
            "fail: external profile rejected: configuration must be external to the checkout",
            output.splitlines(),
        )


if __name__ == "__main__":
    unittest.main()
