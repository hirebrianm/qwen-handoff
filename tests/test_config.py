"""Offline regressions for external profile loading and validation. Run with python3 -B."""

import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import config


class ProfileTest(unittest.TestCase):
    def test_project_validators_are_language_neutral(self):
        for name in ("gofmt", "GOFMT", "custom-validator"):
            vector = [[f"/tools/{name}", "-l", "src"]]
            self.assertEqual(config._argv_list(vector, "project", "checks"), vector)

    def test_legacy_profile_never_converts_write_commands_to_checks(self):
        for suffix in ([], ["-s"], ["-s", "-w"], ["-w", "-s", "main.go"], ["-s", "-w", "main.go"]):
            with self.assertRaisesRegex(ValueError, "version 2"):
                config._validate_project({"version": 1, "checks": [["/tools/gofmt", *suffix]]}, "legacy")

    def test_retired_routing_is_checked_before_merging(self):
        profile = config._validate_user({"version": 1, "isolate_client": False}, "user")
        self.assertEqual(profile, {"version": 1})
        for validate in (config._validate_user, config._validate_project):
            for key, values in (
                ("client_settings", ["", None, "/file"]),
                ("isolate_client", [True, 0, "false"]),
            ):
                for value in values:
                    with self.assertRaisesRegex(ValueError, "private routing retired"):
                        validate({key: value}, "layer")

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.config = self.home / ".config" / "qwen-handoff"
        self.projects = self.config / "projects"
        self.projects.mkdir(parents=True)
        for folder in (self.home / ".config", self.config, self.projects):
            folder.chmod(0o700)
        patcher = patch.object(Path, "home", return_value=self.home)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.write_user({"version": 1})
        self.write_project("demo", self.project())

    def write_user(self, data):
        (self.config / "user.json").write_text(json.dumps(data), encoding="utf-8")
        (self.config / "user.json").chmod(0o600)

    def write_project(self, name, data):
        path = self.projects / f"{name}.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        path.chmod(0o600)

    def project(self, **overrides):
        data = {
            "version": 2,
            "identity": {
                "root": "/srv/demo",
                "git_dir": "/srv/demo/.git",
                "common_dir": "/srv/demo/.git",
                "dev": 1,
                "ino": 2,
                "git_dev": 3,
                "git_ino": 4,
            },
        }
        data.update(overrides)
        return data

    def test_verification_is_plain_text_and_project_replaces_common(self):
        common = "verify ${TOOL}  {files}\\n次"
        self.write_user({"version": 1, "verification": common})
        self.assertEqual(config.load_profile("demo")["verification"], common)
        self.write_project("demo", self.project(verification="local"))
        profile = config.load_profile("demo")
        self.assertEqual((profile["verification"], profile["verification_source"]), ("local", "project"))

    def test_reasoning_approval_requires_its_own_project_model(self):
        project = self.project(reasoning_effort_env=["quick"])
        self.write_user({"version": 1, "model": "first"})
        self.write_project("reviewed", project)
        with self.assertRaisesRegex(ValueError, "model"):
            config.load_profile("reviewed")
        for invalid in (None, "  ", 1):
            self.write_project("reviewed", dict(project, model=invalid))
            with self.subTest(model=invalid), self.assertRaisesRegex(ValueError, "model"):
                config.load_profile("reviewed")

        self.write_project("reviewed", dict(project, model="first"))
        self.write_user({"version": 1, "model": "second"})
        self.assertEqual(config.load_profile("reviewed")["model"], "first")
        self.assertEqual(config.load_profile("demo")["model"], "second")

    def test_reasoning_approval_is_ordered_and_project_only(self):
        efforts = ["swift", "careful_2", "extended-3"]
        self.write_project("demo", self.project(model="fixture", reasoning_effort_env=efforts))
        self.assertEqual(config.load_profile("demo")["reasoning_effort_env"], efforts)
        for invalid in (None, [], "low", [False], [""], ["a", "a"], ["a b"], ["x\n"], ["a" * 65]):
            with self.subTest(value=invalid), self.assertRaisesRegex(ValueError, "reasoning_effort_env"):
                config._validate_project(
                    self.project(model="fixture", reasoning_effort_env=invalid), "project"
                )
        self.write_user({"version": 1, "reasoning_effort_env": efforts})
        with self.assertRaisesRegex(ValueError, "unknown fields"):
            config.load_profile("demo")

    def test_reasoning_binding_reads_only_bounded_regular_settings(self):
        folder = self.home / ".qwen"
        folder.mkdir()
        dotenv = folder / ".env"
        settings = folder / "settings.json"
        dotenv.touch()
        settings.write_text('{"model":{"reasoningEffort":"${QWEN_HANDOFF_REASONING_EFFORT}"}}')
        with patch.object(os, "open", wraps=os.open) as opened:
            config.check_reasoning_files(self.home)
            self.assertEqual([c.args[0] for c in opened.call_args_list], [folder, "settings.json"])
        for target in (folder, dotenv, settings):
            real = target.rename(target.with_suffix(".original"))
            target.symlink_to(real)
            with self.subTest(link=target), self.assertRaises(ValueError):
                config.check_reasoning_files(self.home)
            target.unlink()
            real.rename(target)
        for target in (dotenv, settings):
            extra = folder / "alias"
            extra.hardlink_to(target)
            with self.assertRaises(ValueError):
                config.check_reasoning_files(self.home)
            extra.unlink()
        for data in (b" ", b"[]", b"\xff", b" " * 65537, b'{"private":0,"private":1}', b'{"model":null}'):
            settings.write_bytes(data)
            with self.assertRaises(ValueError) as caught:
                config.check_reasoning_files(self.home)
            self.assertNotIn("private", str(caught.exception))
        settings.unlink()
        os.mkfifo(settings)
        with self.assertRaises(ValueError):
            config.check_reasoning_files(self.home)

    def test_invalid_verification_at_either_layer_is_rejected_before_merge(self):
        for value in (None, 0, [], {}, False, "  ", "x\x00y", "\ud800", "x" * 65536):
            for user in (True, False):
                self.write_user(dict(version=1, verification=value if user else "valid"))
                self.write_project("demo", self.project(verification="override" if user else value))
                with self.subTest(user=user, kind=type(value)), self.assertRaises(ValueError):
                    config.load_profile("demo")

    def test_valid_merge(self):
        self.write_user(
            {
                "version": 1,
                "model": "shared-model",
                "launcher": "/opt/launcher",
                "artifact_root": "/shared/artifacts",
            }
        )
        self.write_project(
            "demo",
            self.project(
                model="project-model",
                guidance="Run checks before review",
                checks=[["/usr/bin/make", "check"]],
                final_checks=[["/usr/bin/make", "qa"]],
            ),
        )
        profile = config.load_profile("demo")
        self.assertEqual(profile["version"], 2)
        self.assertEqual(profile["model"], "project-model")
        self.assertEqual(profile["launcher"], "/opt/launcher")
        self.assertEqual(profile["artifact_root"], "/shared/artifacts")
        self.assertEqual(profile["identity"], self.project()["identity"])
        self.assertEqual(profile["guidance"], "Run checks before review")
        self.assertEqual(profile["checks"], [["/usr/bin/make", "check"]])
        self.assertEqual(profile["final_checks"], [["/usr/bin/make", "qa"]])

    def test_user_defaults_survive_without_override(self):
        self.write_user(
            {"version": 1, "model": "shared-model", "launcher": "/opt/launcher", "artifact_root": "/shared"}
        )
        self.assertEqual(config.load_profile("demo")["model"], "shared-model")

    def test_absent_settings_stay_absent(self):
        self.assertEqual(set(config.load_profile("demo")), {"version", "identity"})
        (self.config / "user.json").unlink()
        self.assertEqual(set(config.load_profile("demo")), {"version", "identity"})

    def test_update_preference_never_enters_or_comes_from_project(self):
        for enabled in (True, False):
            self.write_user({"version": 1, "check_for_updates": enabled})
            self.assertIs(config.load_user()["check_for_updates"], enabled)
            self.write_project("demo", self.project())
            self.assertEqual(set(config.load_profile("demo")), {"version", "identity"})
            self.write_project("demo", self.project(check_for_updates=not enabled))
            with self.assertRaisesRegex(ValueError, "unknown fields"):
                config.load_profile("demo")
        for value in (1, 0, 1.0, None, "true", "false", [], {}):
            self.write_user({"version": 1, "check_for_updates": value})
            with self.assertRaisesRegex(ValueError, "must be a boolean"):
                config.load_user()

    def test_unicode_and_spaces(self):
        guidance = "日本語の指示 — 空白   是有意义\n第二行"
        self.write_user({"version": 1, "model": "model with spaces"})
        self.write_project(
            "demo", self.project(guidance=guidance, checks=[["/opt/my tools/check", "--flag", "a b"]])
        )
        profile = config.load_profile("demo")
        self.assertEqual(profile["guidance"], guidance)
        self.assertEqual(profile["checks"][0][0], "/opt/my tools/check")
        self.assertEqual(profile["model"], "model with spaces")

    def test_unpaired_surrogates_rejected(self):
        escaped = json.dumps("ok\ud800tail")
        self.assertEqual(escaped, '"ok\\ud800tail"')
        cases = {
            "guidance": {"version": 2, "identity": self.project()["identity"], "guidance": "ok\ud800tail"},
            "identity-root": {
                "version": 2,
                "identity": {**self.project()["identity"], "root": "/srv/\ud800"},
            },
            "checks-arg": {
                "version": 2,
                "identity": self.project()["identity"],
                "checks": [["/bin/check", "ok\ud800tail"]],
            },
        }
        for label, payload in cases.items():
            with self.subTest(label):
                (self.projects / "demo.json").write_text(json.dumps(payload), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "surrogate"):
                    config.load_profile("demo")
        (self.config / "user.json").write_text(
            json.dumps({"version": 1, "model": "ok\udfff"}), encoding="utf-8"
        )
        with self.assertRaisesRegex(ValueError, "surrogate"):
            config.load_profile("demo")

    def test_identity_must_be_object(self):
        for bad in (None, [], "identity", 7):
            with self.subTest(bad=repr(bad)):
                payload = {**self.project(), "identity": bad}
                (self.projects / "demo.json").write_text(json.dumps(payload), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "identity.*must be a JSON object"):
                    config.load_profile("demo")

    def test_name_boundaries(self):
        for name in ("a", "A9", "x" * 64, "a_b-c9"):
            self.write_project(name, self.project())
            with self.subTest(name=name[:8]):
                self.assertEqual(config.load_profile(name)["version"], 2)
        for name in (
            "",
            "-demo",
            "_demo",
            ".demo",
            "de/vo",
            "de\\vo",
            "de mo",
            "de.vo",
            "x" * 65,
            "名前",
            "demo\n",
            None,
            7,
        ):
            with self.subTest(name=repr(name)):
                with self.assertRaises(ValueError):
                    config.load_profile(name)

    def test_missing_required_profile(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            config.load_profile("absent")

    def test_missing_directories(self):
        empty = self.home / "empty"
        empty.mkdir()
        with patch.object(Path, "home", return_value=empty):
            with self.assertRaisesRegex(ValueError, r"\.config: directory is missing"):
                config.load_profile("demo")
        shutil.rmtree(self.config)
        with self.assertRaisesRegex(ValueError, "qwen-handoff: directory is missing"):
            config.load_profile("demo")

    def test_no_auto_creation(self):
        (self.config / "user.json").unlink()
        (self.projects / "demo.json").unlink()
        with self.assertRaises(ValueError):
            config.load_profile("demo")
        self.assertFalse((self.config / "user.json").exists())
        self.assertFalse((self.projects / "demo.json").exists())

    def test_symlinked_files_rejected(self):
        real = self.home / "real.json"
        real.write_text(json.dumps(self.project()), encoding="utf-8")
        real.chmod(0o600)
        (self.config / "user.json").unlink()
        os.symlink(real, self.config / "user.json")
        with self.assertRaisesRegex(ValueError, "user.json.*symlink"):
            config.load_profile("demo")
        (self.config / "user.json").unlink()
        (self.projects / "demo.json").unlink()
        os.symlink(real, self.projects / "demo.json")
        with self.assertRaisesRegex(ValueError, "projects/demo.json.*symlink"):
            config.load_profile("demo")

    def test_symlinked_config_parent_rejected(self):
        outside = self.home / "outside"
        shutil.move(str(self.home / ".config"), str(outside))
        os.symlink(outside, self.home / ".config")
        with self.assertRaisesRegex(ValueError, r"\.config: must not be a symlink"):
            config.load_profile("demo")

    def test_symlinked_config_root_rejected(self):
        outside = self.home / "outside"
        shutil.move(str(self.config), str(outside))
        os.symlink(outside, self.config)
        with self.assertRaisesRegex(ValueError, "qwen-handoff: must not be a symlink"):
            config.load_profile("demo")

    def test_symlinked_projects_dir_rejected(self):
        outside = self.home / "outside-projects"
        shutil.move(str(self.projects), str(outside))
        os.symlink(outside, self.projects)
        with self.assertRaisesRegex(ValueError, "projects: must not be a symlink"):
            config.load_profile("demo")

    def test_fifo_rejected(self):
        (self.config / "user.json").unlink()
        os.mkfifo(self.config / "user.json")
        with self.assertRaisesRegex(ValueError, "regular file"):
            config.load_profile("demo")

    def test_hardlink_rejected(self):
        os.link(self.projects / "demo.json", self.home / "copy.json")
        with self.assertRaisesRegex(ValueError, "hard link"):
            config.load_profile("demo")

    def test_public_file_rejected(self):
        (self.config / "user.json").chmod(0o644)
        with self.assertRaisesRegex(ValueError, "group or other"):
            config.load_profile("demo")
        (self.config / "user.json").chmod(0o600)
        (self.projects / "demo.json").chmod(0o606)
        with self.assertRaisesRegex(ValueError, "group or other"):
            config.load_profile("demo")

    def test_public_directory_rejected(self):
        self.config.chmod(0o755)
        with self.assertRaisesRegex(ValueError, "group or other"):
            config.load_profile("demo")
        self.config.chmod(0o700)
        self.projects.chmod(0o751)
        with self.assertRaisesRegex(ValueError, "group or other"):
            config.load_profile("demo")

    def test_config_parent_writeability(self):
        parent = self.home / ".config"
        parent.chmod(0o755)
        self.assertEqual(config.load_profile("demo")["version"], 2)
        parent.chmod(0o775)
        with self.assertRaisesRegex(ValueError, r"\.config: must not be writable"):
            config.load_profile("demo")
        parent.chmod(0o752)
        with self.assertRaisesRegex(ValueError, r"\.config: must not be writable"):
            config.load_profile("demo")
        parent.chmod(0o700)

    def test_malformed_json(self):
        cases = [
            b"",
            b"{",
            b'{"version": 1,}',
            b"[]",
            b"null",
            b"\xff\xfe{",
            b'{"version": 1, "version": 1}',
            b'{"version": 1, "identity": {"root": "/a", "root": "/b"}}',
            b'{"version": NaN}',
            b'\xef\xbb\xbf{"version": 1}',
        ]
        for payload in cases:
            with self.subTest(payload=payload[:12]):
                (self.projects / "demo.json").write_bytes(payload)
                with self.assertRaises(ValueError):
                    config.load_profile("demo")

    def test_malformed_user_json(self):
        (self.config / "user.json").write_text('{"version": 1, "model": }', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "user.json"):
            config.load_profile("demo")

    def test_project_schema_rejections(self):
        identity = self.project()["identity"]
        base = self.project()
        cases = {
            "old-version": {**base, "version": 1},
            "version-true": {**base, "version": True},
            "version-string": {**base, "version": "1"},
            "version-float": {**base, "version": 1.0},
            "no-version": {"identity": identity},
            "no-identity": {"version": 2},
            "unknown-root": {**base, "extra": 1},
            "identity-unknown": {**base, "identity": {**identity, "extra": "/x"}},
            "identity-null": {**base, "identity": None},
            "identity-list": {**base, "identity": []},
            "identity-string": {**base, "identity": "identity"},
            "identity-number": {**base, "identity": 7},
            "identity-missing": {**base, "identity": {k: v for k, v in identity.items() if k != "root"}},
            "identity-relative": {**base, "identity": {**identity, "root": "relative/path"}},
            "identity-unnormalized": {**base, "identity": {**identity, "root": "/a/../b"}},
            "identity-double-slash": {**base, "identity": {**identity, "root": "//a/b"}},
            "identity-bool": {**base, "identity": {**identity, "dev": True}},
            "identity-negative": {**base, "identity": {**identity, "ino": -1}},
            "identity-float": {**base, "identity": {**identity, "git_dev": 3.0}},
            "identity-string-number": {**base, "identity": {**identity, "git_ino": "4"}},
            "guidance-blank": {**base, "guidance": "   "},
            "guidance-nul": {**base, "guidance": "a\0b"},
            "retired": {**base, "go": True},
            "retired-false": {**base, "go": False},
            "relative-formatter": {**base, "formatter": "local"},
            "go-string": {**base, "go": "yes"},
            "go-int": {**base, "go": 1},
            "checks-not-list": {**base, "checks": "make check"},
            "checks-empty-argv": {**base, "checks": [[]]},
            "checks-empty-arg": {**base, "checks": [["/bin/check", ""]]},
            "checks-relative-exec": {**base, "checks": [["make", "qa"]]},
            "checks-flat": {**base, "checks": [["/bin/check", "arg"], "/bin/other"]},
            "checks-number-arg": {**base, "checks": [["/bin/check", 5]]},
            "launcher-relative": {**base, "launcher": "bin/launcher"},
            "model-blank": {**base, "model": ""},
            "artifact-unnormalized": {**base, "artifact_root": "/artifacts/"},
        }
        for label, payload in cases.items():
            with self.subTest(label):
                (self.projects / "demo.json").write_text(json.dumps(payload), encoding="utf-8")
                with self.assertRaises(ValueError):
                    config.load_profile("demo")

    def test_user_schema_rejections(self):
        cases = {
            "version-2": {"version": 2},
            "version-true": {"version": True},
            "no-version": {"model": "x"},
            "unknown-identity": {"version": 1, "identity": {}},
            "model-number": {"version": 1, "model": 5},
            "model-blank": {"version": 1, "model": " "},
            "launcher-relative": {"version": 1, "launcher": "rel/path"},
            "artifact-home": {"version": 1, "artifact_root": "~/artifacts"},
            "model-surrogate": {"version": 1, "model": "ok\ud800"},
        }
        for label, payload in cases.items():
            with self.subTest(label):
                (self.config / "user.json").write_text(json.dumps(payload), encoding="utf-8")
                with self.assertRaises(ValueError):
                    config.load_profile("demo")

    def test_size_limit(self):
        template = json.dumps({**self.project(), "guidance": "PLACEHOLDER"})
        filler = config.MAX_FILE_BYTES - len(template) + len("PLACEHOLDER")
        payload = template.replace("PLACEHOLDER", "a" * filler)
        self.assertEqual(len(payload), config.MAX_FILE_BYTES)
        (self.projects / "demo.json").write_text(payload, encoding="utf-8")
        self.assertEqual(len(config.load_profile("demo")["guidance"]), filler)
        (self.projects / "demo.json").write_text(payload + " ", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "limit"):
            config.load_profile("demo")

    def test_settings_are_not_executed_or_resolved(self):
        self.write_project(
            "demo",
            self.project(
                launcher="/nonexistent/launcher",
                artifact_root="/nonexistent/artifacts",
                checks=[["/nonexistent/check", "arg"]],
                final_checks=[["/nonexistent/final"]],
                guidance="/nonexistent/guidance",
            ),
        )
        profile = config.load_profile("demo")
        self.assertEqual(profile["launcher"], "/nonexistent/launcher")
        self.assertEqual(profile["artifact_root"], "/nonexistent/artifacts")


class InitTest(unittest.TestCase):
    """CLI regressions for --init [--apply]; every run uses a synthetic home."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        patcher = patch.object(Path, "home", return_value=self.home)
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_init(self, *flags):
        out, err = io.StringIO(), io.StringIO()
        try:
            with redirect_stdout(out), redirect_stderr(err):
                code = config.main(list(flags))
        except SystemExit as exc:
            return exc.code, out.getvalue(), err.getvalue()
        return code, out.getvalue(), err.getvalue()

    def tree(self):
        config = self.home / ".config" / "qwen-handoff"
        return config, config / "projects", config / "user.json"

    def test_installed_entry_point_preview_and_apply(self):
        command = [sys.executable, "-IB", config.__file__, "--init"]
        for args in ([], ["--apply"]):
            subprocess.run(
                [*command, *args],
                cwd=self.home,
                env={"HOME": str(self.home)},
                check=True,
                capture_output=True,
            )
            self.assertEqual(self.tree()[2].exists(), bool(args))

    def test_preview_changes_nothing(self):
        code, out, err = self.run_init("--init")
        self.assertEqual((code, err), (0, ""))
        for line in (
            "would create .config as a 0700 directory",
            "would create .config/qwen-handoff as a 0700 directory",
            "would create .config/qwen-handoff/projects as a 0700 directory",
            'would create .config/qwen-handoff/user.json as a 0600 file containing {"version": 1}',
        ):
            self.assertIn(line, out)
        for path in (*self.tree()[:2], self.home / ".config"):
            self.assertFalse(path.exists())

    def test_apply_creates_private_tree(self):
        code, out, err = self.run_init("--init", "--apply")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("created", out)
        config, projects, user = self.tree()
        for path in (self.home / ".config", config, projects):
            self.assertTrue(path.is_dir())
            self.assertEqual(stat.S_IMODE(os.lstat(path).st_mode), 0o700)
        self.assertEqual(json.loads(user.read_text(encoding="utf-8")), {"version": 1})
        self.assertEqual(stat.S_IMODE(os.lstat(user).st_mode), 0o600)

    def test_idempotent_and_preserves_user_bytes(self):
        self.run_init("--init", "--apply")
        user = self.tree()[2]
        payload = b'{"version": 1, "model": "shared-model"}\n'
        user.write_bytes(payload)
        for _ in range(2):
            code, out, _ = self.run_init("--init", "--apply")
            self.assertEqual(code, 0)
            self.assertEqual(out.strip(), "config tree is present and valid; nothing to do")
        self.assertEqual(user.read_bytes(), payload)

    def test_partial_tree_creates_only_missing_parts(self):
        self.run_init("--init", "--apply")
        shutil.rmtree(self.tree()[1])
        code, out, _ = self.run_init("--init", "--apply")
        self.assertEqual(code, 0)
        self.assertIn("created .config/qwen-handoff/projects as a 0700 directory", out)
        self.assertNotIn("user.json", out)
        self.assertTrue(self.tree()[1].is_dir())

    def test_invalid_user_settings_refused(self):
        self.run_init("--init", "--apply")
        user = self.tree()[2]
        user.write_text(json.dumps({"version": 2}), encoding="utf-8")
        code, out, err = self.run_init("--init", "--apply")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("version", err)
        self.assertEqual(json.loads(user.read_text(encoding="utf-8")), {"version": 2})

    def test_symlinked_user_settings_refused(self):
        self.run_init("--init", "--apply")
        user = self.tree()[2]
        real = self.home / "real.json"
        real.write_text('{"version": 1}', encoding="utf-8")
        real.chmod(0o600)
        user.unlink()
        os.symlink(real, user)
        code, _, err = self.run_init("--init", "--apply")
        self.assertEqual(code, 1)
        self.assertIn("symlink", err)
        self.assertTrue(real.exists())

    def test_public_directory_refused(self):
        self.run_init("--init", "--apply")
        self.tree()[0].chmod(0o755)
        code, out, err = self.run_init("--init", "--apply")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("group or other", err)

    def test_apply_without_init_rejected(self):
        code, out, err = self.run_init("--apply")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("--init is required", err)

    def test_no_flags_rejected(self):
        code, out, err = self.run_init()
        self.assertEqual((code, out), (2, ""))
        self.assertIn("usage:", err)

    def test_only_init_and_apply_flags_exist(self):
        for flags in (
            ["--init", "--profile", "demo"],
            ["--init", "--root", str(self.home)],
            ["--init", "--config", str(self.home)],
        ):
            with self.subTest(flags=flags):
                code, _, err = self.run_init(*flags)
                self.assertEqual(code, 2)
                self.assertIn("unrecognized arguments", err)


if __name__ == "__main__":
    unittest.main()
