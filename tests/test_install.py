"""Offline coverage for the root installer: preview, refusals, tamper
detection, upgrade with failure injection and interrupted rollback. Every
case runs against a synthetic checkout in a disposable directory; the real
source tree is never written to."""

import importlib.util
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

REPO = Path(__file__).resolve().parent.parent
INSTALL_PY = REPO / "install.py"
EXPECTED_VERSION = "0.1.2"
BACKUP = ".qwen-handoff.backup"
STAGING = ".qwen-handoff.staging"
MANIFEST = ".qwen-handoff.json"
REAL_SOURCE_FILES = {
    "LICENSE",
    "SKILL.md",
    "VERSION",
    "agents/openai.yaml",
    "references/codex-waiting.md",
    "scripts/accounting.py",
    "scripts/native.py",
    "scripts/updates.py",
    "scripts/assess.py",
    "scripts/budget.py",
    "scripts/checkout.py",
    "scripts/config.py",
    "scripts/doctor.py",
    "scripts/run.py",
    "scripts/runtime.py",
    "scripts/validation.py",
    "scripts/workspace.py",
}


def load_install():
    spec = importlib.util.spec_from_file_location("install_mod", INSTALL_PY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeSource:
    """A synthetic source tree that mirrors the installer's expectations."""

    def __init__(self, root, version="0.2.0-dev"):
        self.root = root
        for name in sorted(REAL_SOURCE_FILES):
            if name == "LICENSE":
                shutil.copyfile(REPO / name, self.root.parent / name)
                continue
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if name == "VERSION":
                path.write_text(version + "\n")
            else:
                path.write_text(f"content of {name} {version}\n")
        os.chmod(self.root, 0o700)

    def edit(self, name="scripts/run.py", text="changed\n"):
        (self.root / name).write_text(text)


class InstallTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        # Resolve so no symlinked path component can appear in synthetic
        # destinations; install.py refuses those by design.
        self.base = Path(tmp.name).resolve()
        self.install = load_install()
        self.home = self.base / "home"
        self.home.mkdir(mode=0o700)
        self.source = FakeSource(self.home / "source")
        self.install.SOURCE = self.source.root
        self.dest = self.home / "qwen-handoff"
        self.backup = self.home / BACKUP
        self.stage = self.home / STAGING

    def tearDown(self):
        os.chmod(self.home, 0o700)
        for path in (self.dest, self.backup, self.stage):
            if path.is_symlink():
                path.unlink()
            elif path.exists():
                shutil.rmtree(path)

    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = self.install.main(argv)
            except SystemExit as exit_:
                code = exit_.code
        return code, out.getvalue(), err.getvalue()

    def apply_install(self):
        return self.run_cli(["install", "--dest", str(self.dest), "--apply"])

    def manifest(self, root=None):
        return json.loads((root or self.dest).joinpath(MANIFEST).read_text())

    def snapshot(self):
        return {p: (p.stat().st_mode, p.read_bytes() if p.is_file() else None) for p in self.home.rglob("*")}

    def test_missing_process_control_refuses_before_mutation(self):
        before = self.snapshot()
        for command in ("install", "upgrade"):
            for key in ("waitid", "WNOWAIT", "CLD_EXITED", "CLD_DUMPED", "CLD_KILLED", "killpg"):
                with (
                    self.subTest(command=command, key=key),
                    patch.object(self.install, "os", spec=[name for name in dir(os) if name != key]),
                ):
                    code, _, err = self.run_cli([command, "--dest", str(self.dest), "--apply"])
                    self.assertNotEqual(code, 0)
                    self.assertIn(f"os.{key}", err)
                    self.assertEqual(self.snapshot(), before)

    def test_duplicate_manifest_fields_refused_before_cleanup(self):
        self.assertEqual(self.apply_install()[0], 0)
        args = ["--dest", str(self.dest)]
        self.assertEqual(self.run_cli(["upgrade", *args, "--apply"])[0], 0)
        shutil.copytree(self.dest, self.stage)
        for root in (self.dest, self.stage, self.backup):
            path = root / MANIFEST
            original = path.read_bytes()
            data = json.loads(original)
            raw = json.dumps(data)
            for key, value, bad in (
                ("version", data["version"], False),
                ("product", data["product"], "other"),
                ("scripts/run.py", data["files"]["scripts/run.py"], "0" * 64),
                ("skill_version", data["skill_version"], data["skill_version"]),
            ):
                good_field = json.dumps({key: value})[1:-1]
                other = json.dumps({key: bad})[1:-1]
                self.assertEqual(raw.count(good_field), 1)
                for pair in ((good_field, other), (other, good_field)):
                    with self.subTest(root=root, key=key, first=pair[0]):
                        path.write_text(raw.replace(good_field, ",".join(pair)))
                        before = self.snapshot()
                        for flags in ([], ["--apply"]):
                            self.assertNotEqual(self.run_cli(["rollback", *args, *flags])[0], 0)
                            self.assertEqual(self.snapshot(), before)
                        if root == self.dest:
                            self.assertEqual(self.run_cli(["status", *args])[0], 1)
                            self.assertNotEqual(self.run_cli(["uninstall", *args, "--apply"])[0], 0)
                            self.assertEqual(self.snapshot(), before)
            path.write_bytes(original)
        self.assertEqual(self.run_cli(["rollback", *args, "--apply"])[0], 0)

    def test_removal_preflight_preserves_install_backup_and_staging(self):
        self.assertEqual(self.apply_install()[0], 0)
        args = ["--dest", str(self.dest)]
        self.assertEqual(self.run_cli(["upgrade", *args, "--apply"])[0], 0)
        shutil.copytree(self.dest, self.stage)
        access = os.access
        for action, directory in (
            ("uninstall", self.home),
            ("uninstall", self.dest / "scripts"),
            ("rollback", self.dest / "scripts"),
            ("rollback", self.stage / "scripts"),
            ("rollback", self.backup),
        ):
            with self.subTest(action=action, directory=directory):
                self.assertEqual(self.run_cli([action, *args])[0], 0)
                directory.chmod(0o500)
                try:
                    # Privileged containers may bypass mode bits. Inject the same denial there.
                    privileged = access(directory, os.W_OK)

                    def permitted(path, mode, denied=directory, simulate=privileged):
                        if simulate and path == denied and mode & os.W_OK:
                            return False
                        return access(path, mode)

                    before = self.snapshot()
                    with patch.object(os, "access", permitted):
                        for flags in ([], ["--apply"]):
                            self.assertNotEqual(self.run_cli([action, *args, *flags])[0], 0)
                            self.assertEqual(self.snapshot(), before)
                finally:
                    directory.chmod(0o700)

        (self.dest / "scripts/run.py").chmod(0o400)
        self.assertEqual(self.run_cli(["uninstall", *args, "--apply"])[0], 0)
        self.assertFalse(self.dest.exists())
        self.assertTrue(self.backup.is_dir())

    def test_preview_checks_and_describes_staging_and_recovery(self):
        for action in ("install", "upgrade", "rollback"):
            argv = [action, "--dest", str(self.dest)]
            self.stage.mkdir()
            (self.stage / "foreign").touch()
            self.assertNotEqual(self.run_cli(argv)[0], 0)
            self.assertTrue((self.stage / "foreign").exists())
            shutil.rmtree(self.stage)
            if not self.dest.exists():
                self.apply_install()
                os.rename(self.dest, self.stage)
            else:
                shutil.copytree(self.dest, self.stage)
            code, out, _ = self.run_cli(argv)
            self.assertEqual(code, 0)
            self.assertIn("would remove verified leftover", out)
            self.assertTrue((self.stage / MANIFEST).exists())
            self.assertEqual(self.run_cli([*argv, "--apply"])[0], 0)
            self.assertFalse(self.stage.exists())
            if action == "upgrade":
                self.assertIn("present, unverified", self.run_cli(["status", "--dest", str(self.dest)])[1])

    def test_traversal_error_preserves_every_file(self):
        self.apply_install()
        scan = os.scandir
        for action in ("status", "upgrade", "uninstall", "rollback"):
            if action == "rollback":
                self.assertEqual(self.run_cli(["upgrade", "--dest", str(self.dest), "--apply"])[0], 0)
            target = self.backup if action == "rollback" else self.dest

            def incomplete(path, target=target):
                if path == target / "scripts" or path == str(target / "scripts"):
                    raise OSError("injected incomplete traversal")
                return scan(path)

            before = self.snapshot()
            with patch.object(os, "scandir", incomplete):
                args = [] if action == "status" else ["--apply"]
                self.assertNotEqual(self.run_cli([action, "--dest", str(self.dest), *args])[0], 0)
            self.assertEqual(self.snapshot(), before)

    def test_version_flag_prints_skill_version(self):
        code, out, err = self.run_cli(["--version"])
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out.strip(), "0.2.0-dev")

    def test_version_file_matches_manifest_payload(self):
        self.assertEqual((REPO / "skill" / "VERSION").read_text().strip(), EXPECTED_VERSION)

    def test_install_requires_apply(self):
        code, out, err = self.run_cli(["install", "--dest", str(self.dest)])
        self.assertEqual((code, err), (0, ""))
        self.assertIn("would install", out)
        self.assertFalse(self.dest.exists())

    def test_partial_apply_flag_refused(self):
        code, _, _ = self.run_cli(["install", "--dest", str(self.dest), "--ap"])
        self.assertNotEqual(code, 0)
        self.assertFalse(self.dest.exists())

    def test_creation_race_leaves_foreign_staging_untouched(self):
        original = Path.mkdir

        def create(path, *args, **kwargs):
            if path == self.stage:
                original(path)
                (path / "SKILL.md").write_text("foreign")
            return original(path, *args, **kwargs)

        with patch.object(Path, "mkdir", create):
            self.assertEqual(self.apply_install()[0], 1)
        self.assertEqual((self.stage / "SKILL.md").read_text(), "foreign")

    def test_install_rejects_missing_dest(self):
        code, _, err = self.run_cli(["install"])
        self.assertEqual(code, 2)
        self.assertIn("--dest is required", err)

    def test_install_rejects_relative_dest(self):
        code, _, err = self.run_cli(["install", "--dest", "qwen-handoff"])
        self.assertEqual(code, 1)
        self.assertIn("absolute", err)

    def test_install_rejects_hidden_basename(self):
        code, _, err = self.run_cli(["install", "--dest", str(self.home / ".hidden"), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("basename", err)

    def test_install_rejects_arbitrary_basename(self):
        other = self.home / "other-name"
        code, _, err = self.run_cli(["install", "--dest", str(other), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("basename", err)
        self.assertFalse(other.exists())

    def test_install_rejects_traversal_before_normalization(self):
        # normpath would collapse the ".." and turn this into a valid
        # install path; the raw argument must be refused instead.
        sneaky = self.home / "nope" / ".." / "qwen-handoff"
        code, _, err = self.run_cli(["install", "--dest", str(sneaky), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("traversal", err)
        self.assertFalse(self.dest.exists())

    def test_install_rejects_symlink_component(self):
        real = self.home / "real"
        real.mkdir(mode=0o700)
        link = self.home / "link"
        link.symlink_to(real)
        code, _, err = self.run_cli(["install", "--dest", str(link / "qwen-handoff"), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("symlink component", err)
        self.assertFalse((real / "qwen-handoff").exists())

    def test_install_rejects_public_parent(self):
        os.chmod(self.home, 0o755)  # noqa: S103 - synthetic regression fixture
        code, _, err = self.run_cli(["install", "--dest", str(self.dest), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("private", err)
        self.assertFalse(self.dest.exists())

    def test_install_rejects_missing_parent(self):
        missing = self.home / "nope"
        code, _, err = self.run_cli(["install", "--dest", str(missing / "qwen-handoff"), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("parent directory missing", err)

    def test_install_rejects_overlap_with_source(self):
        code, _, err = self.run_cli(["install", "--dest", str(self.source.root / "qwen-handoff"), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("overlaps", err)

    def test_source_alias_in_either_direction(self):
        source = self.source.root
        nested = source / "nested"
        nested.mkdir(mode=0o700)
        for alias in (Path("/" + str(source)), source.with_name("SOURCE")):
            if not alias.exists() or not alias.samefile(source):
                continue
            for parent in (alias, alias / nested.name):
                code, _, err = self.run_cli(["install", "--dest", str(parent / self.dest.name)])
                self.assertEqual(code, 1)
                self.assertIn("overlaps", err)
        self.assertEqual(self.apply_install()[0], 0)
        self.install.SOURCE = self.dest / "scripts"
        code, _, err = self.run_cli(["uninstall", "--dest", "/" + str(self.dest)])
        self.assertEqual(code, 1)
        self.assertIn("overlaps", err)

    def test_install_rejects_source_inside_dest(self):
        inner = self.home / "qwen-handoff"
        inner.mkdir(mode=0o700)
        self.install.SOURCE = inner / "source"
        code, _, err = self.run_cli(["install", "--dest", str(inner), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("overlaps", err)

    def test_install_refuses_existing_destination(self):
        other = self.home / "other"
        other.mkdir(mode=0o700)
        taken = other / "qwen-handoff"
        taken.mkdir(mode=0o700)
        (taken / "keep.txt").write_text("keep\n")
        code, _, err = self.run_cli(["install", "--dest", str(taken), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("already exists", err)
        self.assertTrue((taken / "keep.txt").exists())

    def test_install_refuses_missing_source_file(self):
        (self.source.root / "scripts" / "run.py").unlink()
        code, _, err = self.run_cli(["install", "--dest", str(self.dest), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("missing source file", err)
        self.assertFalse(self.dest.exists())

    def test_install_refuses_symlink_source_file(self):
        outside = self.base / "outside.py"
        outside.write_text("evil\n")
        target = self.source.root / "scripts" / "run.py"
        target.unlink()
        target.symlink_to(outside)
        code, _, err = self.run_cli(["install", "--dest", str(self.dest), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("unsafe source file", err)
        self.assertFalse(self.dest.exists())

    def test_install_refuses_symlink_source_directory(self):
        outside = self.base / "outside-scripts"
        outside.mkdir(mode=0o700)
        (outside / "run.py").write_text("evil\n")
        scripts = self.source.root / "scripts"
        shutil.rmtree(scripts)
        scripts.symlink_to(outside)
        code, _, err = self.run_cli(["install", "--dest", str(self.dest), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("symlinked source directory", err)
        self.assertFalse(self.dest.exists())

    def test_install_refuses_fifo_source_file(self):
        target = self.source.root / "scripts" / "run.py"
        target.unlink()
        os.mkfifo(target)
        code, _, err = self.run_cli(["install", "--dest", str(self.dest), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("not regular", err)
        self.assertFalse(self.dest.exists())

    def test_install_refuses_foreign_source_owner(self):
        with (
            patch.object(self.install.os, "geteuid", return_value=os.geteuid() + 1),
            redirect_stderr(io.StringIO()) as err,
            self.assertRaises(SystemExit),
        ):
            self.install.check_source()
        self.assertIn("source file must be owned", err.getvalue())

    def test_install_refuses_multi_linked_source_file(self):
        os.link(self.source.root / "scripts" / "run.py", self.source.root / "scripts" / "run.py.dup")
        code, _, err = self.run_cli(["install", "--dest", str(self.dest), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("single-link", err)
        self.assertFalse(self.dest.exists())

    def test_install_applies_manifest_and_permissions(self):
        code, out, err = self.apply_install()
        self.assertEqual((code, err), (0, ""))
        self.assertIn("installed", out)
        manifest = self.manifest()
        self.assertEqual(manifest["version"], 11)
        self.assertEqual(manifest["product"], "qwen-handoff")
        self.assertEqual(manifest["skill_version"], "0.2.0-dev")
        self.assertEqual(set(manifest["files"]), REAL_SOURCE_FILES)
        self.assertEqual(stat.S_IMODE(self.dest.stat().st_mode), 0o700)
        for name in REAL_SOURCE_FILES:
            path = self.dest / name
            self.assertTrue(path.is_file())
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE((self.dest / MANIFEST).stat().st_mode), 0o600)
        self.assertEqual(
            (self.dest / "scripts" / "run.py").read_text(), "content of scripts/run.py 0.2.0-dev\n"
        )

    def test_install_never_departs_from_explicit_list(self):
        (self.source.root / "scripts" / "__pycache__").mkdir()
        (self.source.root / "scripts" / "__pycache__" / "run.pyc").write_bytes(b"\x00")
        (self.source.root / "tests").mkdir()
        (self.source.root / "tests" / "test_secret.py").write_text("secret\n")
        self.apply_install()
        self.assertFalse((self.dest / "scripts" / "__pycache__").exists())
        self.assertFalse((self.dest / "tests").exists())
        self.assertEqual(set(self.manifest()["files"]), REAL_SOURCE_FILES)

    def test_status_reports_not_installed(self):
        code, out, err = self.run_cli(["status", "--dest", str(self.dest)])
        self.assertEqual((code, err), (0, ""))
        self.assertIn("not installed", out)
        self.assertIn("backup: none", out)

    def test_status_reports_verified_install(self):
        self.apply_install()
        code, out, err = self.run_cli(["status", "--dest", str(self.dest)])
        self.assertEqual((code, err), (0, ""))
        self.assertIn("installed 0.2.0-dev verified", out)
        self.assertIn(f"{len(REAL_SOURCE_FILES)} files", out)

    def test_status_flags_tampered_tree(self):
        self.apply_install()
        (self.dest / "scripts" / "run.py").write_text("tampered\n")
        code, out, _ = self.run_cli(["status", "--dest", str(self.dest)])
        self.assertEqual(code, 1)
        self.assertIn("unrecognized or tampered", out)

    def test_status_flags_missing_file(self):
        self.apply_install()
        (self.dest / "VERSION").unlink()
        code, out, _ = self.run_cli(["status", "--dest", str(self.dest)])
        self.assertEqual(code, 1)
        self.assertIn("unrecognized or tampered", out)

    def test_status_flags_corrupt_manifest(self):
        self.apply_install()
        (self.dest / MANIFEST).write_text("{not json\n")
        code, out, _ = self.run_cli(["status", "--dest", str(self.dest)])
        self.assertEqual(code, 1)
        self.assertIn("unrecognized or tampered", out)

    def test_status_flags_bool_manifest_version(self):
        self.apply_install()
        path = self.dest / MANIFEST
        data = json.loads(path.read_text())
        data["version"] = True
        path.write_text(json.dumps(data))
        code, out, _ = self.run_cli(["status", "--dest", str(self.dest)])
        self.assertEqual(code, 1)
        self.assertIn("unrecognized or tampered", out)

    def test_status_flags_public_manifest(self):
        self.apply_install()
        os.chmod(self.dest / MANIFEST, 0o644)
        code, out, _ = self.run_cli(["status", "--dest", str(self.dest)])
        self.assertEqual(code, 1)
        self.assertIn("unrecognized or tampered", out)

    def test_uninstall_rejects_manifest_with_foreign_file_list(self):
        self.apply_install()
        path = self.dest / MANIFEST
        data = json.loads(path.read_text())
        data["files"]["scripts/extra.py"] = "0" * 64
        path.write_text(json.dumps(data))
        code, _, err = self.run_cli(["uninstall", "--dest", str(self.dest), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("does not match the known tree", err)
        self.assertTrue(self.dest.exists())

    def test_previous_layout_upgrade_and_rollback(self):
        self.previous_layout(1, ["references/go.md"])

    def test_second_layout_upgrade_and_rollback(self):
        self.previous_layout(2, ["references/go.md", "scripts/go_compat.py"])

    def test_third_layout_upgrade_and_rollback(self):
        self.previous_layout(3, [])

    def test_rc2_layout_upgrade_and_rollback(self):
        self.previous_layout(4, [])

    def test_rc3_upgrade_preserves_recovery(self):
        evidence = self.home / "recovery" / "prior"
        evidence.parent.mkdir()
        evidence.write_bytes(b"private bytes")
        self.previous_layout(5, ["scripts/edits.py"])
        self.assertEqual(evidence.read_bytes(), b"private bytes")

    def test_rc4_upgrade_and_rollback(self):
        self.previous_layout(6, [])

    def test_rc5_upgrade_and_rollback(self):
        self.previous_layout(7, [])

    def test_version_eight_upgrade_and_rollback(self):
        self.source.edit("VERSION", "0.1.0\n")
        self.previous_layout(8, [])
        self.assertEqual(self.manifest()["skill_version"], "0.1.0")

    def test_version_nine_upgrade_and_rollback(self):
        self.previous_layout(9, [])

    def test_version_ten_upgrade_and_rollback(self):
        self.previous_layout(10, [])

    def previous_layout(self, version, retired):
        self.assertEqual(self.apply_install()[0], 0)
        data = self.manifest()
        path = self.dest / MANIFEST
        data["version"] = version
        path.write_text(json.dumps(data))
        self.assertEqual(self.run_cli(["status", "--dest", str(self.dest)])[0], 1)
        del data["files"]["scripts/updates.py"]
        (self.dest / "scripts/updates.py").unlink()
        if version < 10:
            del data["files"]["scripts/native.py"]
            (self.dest / "scripts/native.py").unlink()
        if version < 9:
            del data["files"]["scripts/accounting.py"]
            (self.dest / "scripts/accounting.py").unlink()
        if version < 8:
            retired = [*retired, "scripts/retry_guard.py"]
        if version < 7:
            retired.extend(
                ["scripts/receipts.py", "scripts/qa.py" if version == 6 else "scripts/scoped_search.py"]
            )
        if version < 4:
            del data["files"]["LICENSE"]
            (self.dest / "LICENSE").unlink()
        for name in retired:
            file = self.dest / name
            file.write_text("historical content")
            file.chmod(0o600)
            data["files"][name] = self.install.digest(file)
        for bad in (True, 1.0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11):
            if type(bad) is int and bad == version:
                continue
            path.write_text(json.dumps(dict(data, version=bad)))
            self.assertEqual(self.run_cli(["upgrade", "--dest", str(self.dest), "--apply"])[0], 1)
            self.assertFalse(self.backup.exists())
        path.write_text(json.dumps(data))
        self.source.edit("VERSION", EXPECTED_VERSION + "\n")
        self.assertEqual(self.run_cli(["upgrade", "--dest", str(self.dest), "--apply"])[0], 0)
        self.assertEqual(self.manifest(self.backup), data)
        self.assertEqual(self.manifest()["version"], 11)
        self.assertEqual(self.manifest()["skill_version"], EXPECTED_VERSION)
        self.assertEqual((self.dest / "LICENSE").read_bytes(), (REPO / "LICENSE").read_bytes())
        for name in retired:
            self.assertFalse((self.dest / name).exists())
        self.assertEqual(self.run_cli(["rollback", "--dest", str(self.dest), "--apply"])[0], 0)
        self.assertEqual(self.manifest(), data)
        self.assertEqual((self.dest / "LICENSE").exists(), version >= 4)
        self.assertEqual((self.dest / "scripts/edits.py").exists(), version == 5)
        for name in retired:
            self.assertEqual((self.dest / name).read_text(), "historical content")
        self.assertEqual(self.run_cli(["status", "--dest", str(self.dest)])[0], 0)

    def test_unpublished_version_correction_and_rollback(self):
        profile = self.home / ".config/qwen-handoff/projects/demo.json"
        profile.parent.mkdir(parents=True, mode=0o700)
        profile.write_bytes(b'{"version":1,"guidance":"keep private"}\n')
        profile.chmod(0o600)
        saved = profile.read_bytes()
        self.assertEqual(self.apply_install()[0], 0)
        original = self.manifest()
        self.assertEqual(original["skill_version"], "0.2.0-dev")
        self.source.edit("VERSION", "0.1.0-dev\n")
        self.assertEqual(self.run_cli(["upgrade", "--dest", str(self.dest), "--apply"])[0], 0)
        self.assertEqual(self.manifest()["skill_version"], "0.1.0-dev")
        self.assertEqual(self.manifest(self.backup), original)
        self.assertIn("installed 0.1.0-dev verified", self.run_cli(["status", "--dest", str(self.dest)])[1])
        self.assertEqual(profile.read_bytes(), saved)
        self.assertEqual(self.run_cli(["rollback", "--dest", str(self.dest), "--apply"])[0], 0)
        self.assertEqual(self.manifest(), original)
        self.assertIn("installed 0.2.0-dev verified", self.run_cli(["status", "--dest", str(self.dest)])[1])
        self.assertEqual(profile.read_bytes(), saved)
        self.assertEqual(stat.S_IMODE(profile.stat().st_mode), 0o600)

    def test_license_missing_or_modified_refuses_installation(self):
        license_file = self.source.root.parent / "LICENSE"
        license_file.unlink()
        self.assertEqual(self.apply_install()[0], 1)
        license_file.write_bytes(b"partial license")
        self.assertEqual(self.apply_install()[0], 1)
        self.assertFalse(self.dest.exists())

    def test_license_tampering_blocks_removal_even_with_updated_hash(self):
        self.assertEqual(self.apply_install()[0], 0)
        license_file = self.dest / "LICENSE"
        license_file.write_text("replacement")
        self.assertEqual(self.run_cli(["status", "--dest", str(self.dest)])[0], 1)
        manifest = self.manifest()
        manifest["files"]["LICENSE"] = self.install.digest(license_file)
        (self.dest / MANIFEST).write_text(json.dumps(manifest))
        self.assertEqual(self.run_cli(["uninstall", "--dest", str(self.dest), "--apply"])[0], 1)
        self.assertTrue(self.dest.exists())

    def test_upgrade_refuses_unrecognized_tree(self):
        self.dest.mkdir(mode=0o700)
        (self.dest / "junk.txt").write_text("not ours\n")
        code, _, err = self.run_cli(["upgrade", "--dest", str(self.dest), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("not a recognized", err)
        self.assertTrue((self.dest / "junk.txt").exists())

    def test_upgrade_preview_leaves_state_untouched(self):
        self.apply_install()
        before = sorted(str(p.relative_to(self.dest)) for p in self.dest.rglob("*"))
        self.source.edit(text="upgraded\n")
        code, out, err = self.run_cli(["upgrade", "--dest", str(self.dest)])
        self.assertEqual((code, err), (0, ""))
        self.assertIn("would stage", out)
        after = sorted(str(p.relative_to(self.dest)) for p in self.dest.rglob("*"))
        self.assertEqual(before, after)
        self.assertIn("0.2.0-dev", (self.dest / "VERSION").read_text())
        self.assertFalse(self.backup.exists())
        self.assertFalse(self.stage.exists())

    def test_upgrade_replaces_tree_and_keeps_backup(self):
        self.apply_install()
        self.source.edit(text="upgraded\n")
        code, out, err = self.run_cli(["upgrade", "--dest", str(self.dest), "--apply"])
        self.assertEqual((code, err), (0, ""))
        self.assertIn("upgraded", out)
        self.assertIn("previous version kept", out)
        self.assertTrue(self.backup.is_dir())
        self.assertEqual(stat.S_IMODE(self.backup.stat().st_mode), 0o700)
        self.assertFalse((self.backup / "SKILL.md").exists())
        self.assertTrue((self.backup / "SKILL.saved").is_file())
        self.assertEqual((self.dest / "scripts" / "run.py").read_text(), "upgraded\n")
        self.assertEqual(set(self.manifest()["files"]), REAL_SOURCE_FILES)
        self.assertFalse(self.stage.exists())

    def test_upgrade_refuses_existing_backup(self):
        self.apply_install()
        self.backup.mkdir(mode=0o700)
        (self.backup / "keep.txt").write_text("keep\n")
        code, _, err = self.run_cli(["upgrade", "--dest", str(self.dest), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("clobber", err)
        self.assertTrue((self.backup / "keep.txt").exists())
        self.assertIn("0.2.0-dev", (self.dest / "VERSION").read_text())

    def test_upgrade_refuses_unmanaged_staging_content(self):
        self.apply_install()
        self.stage.mkdir(mode=0o700)
        (self.stage / "junk.txt").write_text("junk\n")
        code, _, err = self.run_cli(["upgrade", "--dest", str(self.dest), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("not a recognized", err)
        self.assertTrue((self.stage / "junk.txt").exists())
        self.assertIn("0.2.0-dev", (self.dest / "VERSION").read_text())

    def test_upgrade_recovers_when_final_rename_fails(self):
        self.apply_install()
        self.source.edit(text="upgraded\n")
        original = os.rename

        def failing_rename(src, dst):
            if Path(src) == self.stage and Path(dst) == self.dest:
                raise OSError(18, "Invalid cross-device link")
            return original(src, dst)

        with patch.object(self.install.os, "rename", side_effect=failing_rename):
            code, _, err = self.run_cli(["upgrade", "--dest", str(self.dest), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("previous state restored", err)
        self.assertFalse(self.backup.exists())
        self.assertFalse(self.stage.exists())
        self.assertIn("0.2.0-dev", (self.dest / "VERSION").read_text())
        self.assertTrue((self.dest / "SKILL.md").exists())
        self.assertFalse((self.dest / "SKILL.saved").exists())

    def test_failed_install_reports_leftover_stage(self):
        with (
            patch.object(os, "rename", side_effect=OSError("promotion failed")),
            patch.object(Path, "unlink", side_effect=OSError("cleanup failed")),
        ):
            code, _, err = self.apply_install()
        self.assertEqual(code, 1)
        self.assertTrue(self.stage.is_dir())
        self.assertIn(str(self.stage), err)
        self.assertNotIn("staged tree removed", err)
        self.assertEqual(self.apply_install()[0], 0)
        self.assertFalse(self.stage.exists())

    def test_failed_upgrade_recovery_keeps_rollback_possible(self):
        original = os.rename
        for failure in ("SKILL.saved", BACKUP):
            with self.subTest(failure=failure):
                self.assertEqual(self.apply_install()[0], 0)
                old = self.manifest()
                self.source.edit(text=failure)

                def rename(src, dst, second=failure):
                    if src.name in (STAGING, second):
                        raise OSError("simulated failure")
                    original(src, dst)

                with patch.object(self.install.os, "rename", rename):
                    code, _, err = self.run_cli(["upgrade", "--dest", str(self.dest), "--apply"])
                self.assertEqual(code, 1)
                self.assertIn("rollback", err)
                self.assertFalse(self.dest.exists())
                self.assertEqual(self.manifest(self.backup), old)
                self.assertTrue((self.backup / "SKILL.saved").is_file())
                for flags in ([], ["--apply"]):
                    code, _, err = self.run_cli(["rollback", "--dest", str(self.dest), *flags])
                    self.assertEqual(code, 0, err)
                self.assertEqual(self.install.verify_tree(self.dest), old)
                self.assertEqual(self.run_cli(["uninstall", "--dest", str(self.dest), "--apply"])[0], 0)

    def test_rollback_restores_backup_and_hides_saved(self):
        self.apply_install()
        self.source.edit(text="upgraded\n")
        self.run_cli(["upgrade", "--dest", str(self.dest), "--apply"])
        code, out, err = self.run_cli(["rollback", "--dest", str(self.dest)])
        self.assertEqual((code, err), (0, ""))
        self.assertIn("would restore", out)
        self.assertIn("0.2.0-dev", (self.dest / "VERSION").read_text())
        code, out, err = self.run_cli(["rollback", "--dest", str(self.dest), "--apply"])
        self.assertEqual((code, err), (0, ""))
        self.assertIn("rolled back", out)
        self.assertIn("0.2.0-dev", (self.dest / "VERSION").read_text())
        self.assertTrue((self.dest / "SKILL.md").exists())
        self.assertFalse((self.dest / "SKILL.saved").exists())
        self.assertFalse(self.backup.exists())
        self.assertFalse(self.stage.exists())

    def test_rollback_restores_when_interrupted_with_dest_missing(self):
        self.apply_install()
        self.source.edit(text="upgraded\n")
        self.run_cli(["upgrade", "--dest", str(self.dest), "--apply"])
        # Simulate an interrupted rollback: the live tree was already set
        # aside as staging and the backup was never moved into place.
        os.rename(self.dest, self.stage)
        code, out, err = self.run_cli(["rollback", "--dest", str(self.dest), "--apply"])
        self.assertEqual((code, err), (0, ""))
        self.assertIn("rolled back", out)
        self.assertTrue((self.dest / "SKILL.md").exists())
        self.assertFalse((self.dest / "SKILL.saved").exists())
        self.assertFalse(self.backup.exists())
        self.assertFalse(self.stage.exists())
        self.assertIn("0.2.0-dev", (self.dest / "VERSION").read_text())
        self.assertEqual(set(self.manifest()["files"]), REAL_SOURCE_FILES)

    def test_rollback_refuses_without_backup(self):
        self.apply_install()
        code, _, err = self.run_cli(["rollback", "--dest", str(self.dest), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("no backup", err)

    def test_rollback_refuses_tampered_backup(self):
        self.apply_install()
        self.source.edit(text="upgraded\n")
        self.run_cli(["upgrade", "--dest", str(self.dest), "--apply"])
        (self.backup / "VERSION").write_text("tampered\n")
        code, _, err = self.run_cli(["rollback", "--dest", str(self.dest), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("tampered", err)
        self.assertIn("0.2.0-dev", (self.dest / "VERSION").read_text())
        self.assertTrue((self.backup / "VERSION").exists())

    def test_rollback_refuses_corrupt_backup_untouched(self):
        self.apply_install()
        self.source.edit(text="upgraded\n")
        self.run_cli(["upgrade", "--dest", str(self.dest), "--apply"])
        (self.backup / MANIFEST).write_text("{corrupt\n")
        with patch.object(self.install.os, "rename") as rename:
            for flags in ([], ["--apply"]):
                code, _, _ = self.run_cli(["rollback", "--dest", str(self.dest), *flags])
                self.assertEqual(code, 1)
            rename.assert_not_called()
        code, _, err = self.run_cli(["rollback", "--dest", str(self.dest), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("backup failed verification", err)
        self.assertIn("0.2.0-dev", (self.dest / "VERSION").read_text())
        self.assertEqual((self.backup / MANIFEST).read_text(), "{corrupt\n")
        self.assertTrue((self.backup / "SKILL.saved").is_file())
        self.assertFalse((self.backup / "SKILL.md").exists())
        self.assertFalse(self.stage.exists())

    def test_rollback_restores_saved_marker_when_final_rename_fails(self):
        self.apply_install()
        self.source.edit(text="upgraded\n")
        self.run_cli(["upgrade", "--dest", str(self.dest), "--apply"])
        original = os.rename

        def failing_rename(src, dst):
            if Path(src) == self.backup and Path(dst) == self.dest:
                raise OSError(18, "Invalid cross-device link")
            return original(src, dst)

        with patch.object(self.install.os, "rename", side_effect=failing_rename):
            code, _, err = self.run_cli(["rollback", "--dest", str(self.dest), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("previous state kept", err)
        # The backup keeps its pre-rollback shape: saved marker back.
        self.assertTrue((self.backup / "SKILL.saved").is_file())
        self.assertFalse((self.backup / "SKILL.md").exists())
        # The previous live tree was restored from staging, not the backup.
        self.assertTrue(self.dest.is_dir())
        self.assertEqual((self.dest / "scripts" / "run.py").read_text(), "upgraded\n")
        self.assertFalse(self.stage.exists())

    def test_uninstall_removes_only_verified_install(self):
        self.apply_install()
        self.source.edit(text="upgraded\n")
        self.run_cli(["upgrade", "--dest", str(self.dest), "--apply"])
        config = self.home / ".config" / "qwen-handoff"
        config.mkdir(parents=True, mode=0o700)
        (config / "user.json").write_text("{}\n")
        code, out, err = self.run_cli(["uninstall", "--dest", str(self.dest)])
        self.assertEqual((code, err), (0, ""))
        self.assertIn("would remove", out)
        self.assertTrue(self.dest.exists())
        code, out, err = self.run_cli(["uninstall", "--dest", str(self.dest), "--apply"])
        self.assertEqual((code, err), (0, ""))
        self.assertIn("uninstalled", out)
        self.assertFalse(self.dest.exists())
        self.assertTrue(self.backup.is_dir())
        self.assertTrue((config / "user.json").is_file())

    def test_uninstall_refuses_unmanaged_file(self):
        self.apply_install()
        stray = self.dest / "stray.txt"
        stray.write_text("not managed\n")
        code, _, err = self.run_cli(["uninstall", "--dest", str(self.dest), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("unexpected file", err)
        self.assertTrue(stray.exists())
        self.assertTrue(self.dest.exists())

    def test_uninstall_refuses_missing_destination(self):
        code, _, err = self.run_cli(["uninstall", "--dest", str(self.dest), "--apply"])
        self.assertEqual(code, 1)
        self.assertIn("nothing to uninstall", err)

    def test_installer_serializes_concurrent_operations(self):
        holder = subprocess.Popen(
            [
                sys.executable,
                "-I",
                "-B",
                "-c",
                "import fcntl, os, sys\n"
                "fd = os.open(sys.argv[1], os.O_RDONLY)\n"
                "fcntl.flock(fd, fcntl.LOCK_EX)\n"
                "print('locked', flush=True)\n"
                "sys.stdin.read()\n",
                str(self.home),
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            self.assertEqual(holder.stdout.readline().strip(), "locked")
            code, _, err = self.apply_install()
            self.assertEqual(code, 1)
            self.assertIn("busy", err)
            self.assertFalse(self.dest.exists())
        finally:
            holder.communicate(timeout=30)

    def test_cli_subprocess_end_to_end(self):
        # A container checkout can belong to a different UID. Exercise the real
        # installer from an owned temporary copy, as required for installation.
        installer = self.base / "install.py"
        shutil.copyfile(INSTALL_PY, installer)
        shutil.copyfile(REPO / "LICENSE", self.base / "LICENSE")
        shutil.copytree(
            REPO / "skill", self.base / "skill", symlinks=True, ignore=shutil.ignore_patterns("__pycache__")
        )
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(installer), "install", "--dest", str(self.dest), "--apply"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.dest / "SKILL.md").is_file())
        for name in REAL_SOURCE_FILES:
            source = REPO if name == "LICENSE" else REPO / "skill"
            self.assertEqual((self.dest / name).read_bytes(), (source / name).read_bytes())
        # Check that the installed skill links to the upgrade procedure.
        instructions = (self.dest / "SKILL.md").read_text()
        reference = "references/codex-waiting.md"
        self.assertIn(f"({reference}#manual-checks-and-upgrade-offers)", instructions)
        self.assertIn("## Manual checks and upgrade offers\n", (self.dest / reference).read_text())
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(installer), "status", "--dest", str(self.dest)],
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"installed {EXPECTED_VERSION} verified", result.stdout)
        # Exercise the installed CLI, with a proxy guard against an unintended direct request.
        user = self.home / ".config/qwen-handoff/user.json"
        user.parent.mkdir(parents=True, mode=0o700)
        user.write_text('{"version":1,"check_for_updates":false}')
        user.chmod(0o600)
        before = self.snapshot()
        for mode in ("automatic", "manual"):
            result = subprocess.run(
                [sys.executable, "-I", "-B", self.dest / "scripts/updates.py", mode],
                env={"HOME": str(self.home), "HTTPS_PROXY": "https://proxy.invalid"},
                capture_output=True,
                text=True,
                check=True,
                timeout=10,
            )
            self.assertEqual(result.stderr, "")
            if mode == "automatic":
                self.assertEqual(result.stdout, "")
            else:
                self.assertIn("Unable to determine", result.stdout)
            self.assertEqual(before, self.snapshot())


if __name__ == "__main__":
    unittest.main()
