"""Offline regressions for the assignment search boundary. Run with python3 -B."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import checkout
import edits
import scoped_search as search
import test_repos
import workspace


class SearchTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.repo = self.base / "repo"
        self.log = self.base / "search-events.jsonl"
        self.src = self.repo / "src"
        self.extra = self.base / "repo-other"
        for folder in [self.src / "deep", self.extra, self.repo / ".qwen"]:
            folder.mkdir(parents=True)
        self.edit = self.src / "file.go"
        self.edit.write_text("original")
        (self.src / "deep/other.go").write_text("nested")
        self.git("init", "-q")
        self.git("add", "src")
        self.edit.write_text("existing edit")
        (self.src / "new.go").write_text("new")
        (self.extra / "extra.go").write_text("external")
        (self.src / "escape").symlink_to(self.extra)
        (self.repo / ".qwen/private.go").write_text("private")
        (self.repo / ".env").write_text("secret")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, check=True)

    def call(self, mode="files", directory=".", roots=None, **kw):
        return search.search(
            dict(mode=mode, directory=str(directory), **kw), self.repo, roots or [self.repo], self.log
        )

    def test_boundaries(self):
        with patch.object(search, "execute") as execute:
            for d in [
                "/",
                "/Users",
                "~",
                Path.home(),
                "..",
                self.extra,
                "src/escape",
                "src/../../repo-other",
                ".qwen",
                ".git",
            ]:
                with self.subTest(d=d), self.assertRaises(ValueError):
                    self.call(directory=d)
            for glob in ["../*", "/**", "!*.go"]:
                with self.assertRaises(ValueError):
                    self.call(glob=glob)
            execute.assert_not_called()
        self.assertFalse(self.log.exists())

    def test_explicit_grants(self):
        roots = search.root_policy(self.repo, [self.extra], [])
        self.assertIn("extra.go", self.call(directory=self.extra, roots=roots))
        for d in search.broad_roots():
            if not d.exists():
                continue
            with self.assertRaises(ValueError):
                search.root_policy(self.repo, [d], [])
        # Never actually recurse from a protected root during a test.
        roots = search.root_policy(self.repo, [], ["~"])
        with patch.object(search, "execute", return_value="ok"):
            self.assertEqual(self.call(directory="~", roots=roots), "ok")

    def test_root_alias(self):
        alias = self.repo / "alias"
        alias.symlink_to(Path.home())
        with self.assertRaises(ValueError):
            search.root_policy(self.repo, [alias], [])
        with self.assertRaises(ValueError):
            self.call(directory=alias)
        if Path("/users").exists() and Path("/users").samefile("/Users"):
            with self.assertRaises(ValueError):
                search.root_policy(self.repo, ["/users"], [])

    def test_targeted_searches(self):
        tracked = self.call("tracked", "src")
        self.assertIn("src/file.go", tracked)
        self.assertNotIn("new.go", tracked)
        files = self.call(glob="*.go")
        self.assertIn("new.go", files)
        self.assertNotIn("extra.go", files)
        self.assertNotIn("private.go", files)
        self.assertNotIn(".env", self.call(glob="*"))
        self.assertIn("existing edit", self.call("text", "src", pattern="^existing", glob="*.go"))
        self.assertEqual(self.call("text", pattern="--help"), "No matches.")
        self.assertFalse(self.log.exists())

    def test_retries(self):
        original = search.execute
        for mode in ["files", "tracked", "text"]:

            def slow_once(argv, cwd, repo):
                if runner.call_count == 1:
                    raise TimeoutError
                return original(argv, cwd, repo)

            with patch.object(search, "execute", side_effect=slow_once) as runner:
                result = self.call(mode, "src", **({"pattern": "."} if mode == "text" else {}))
                self.assertEqual(runner.call_count, 2)
                self.assertIn("Partial", result)
                self.assertIn("file.go", result)
                self.assertNotIn("other.go", result)
        self.assertEqual(self.edit.read_text(), "existing edit")
        events = [json.loads(line) for line in self.log.read_text().splitlines()]
        self.assertEqual(len(events), 3)
        for event in events:
            self.assertEqual(event["event"], "search_timeout")
            self.assertEqual(event["timeout_s"], 60)
            self.assertEqual(event["action"], "retry_depth_1")

    def test_bounded_stall(self):
        cmd = [sys.executable, "-c", "import time; time.sleep(10)"]
        with (
            patch.object(search, "TIMEOUT", 0.1),
            patch.object(search, "command", return_value=(cmd, self.src)),
        ):
            with self.assertRaisesRegex(ValueError, "timed out"):
                self.call()
        self.assertEqual(self.edit.read_text(), "existing edit")
        self.assertEqual(
            [json.loads(line)["action"] for line in self.log.read_text().splitlines()],
            ["retry_depth_1", "return_error"],
        )

    def test_stdio(self):
        cases = [{"mode": "files", "directory": "/"}, {"mode": "tracked"}]
        requests = [
            dict(jsonrpc="2.0", id=i, method="tools/call", params=dict(name="search", arguments=case))
            for i, case in enumerate(cases)
        ]
        output = subprocess.check_output(
            [sys.executable, "-I", "-B", search.__file__, self.repo, self.log, self.repo],
            input="".join(json.dumps(r) + "\n" for r in requests),
            text=True,
            timeout=5,
        )
        error, success = [json.loads(line)["result"] for line in output.splitlines()]
        self.assertTrue(error["isError"])
        self.assertFalse(success["isError"])
        self.assertIn("file.go", success["content"][0]["text"])


class DeveloperQATest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name).resolve() / "checkout"
        self.repo.mkdir()
        self.file = self.repo / "Makefile"
        self.file.write_text("qa:\n\t@test -e good || (echo 'fix this'; exit 1)\n")
        self.log = self.repo.parent / "events.jsonl"
        self.receipt = self.log.with_suffix(".qa")
        self.plan = search.qa_plan(self.repo, ["make qa"], False)
        self.request = {"method": "tools/call", "params": {"name": "make_qa", "arguments": {}}}

    def invoke(self):
        return search.respond(self.request, self.repo, [], self.log, self.plan)

    def test_fast_inventory_failure_repair_and_last_slot(self):
        import run

        listing = {"method": "tools/list"}

        def names():
            return [t["name"] for t in search.respond(listing, self.repo, [], self.log, self.plan)["tools"]]

        self.request["params"]["name"] = "make_qa_fast"
        self.assertTrue(self.invoke()["isError"])
        self.assertNotIn("make_qa_fast", names())
        self.file.write_text("qa-fast:\n\t@test -e valid\nqa:\n\t@test -e good\n")
        self.plan = search.qa_plan(self.repo, ["make qa-fast", "make qa"], False)
        self.assertEqual(names(), ["search", "make_qa", "make_qa_fast"])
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
        self.plan = search.qa_plan(self.repo, ["make qa-fast", "make qa"], False)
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
        self.plan = search.qa_plan(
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
            self.assertIsNone(search.qa_plan(self.repo, [arg], inspect))
        self.plan = None
        self.assertTrue(self.invoke()["isError"])
        self.assertFalse(self.receipt.exists())

    def test_no_overrides_or_changed_makefile(self):
        with patch.object(search.subprocess, "run") as command:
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

    def test_rejects_unsafe_format_paths(self):
        (self.repo / "link.go").symlink_to(self.file)
        with patch.object(search.subprocess, "run") as command:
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

    def prepare_journal(self):
        test_repos.initialize(self.repo)
        identity, revision = checkout.observe(self.repo)
        edits.prepare(
            self.repo,
            self.log.parent / "recovery",
            ["one.src"],
            identity,
            revision,
            workspace.snapshot(self.repo),
        )

    def test_missing_journal_prevents_developer_formatting(self):
        target = self.repo / "one.src"
        target.write_text("package  demo\n")
        self.plan = search.qa_plan(
            self.repo, ["make qa"], False, formatter=shutil.which("fixture-format"), files=["one.src"]
        )
        self.assertTrue(self.invoke()["isError"])
        self.assertEqual(target.read_text(), "package  demo\n")

    def test_stdio_formats_only_declared_files_before_qa(self):
        import run

        (self.repo / "good").touch()
        target = self.repo / "one.src"
        other = self.repo / "two.src"
        for path in (target, other):
            path.write_text("package  demo\n")
        self.prepare_journal()
        plan = search.qa_plan(
            self.repo, ["make qa"], False, formatter=shutil.which("fixture-format"), files=["one.src"]
        )
        with patch.object(run.Path, "cwd", return_value=self.repo):
            config = json.loads(run.search_config([self.repo], self.log, plan))["mcpServers"]["scoped"]
        req = [{"id": 1, "method": "tools/list"}, dict(self.request, id=2)]
        output = subprocess.check_output(
            [config["command"], *config["args"]],
            input="".join(json.dumps(r) + "\n" for r in req),
            text=True,
            timeout=10,
        )
        tools, result = [json.loads(line)["result"] for line in output.splitlines()]
        self.assertEqual([t["name"] for t in tools["tools"]], ["search", "make_qa"])
        self.assertFalse(result["isError"], result)
        self.assertEqual(target.read_text(), "package demo\n")
        self.assertEqual(other.read_text(), "package  demo\n")

    def test_failed_formatter_never_runs_make(self):
        target = self.repo / "one.src"
        target.write_text("broken")
        self.prepare_journal()
        self.file.write_text("qa:\n\t@echo ran > marker\n")
        self.plan = search.qa_plan(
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
