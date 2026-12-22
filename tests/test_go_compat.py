"""Offline regressions for the optional legacy Go compatibility helpers."""

import argparse
import tempfile
import unittest
from pathlib import Path

import go_compat
import validation


class GoCompatTest(unittest.TestCase):
    def test_format_vectors(self):
        argv = ["gofmt", "-s", "-w", "main.go", "src/a.go"]
        self.assertEqual(go_compat.gofmt_argv(go_compat.qa_fields([argv])), argv)
        self.assertEqual(go_compat.gofmt_files(argv), ["main.go", "src/a.go"])
        self.assertTrue(go_compat.is_gofmt(["/trusted/bin/gofmt"]))
        self.assertFalse(go_compat.is_gofmt(["gofmt-next"]))
        self.assertTrue(go_compat.is_go_name("src/a.go"))
        self.assertFalse(go_compat.is_go_name("notes.txt"))
        for bad in (
            [],
            ["gofmt"],
            ["gofmt", "-s"],
            ["gofmt", "-s", "-w"],
            ["gofmt", "-w", "-s", "main.go"],
            ["gofmt", "-s", "main.go"],
            ["rustfmt", "-s", "-w", "main.go"],
        ):
            with self.subTest(argv=bad), self.assertRaises(ValueError):
                go_compat.gofmt_files(bad)

    def test_check_commands_order_and_scope(self):
        fmt = ["gofmt", "-s", "-w", "main.go", "src/a.go"]
        qa = ["make", "qa"]
        self.assertEqual(go_compat.check_commands([fmt, qa], None), ["main.go", "src/a.go"])
        self.assertEqual(
            go_compat.check_commands([fmt, qa], ["main.go", "src/a.go"]),
            ["main.go", "src/a.go"],
        )
        with self.assertRaisesRegex(ValueError, "precede"):
            go_compat.check_commands([qa, fmt], None)
        with self.assertRaisesRegex(ValueError, "edit scope"):
            go_compat.check_commands([fmt, qa], ["main.go"])

    def test_project_fields_strict_boolean(self):
        self.assertEqual(go_compat.project_fields({}), {})
        self.assertEqual(go_compat.project_fields({"go": True}), {"go": True})
        self.assertEqual(go_compat.project_fields({"go": False}), {"go": False})
        for value in ("true", 1, 0, None, [], {}):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "boolean"):
                go_compat.project_fields({"go": value})

    def test_guidance_opt_in_and_plan_only(self):
        self.assertEqual(go_compat.guidance(argparse.Namespace(go=False)), "")
        self.assertEqual(go_compat.guidance(argparse.Namespace()), "")
        args = argparse.Namespace(go=True)
        self.assertTrue(go_compat.guidance(args).strip())
        fmt = ["gofmt", "-s", "-w", "main.go"]
        self.assertEqual(
            go_compat.qa_fields([fmt, ["make", "qa"]]),
            {"gofmt": "gofmt", "files": ["main.go"]},
        )
        self.assertEqual(go_compat.qa_fields([["make", "qa"]]), {"gofmt": None, "files": []})
        with self.assertRaisesRegex(ValueError, "one executable"):
            go_compat.qa_fields([["/a/gofmt", "-s", "-w", "x.go"], ["/b/gofmt", "-s", "-w", "y.go"]])
        self.assertEqual(go_compat.format_note({"files": []}), "")
        self.assertEqual(go_compat.format_note({"files": ["main.go"]}), "assigned gofmt then ")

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
