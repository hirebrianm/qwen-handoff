"""Validation-only MCP regression tests."""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import qa
import test_repos


class DeveloperQATest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name).resolve() / "checkout"
        test_repos.initialize(self.repo)
        self.file = self.repo / "Makefile"
        self.file.write_text("qa:\n\t@test -e good || (echo 'fix this'; exit 1)\n")
        self.log = self.repo.parent / "events.jsonl"
        self.receipt = self.log.with_suffix(".qa")
        self.plan = qa.qa_plan(self.repo, ["make qa"], False)
        self.request = {"method": "tools/call", "params": {"name": "make_qa", "arguments": {}}}

    def invoke(self):
        return qa.respond(self.request, self.repo, self.log, self.plan)

    def test_fast_inventory_failure_repair_and_last_slot(self):
        import run

        listing = {"method": "tools/list"}

        def names():
            return [t["name"] for t in qa.respond(listing, self.repo, self.log, self.plan)["tools"]]

        self.request["params"]["name"] = "make_qa_fast"
        self.assertTrue(self.invoke()["isError"])
        self.assertNotIn("make_qa_fast", names())
        self.file.write_text("qa-fast:\n\t@test -e valid\nqa:\n\t@test -e good\n")
        self.plan = qa.qa_plan(self.repo, ["make qa-fast", "make qa"], False)
        self.assertEqual(names(), ["make_qa", "make_qa_fast"])
        self.request["params"]["arguments"] = {"cmd": "x"}
        self.assertTrue(self.invoke()["isError"])
        self.request["params"]["arguments"] = {}
        self.assertTrue(self.invoke()["isError"])
        (self.repo / "valid").touch()
        self.request["params"]["name"] = "make_qa"
        self.assertTrue(self.invoke()["isError"])
        self.request["params"]["name"] = "make_qa_fast"
        for _ in range(5):
            self.assertFalse(self.invoke()["isError"])
        with self.assertRaises(run.Stop):
            run.verify_developer_qa(self.receipt, {}, 0, self.plan, self.repo)
        self.assertIn("reserved", self.invoke()["content"][0]["text"])
        self.request["params"]["name"] = "make_qa"
        (self.repo / "good").touch()
        self.assertFalse(self.invoke()["isError"])
        state = {}
        run.verify_developer_qa(self.receipt, state, 0, self.plan, self.repo)
        self.assertEqual(state["developer_qa_fast_failures"], 1)
        self.assertEqual(state["developer_qa_failures"], 1)
        self.assertTrue(self.invoke()["isError"])

    def test_fast_signature_pending_and_later_edit(self):
        import run

        self.file.write_text("qa-fast:\n\t@: > /dev/null\nqa:\n\t@: > /dev/null\n")
        self.plan = qa.qa_plan(self.repo, ["make qa-fast", "make qa"], False)
        self.assertFalse(self.invoke()["isError"])
        (self.repo / "changed").touch()
        self.request["params"]["name"] = "make_qa_fast"
        self.assertFalse(self.invoke()["isError"])
        data = self.receipt.read_text()
        for evidence in (data, data.replace("developer_qa_fast", "developer_qa"), data + data):
            self.receipt.write_text(evidence)
            with self.assertRaises(run.Stop):
                run.verify_developer_qa(self.receipt, {}, 0, self.plan, self.repo)
        self.receipt.write_text(data)
        with self.assertRaises(run.Stop):
            run.verify_developer_qa(self.receipt, {}, 0, dict(self.plan, attempt="other"), self.repo)
        self.receipt.with_suffix(".pending").touch()
        self.assertTrue(self.invoke()["isError"])
        with self.assertRaisesRegex(run.Stop, "interrupted"):
            run.verify_developer_qa(self.receipt, {}, 0, self.plan, self.repo)

    def test_fast_refuses_writes_and_never_formats(self):
        self.file.write_text("qa-fast:\n\t@echo changed > other\nqa:\n\t@: > /dev/null\n")
        (self.repo / "one.src").write_text("must never format")
        self.plan = qa.qa_plan(
            self.repo,
            ["make qa-fast", "make qa"],
            False,
            formatter=shutil.which("fixture-format"),
            files=["one.src"],
        )
        self.request["params"]["name"] = "make_qa_fast"
        self.assertIn("changed the workspace", self.invoke()["content"][0]["text"])
        self.assertTrue((self.repo / "other").is_file())

    def test_no_qa_for_inspection_or_other_commands(self):
        for arg, inspect in [("make qa", True), ("make qa-bypass", False), ("go test", False)]:
            self.assertIsNone(qa.qa_plan(self.repo, [arg], inspect))
        self.plan = None
        self.assertTrue(self.invoke()["isError"])
        self.assertFalse(self.receipt.exists())

    def test_no_overrides_or_changed_makefile(self):
        with patch.object(qa.validation, "developer_command") as command:
            self.request["params"]["arguments"] = {"cmd": "make all"}
            self.assertTrue(self.invoke()["isError"])
            self.request["params"]["arguments"] = {}
            alternate = self.repo / "GNUmakefile"
            alternate.write_text("qa:\n\t@true\n")
            self.assertTrue(self.invoke()["isError"])
            alternate.unlink()
            self.file.write_text("qa:\n\t@true\n")
            self.assertTrue(self.invoke()["isError"])
            command.assert_not_called()

    def test_ignored_include_and_new_source_are_bound_to_fresh_receipts(self):
        import run

        (self.repo / ".gitignore").write_text("rules\n")
        rules = self.repo / "rules"
        rules.write_text("result=1\n")
        self.file.write_text('include rules\nqa:\n\t@test "$(result)" = 1 || exit 1\n')
        self.plan = qa.qa_plan(self.repo, ["make qa"], False)
        self.assertFalse(self.invoke()["isError"])
        (self.repo / "new.src").touch()
        with self.assertRaisesRegex(run.Stop, "stale"):
            run.verify_developer_qa(self.receipt, {}, 0, self.plan, self.repo)
        self.assertFalse(self.invoke()["isError"])
        rules.write_text("result=2\n")
        with self.assertRaisesRegex(run.Stop, "infrastructure"):
            run.verify_developer_qa(self.receipt, {}, 0, self.plan, self.repo)
        self.assertTrue(self.invoke()["isError"])

    def test_rejects_unsafe_format_paths(self):
        (self.repo / "link.go").symlink_to(self.file)
        with patch.object(qa.validation, "developer_command") as command:
            for name in ("../x.go", "/tmp/f.go", "-w", "link.go", ".git/x.go", "."):  # noqa: S108 - synthetic regression fixture
                self.plan["files"] = [name]
                self.assertTrue(self.invoke()["isError"])
            command.assert_not_called()

    def test_missing_failure_success_stale_and_regression(self):
        import run

        state = {}
        with self.assertRaises(run.Stop):
            run.verify_developer_qa(self.receipt, state, 0, self.plan, self.repo)
        result = self.invoke()
        self.assertTrue(result["isError"])
        self.assertIn("fix this", result["content"][0]["text"])
        with self.assertRaises(run.Stop):
            run.verify_developer_qa(self.receipt, state, 0, self.plan, self.repo)
        (self.repo / "good").touch()
        self.assertFalse(self.invoke()["isError"])
        run.verify_developer_qa(self.receipt, state, 0, self.plan, self.repo)
        self.assertEqual((state["developer_qa_runs"], state["developer_qa_failures"]), (2, 1))
        with self.assertRaises(run.Stop):
            run.verify_developer_qa(self.receipt, state, float("inf"), self.plan, self.repo)
        (self.repo / "good").unlink()
        self.assertTrue(self.invoke()["isError"])
        with self.assertRaises(run.Stop):
            run.verify_developer_qa(self.receipt, state, 0, self.plan, self.repo)
        self.assertNotIn("fix this", self.receipt.read_text())
        self.assertFalse(self.log.exists())

    def test_stdio_formats_only_declared_files_before_qa(self):
        import run

        (self.repo / "good").touch()
        target = self.repo / "one.src"
        other = self.repo / "two.src"
        for path in (target, other):
            path.write_text("package  demo\n")

        plan = qa.qa_plan(
            self.repo, ["make qa"], False, formatter=shutil.which("fixture-format"), files=["one.src"]
        )
        with patch.object(run.Path, "cwd", return_value=self.repo):
            config = json.loads(run.qa_config(self.log, plan))["mcpServers"]["scoped"]
        req = [{"id": 1, "method": "tools/list"}, dict(self.request, id=2)]
        output = subprocess.check_output(
            [config["command"], *config["args"]],
            input="".join(json.dumps(r) + "\n" for r in req),
            text=True,
            timeout=10,
        )
        tools, result = [json.loads(line)["result"] for line in output.splitlines()]
        self.assertEqual([t["name"] for t in tools["tools"]], ["make_qa"])
        self.assertFalse(result["isError"], result)
        self.assertEqual(target.read_text(), "package demo\n")
        self.assertEqual(other.read_text(), "package  demo\n")

    def test_failed_formatter_never_runs_make(self):
        target = self.repo / "one.src"
        target.write_text("broken")

        self.file.write_text("qa:\n\t@echo ran > marker\n")
        self.plan = qa.qa_plan(
            self.repo, ["make qa"], False, formatter=shutil.which("fixture-format"), files=["one.src"]
        )
        self.assertTrue(self.invoke()["isError"])
        self.assertFalse((self.repo / "marker").exists())
        self.assertEqual(target.read_text(), "broken")

    def test_only_actual_edit_requests_invalidate_last_pass(self):
        import run

        for name in ("edit", "write_file", "read_file", "mcp__scoped__make_qa"):
            msg = {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name}]}}
            self.assertEqual(run.requests_edit(msg), name in ("edit", "write_file"))
        self.assertFalse(run.requests_edit({"type": "assistant", "message": None}))


if __name__ == "__main__":
    unittest.main()
