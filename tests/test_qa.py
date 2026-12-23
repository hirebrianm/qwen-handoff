"""Native client request and result correlation for one developer attempt."""

import unittest
from pathlib import Path
from unittest import mock

import validation


class DeveloperQATest(unittest.TestCase):
    def setUp(self):
        self.state = {}
        with mock.patch("validation.shutil.which", return_value="/usr/bin/make"):
            self.qa = validation.NativeQA(["/usr/bin/make", "qa"], self.state)

    def request(self, command="make qa", tid="a", **args):
        self.qa.request({"name": "run_shell_command", "id": tid, "input": {"command": command, **args}})

    def result(self, tid="a", error=False, content="Exit Code: 0"):
        self.qa.result({"tool_use_id": tid, "is_error": error, "content": content})

    def test_bare_make_must_match_the_approved_program(self):
        command = ["/approved/make", "qa"]
        with mock.patch("validation.shutil.which", return_value="/other/make"):
            qa = validation.NativeQA(command, {})
        self.assertEqual(qa.display, "/approved/make qa")

        def request(call_id, text):
            return qa.request({"id": call_id, "name": "run_shell_command", "input": {"command": text}})

        self.assertFalse(request("other", "make qa"))
        self.assertFalse(qa.result({"tool_use_id": "other", "is_error": False, "content": "ok"}))
        self.assertFalse(qa.succeeded)
        self.assertTrue(request("right", "/approved/make qa"))
        self.assertTrue(qa.result({"tool_use_id": "right", "is_error": False, "content": "ok"}))
        self.assertTrue(qa.succeeded)
        with mock.patch("validation.shutil.which", return_value=command[0]):
            qa = validation.NativeQA(command, {})
        self.assertEqual(qa.display, "make qa")
        self.assertTrue(request("same", "make qa"))

    def test_matches_exact_native_command_and_current_directory(self):
        self.request("/usr/bin/make qa", directory=str(Path.cwd()))
        self.result(content=[{"type": "text", "text": "checks complete"}])
        self.assertTrue(self.qa.succeeded)
        self.assertEqual(self.state["developer_qa_runs"], 1)

    def test_missing_or_unrelated_results(self):
        self.request()
        self.result("other")
        self.assertFalse(self.qa.succeeded)
        self.result()
        self.assertTrue(self.qa.succeeded)

    def test_failure_then_retry(self):
        self.request()
        self.result(error=True)
        self.assertFalse(self.qa.succeeded)
        self.request(tid="next")
        self.result("next")
        self.assertTrue(self.qa.succeeded)
        self.assertEqual(self.state["developer_qa_failures"], 1)

    def test_requires_successful_client_status_and_final_exit(self):
        for i, (error, text) in enumerate(
            (
                (None, "Exit Code: 0"),
                (False, "Exit Code: 0\nExit Code: 2"),
                (False, "failed"),
                (False, "Directory: (root)\nOutput (stdout and stderr combined): done"),
                (False, "Exit Code: "),
                (False, "  "),
                (False, None),
                (False, [{"text": None}]),
                (True, "full-qa-passed"),
                (None, "full-qa-passed"),
                (True, "Exit Code: 0"),
            )
        ):
            self.request(tid=str(i))
            self.result(str(i), error, text)
            self.assertFalse(self.qa.succeeded)

    def test_native_stdout_only_success_and_subsequent_edit(self):
        self.request()
        self.result(content="full-qa-passed")
        self.assertTrue(self.qa.succeeded)
        self.qa.request({"id": "edit", "name": "edit"})
        self.result("edit")
        self.assertFalse(self.qa.succeeded)
        self.request(tid="next")
        self.result("next", content="lint complete\n17 tests passed")
        self.assertTrue(self.qa.succeeded)
        self.assertEqual(self.state["developer_qa_failures"], 0)

    def test_compound_fast_and_other_commands_never_substitute(self):
        for i, command in enumerate(
            (
                "make qa-fast",
                "make qa && echo yes",
                "make qa || true",
                "/other/make qa",
                "make qa &",
                "echo make qa",
            )
        ):
            self.request(command, tid=str(i))
            self.result(str(i))
            self.assertFalse(self.qa.succeeded)
        self.assertEqual(self.state["developer_qa_runs"], 0)

    def test_different_directory_and_background_ignored(self):
        self.request(directory="sub")
        self.result()
        self.request(tid="b", is_background=True)
        self.result("b")
        self.assertFalse(self.qa.succeeded)
        self.assertEqual(self.state["developer_qa_runs"], 0)

    def test_reused_id_cannot_replace_failure(self):
        self.request()
        self.result(error=True)
        with self.assertRaisesRegex(ValueError, "reused"):
            self.request()
        self.assertFalse(self.qa.succeeded)

    def test_intervening_change_discards_pending_result(self):
        self.request()
        self.qa.request({"id": "edit", "name": "edit"})
        self.result()
        self.assertFalse(self.qa.succeeded)

    def test_formatting_requires_another_full_pass(self):
        self.request()
        self.result()
        self.qa.request({"id": "edit", "name": "read_file"})
        self.qa.request({"id": "status", "name": "client_status"})
        self.assertTrue(self.qa.succeeded)
        self.request("make fmt", tid="b")
        self.result("b")
        self.assertFalse(self.qa.succeeded)

    def test_new_attempt_never_inherits_an_earlier_pass(self):
        self.request()
        self.result()
        other = validation.NativeQA(["make", "qa"], self.state)
        self.assertFalse(other.succeeded)
        self.assertEqual(self.state["developer_qa_runs"], 0)

    def test_incomplete_and_interrupted_native_results(self):
        footer = (
            "Directory: (root)\nOutput (stdout and stderr combined): (empty)\n"
            "Execution Error: (none)\nExit Code: 0\nSignal: (none)\nProcess Group PGID: (none)"
        )
        for content in (footer, footer + "\n\nIf this command created a file...", "./check", "Exit Code: 2"):
            self.assertTrue(validation.shell_success(dict(content=content, is_error=False)))
        for content in (
            footer.replace("Signal: (none)", "Signal: SIGKILL"),
            footer.replace("Execution Error: (none)", "Execution Error: denied"),
            footer.replace("Exit Code: 0", "Exit Code: 2"),
            "Exit Code: 0\nSignal: SIGKILL",
            "Command execution was cancelled by user",
            "cancelled",
            [{"type": "image", "text": "ok"}, None],
            [{"type": "text", "text": "ok"}, {}],
            [],
        ):
            self.assertFalse(validation.shell_success(dict(content=content, is_error=False)), content)

    def test_late_duplicate_and_reused_identifiers(self):
        self.qa.request({"id": "reader", "name": "read_file"})
        with self.assertRaisesRegex(ValueError, "reused"):
            self.request(tid="reader")
        self.request()
        self.result()
        self.request(tid="next")
        self.result("next")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.result()
        self.result("orphan")
        with self.assertRaisesRegex(ValueError, "reused"):
            self.request(tid="orphan")

    def test_unfinished_child_write_cannot_overlap_qa(self):
        self.qa.request({"id": "w", "name": "edit"}, child=True)
        self.request()
        self.result()
        self.result("w")
        self.assertFalse(self.qa.succeeded)
        self.request(tid="fresh")
        self.result("fresh")
        self.assertTrue(self.qa.succeeded)
