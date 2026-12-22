"""Migration, opt-in formatting and generic validation boundaries."""

import tempfile
import unittest
from pathlib import Path

import config
import scoped_search
import validation


class MigrationTest(unittest.TestCase):
    def test_format_vectors(self):
        for tool in ("gofmt", "/trusted/gofmt", "/trusted/GOFMT"):
            with self.assertRaisesRegex(ValueError, "retired"):
                config.check_validation_tool(tool)
        self.assertIsNone(config.check_validation_tool("/tools/format-check"))

    def test_check_commands_order_and_scope(self):
        for cmds, fmt, files in [
            ([], "/bin/f", ["x"]),
            (["make qa"], None, ["x"]),
            (["make qa"], "/bin/f", []),
        ]:
            with self.assertRaisesRegex(ValueError, "assigned formatter"):
                scoped_search.qa_plan(Path.cwd(), cmds, False, formatter=fmt, files=files)

    def test_project_fields_reject_legacy_vectors(self):
        for suffix in ([], ["-s"], ["-s", "-w"], ["-w", "-s", "main.go"], ["-s", "-w", "main.go"]):
            with self.assertRaisesRegex(ValueError, "retired"):
                config._argv_list([["/tools/gofmt", *suffix]], "legacy", "checks")

    def test_formatter_explicit_plan_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "Makefile").touch()
            (repo / "notes").touch()
            plan = scoped_search.qa_plan(repo, ["make qa"], False)
            self.assertEqual(plan["files"], [])
            self.assertIsNone(plan["formatter"])
            fmt = scoped_search.qa_plan(repo, ["make qa"], False, formatter="/tools/format", files=["notes"])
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
