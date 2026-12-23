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
            if error is None or text is None or isinstance(text, list):
                with self.assertRaisesRegex(ValueError, "writer result"):
                    self.result(str(i), error, text)
                self.assertIn(str(i), self.qa.writers)
                # A malformed result ends the attempt. Exercise the next
                # case independently of that still-open write.
                self.assertFalse(self.qa.succeeded)
                self.qa = validation.NativeQA(["/usr/bin/make", "qa"], self.state)
            else:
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

    def test_project_output_and_interruption_reports(self):
        for text in (
            "Cancelled tests: 0\n17 tests passed",
            "Signal: 0\n17 tests passed",
            "Cancelled tests: 0\nSignal: 0\n17 tests passed",
            "Interrupted requests: 3",
            "Signal: stable",
        ):
            self.assertTrue(validation.shell_success(dict(is_error=False, content=text)), text)
            self.assertFalse(validation.shell_success(dict(is_error=True, content=text)), text)
        for text in (
            "Command timed out after 3000ms before it could complete.\npartial output",
            "Tool execution was interrupted.",
            "Cancelled by user",
            "Signal: 15",
            "Signal: SIGTERM",
            "Exit Code: 0\nSignal: 9",
            "Execution Error: command failed",
            "Execution Error: (none)\nExit Code: 0\nSignal: (none)",
            "Exit Code: 0\npartial output\nExit Code: 2",
        ):
            self.assertFalse(validation.shell_success(dict(is_error=False, content=text)), text)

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

    def test_stdout_statistics_are_not_terminal_status(self):
        samples = [
            f"{label}: 0\n20 tests passed"
            for label in ("Canceled", "Interrupted", "Aborted", "Timed out", "Cancelled")
        ]
        samples.extend(
            (
                "  cAnCeLlEd : 12\nPassed: 5",
                "ABORTED:\t4\nRetries = 2",
                "Interruptions | 3",
                "Timed out = 9",
                "Interrupted: 2, skipped: 4",
                "Signal: SIGTERM reported by fixture\nall tests passed",
                'expected "Command was cancelled by user" in stderr',
                "example\nSignal: 15 test cases\nok",
                "Execution Error: 0\nPassed: 4",
                "Execution Error: 0, Failed: 0, Passed: 21",
                "Execution Error: 0 (0%)\nPassed: 21",
                "Execution Error: 0 tests\nPassed: 21",
                "Execution Error: 0件\n成功: 21件",
                'expected "Command was cancelled by user before it could start."',
            )
        )
        for text in samples:
            for content in (text, [dict(type="text", text=line) for line in text.splitlines()]):
                with self.subTest(content=content):
                    self.assertTrue(validation.shell_success(dict(is_error=False, content=content)))
                    self.assertFalse(validation.shell_success(dict(is_error=True, content=content)))

    def test_client_termination_cannot_be_overridden_by_counts(self):
        for text in (
            "[Operation Cancelled] Reason: User intentionally cancelled this tool call.\nPassed: 1",
            "Command was cancelled by user before it could complete. There was no output before it was cancelled.",
            "Command terminated by signal: 15",
            "Command terminated by signal: SIGTERM\nCancelled: 0",
            "Command exited with code: 2",
            "Passed: 12\nCommand exited with code: 2",
            "Exit Code: 2\nSignal: (none)",
            "Command was cancelled by user before it could start.",
            "building\nCommand cancelled by user.",
            "Signal: SIGKILL\nCancelled: 0",
            "Directory: (root)\nOutput (stdout and stderr combined): ok\nExit Code: 0",
            "Directory: (root)\nOutput (stdout and stderr combined): ok\nExecution Error: (none)\n"
            "Exit Code: 2\nSignal: (none)\nProcess Group PGID: (none)",
        ):
            with self.subTest(text=text):
                self.assertFalse(validation.shell_success(dict(is_error=False, content=text)))

    def test_project_text_inside_a_successful_envelope_is_not_a_terminal(self):
        text = "Command was cancelled by user before it could start."
        envelope = (
            f"Directory: (root)\nOutput (stdout and stderr combined): {text}\n"
            "Execution Error: (none)\nExit Code: 0\nSignal: (none)\nProcess Group PGID: 42"
        )
        for output, error, accepted in (
            (text, False, False),
            (envelope, False, True),
            (envelope, True, False),
        ):
            with self.subTest(output=output, error=error):
                self.assertEqual(validation.shell_success(dict(content=output, is_error=error)), accepted)

    def test_explicit_call_identity_must_agree_before_settling_a_write(self):
        for parent in (None, "parent"):
            origin = dict(session="s", parent=parent)
            call = dict(
                id="w",
                name="edit",
                tool_name="edit",
                tool_use_id="w",
                session_id="s",
                parent_tool_use_id=parent,
            )
            result = dict(call, is_error=False)
            qa = validation.NativeQA(["make", "qa"], {})
            qa.request(call, partial=True, **origin)
            for field, value in (
                ("name", "read_file"),
                ("tool_name", "read_file"),
                ("session_id", "other"),
                ("parent_tool_use_id", "other"),
                ("tool_use_id", "different"),
                ("id", "different"),
            ):
                for wrong in (value, None, False, []):
                    with self.subTest(parent=parent, field=field, wrong=wrong):
                        if wrong == call[field]:
                            continue
                        with self.assertRaises(ValueError):
                            qa.request(dict(call, **{field: wrong}), **origin)
            qa.request(call, **origin)
            for field in call:
                for wrong in ("other", None, False, []):
                    if wrong == call[field]:
                        continue
                    with self.subTest(parent=parent, field=field, wrong=wrong), self.assertRaises(ValueError):
                        qa.result(dict(result, **{field: wrong}), **origin)
                    self.assertIn("w", qa.writers)
            qa.result(result, **origin)
            self.assertFalse(qa.writers)

    def test_writer_terminal_shape_and_owner(self):
        for parent in (None, "child"):
            for fields in (
                {},
                {"content": "done"},
                {"is_error": None},
                {"is_error": 0},
                {"is_error": "false", "content": {}},
                *(
                    {"is_error": False, "content": value}
                    for value in (
                        None,
                        1,
                        {},
                        [],
                        [{"text": "done"}],
                        [{"type": "text", "text": 2}],
                        [{"type": "text", "text": "done"}, None],
                    )
                ),
                {"is_error": False, "content": "ok", "name": "edit", "input": {}},
                {"is_error": False, "id": "different"},
            ):
                with self.subTest(parent=parent, fields=fields):
                    qa = validation.NativeQA(["make", "qa"], {})
                    qa.request(dict(id="w", name="edit"), session="s", parent=parent)
                    bad = dict(type="tool_result", tool_use_id="w", **fields)
                    with self.assertRaisesRegex(ValueError, "writer result"):
                        qa.result(bad, session="s", parent=parent)
                    self.assertIn("w", qa.writers)
                    self.assertFalse(qa.succeeded)

    def test_empty_and_failed_writes_settle_without_granting_qa(self):
        for fields in (
            dict(is_error=False),
            dict(is_error=False, content=""),
            dict(is_error=True, content="no match"),
            dict(is_error=False, content=[dict(type="text", text="updated")]),
        ):
            with self.subTest(fields=fields):
                qa = validation.NativeQA(["make", "qa"], {})
                qa.request(dict(id="w", name="edit"))
                shell = dict(name="run_shell_command", input=dict(command="make qa"))
                self.assertFalse(qa.request(dict(shell, id="overlap")))
                qa.result(dict(tool_use_id="w", **fields))
                qa.result(dict(tool_use_id="overlap", content="ok", is_error=False))
                self.assertFalse(qa.succeeded)
                self.assertTrue(qa.request(dict(shell, id="fresh")))
                qa.result(dict(tool_use_id="fresh", content="ok", is_error=False))
                self.assertTrue(qa.succeeded)

    def test_unfinished_child_write_cannot_overlap_qa(self):
        self.qa.request({"id": "w", "name": "edit"}, parent="child")
        self.request()
        self.result()
        self.qa.result({"tool_use_id": "w", "is_error": False}, parent="child")
        self.assertFalse(self.qa.succeeded)
        self.request(tid="fresh")
        self.result("fresh")
        self.assertTrue(self.qa.succeeded)

    def test_writers_require_matching_session_parent_and_id(self):
        call = {"id": "a", "name": "edit"}
        self.qa.request(call, session="s", parent="p")
        self.qa.request(dict(call, id="b"), session="s", parent="p")
        with self.assertRaisesRegex(ValueError, "reused"):
            self.qa.request(call, session="other", parent="p")
        for session, parent in (("s", None), ("other", "p"), ("s", "other"), (None, "p")):
            with self.assertRaisesRegex(ValueError, "origin"):
                self.qa.result({"tool_use_id": "a"}, session=session, parent=parent)
        with self.assertRaisesRegex(ValueError, "missing"):
            self.qa.result({}, session="s", parent="p")
        self.qa.result({"tool_use_id": "b", "is_error": False}, session="s", parent="p")
        self.request(tid="overlap")
        self.qa.result({"tool_use_id": "a", "is_error": False}, session="s", parent="p")
        self.result("overlap")
        self.assertFalse(self.qa.succeeded)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.qa.result({"tool_use_id": "a"}, session="s", parent="p")
        self.request(tid="fresh")
        self.result("fresh")
        self.assertTrue(self.qa.succeeded)
