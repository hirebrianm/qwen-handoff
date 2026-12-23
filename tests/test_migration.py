"""Migration, opt-in formatting and generic validation boundaries."""

import tempfile
import unittest
from pathlib import Path

import config
import qa
import test_repos
import validation


class MigrationTest(unittest.TestCase):
    def test_project_validators_are_language_neutral(self):
        for name in ("gofmt", "GOFMT", "custom-validator"):
            vector = [[f"/tools/{name}", "-l", "src"]]
            self.assertEqual(config._argv_list(vector, "project", "checks"), vector)

    def test_check_commands_order_and_scope(self):
        for cmds, fmt, files in [
            ([], "/bin/f", ["x"]),
            (["make qa"], None, ["x"]),
            (["make qa"], "/bin/f", []),
        ]:
            with self.assertRaisesRegex(ValueError, "assigned formatter"):
                qa.qa_plan(Path.cwd(), cmds, False, formatter=fmt, files=files)

    def test_legacy_profile_never_converts_write_commands_to_checks(self):
        for suffix in ([], ["-s"], ["-s", "-w"], ["-w", "-s", "main.go"], ["-s", "-w", "main.go"]):
            with self.assertRaisesRegex(ValueError, "version 2"):
                config._validate_project({"version": 1, "checks": [["/tools/gofmt", *suffix]]}, "legacy")

    def test_formatter_explicit_plan_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp).resolve()
            test_repos.initialize(repo)
            (repo / "Makefile").touch()
            (repo / "notes").touch()
            plan = qa.qa_plan(repo, ["make qa"], False)
            self.assertEqual(plan["files"], [])
            self.assertIsNone(plan["formatter"])
            fmt = qa.qa_plan(repo, ["make qa"], False, formatter="/tools/format", files=["notes"])
            self.assertEqual(fmt["files"], ["notes"])
            self.assertEqual(fmt["formatter"], "/tools/format")

    def test_format_paths_duplicate_and_out_of_scope(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp).resolve()
            (repo / "src").mkdir()
            (repo / "main.go").write_text("package main\n")
            (repo / "src" / "a.go").write_text("package src\n")
            self.assertIsNone(validation.format_paths(repo, ["main.go", "src/a.go"]))
            with self.assertRaises(ValueError):
                validation.format_paths(repo, ["main.go", "main.go"])
            for name in ("../outside.go", "/etc/passwd.go"):
                with self.assertRaises(ValueError):
                    validation.format_paths(repo, [name])
