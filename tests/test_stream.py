"""Stream and completion regressions using synthetic workers."""

import io
import json
import os
import string
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import run


def retry(**kw):
    data = dict(reason="retry", discardedToolCalls=0, preserveText=False)
    data.update(kw)
    return dict(type="system", subtype="retry", uuid=str(uuid.uuid4()), data=data)


def init(model):
    return dict(type="system", subtype="init", model=model, tools=["structured_output"])


def edit_request(name="edit"):
    return dict(
        type="assistant",
        message={"content": [{"type": "tool_use", "name": name, "input": {"file_path": "x"}}]},
    )


def completion(**kw):
    msg = dict(
        type="result",
        subtype="success",
        is_error=False,
        terminal_reason="completed",
        structured_result=dict(status="ready", summary="  done  "),
    )
    msg.update(kw)
    return msg


class StreamFixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        home = patch.object(Path, "home", return_value=self.home)
        home.start()
        self.addCleanup(home.stop)
        self.session = str(uuid.uuid4())
        env = patch.dict(os.environ, HOME=str(self.home))
        env.start()
        self.addCleanup(env.stop)

    def line(self, msg):
        return json.dumps(dict(msg, session_id=self.session)) + "\n"

    def worker(self, lines):
        if not any('"subtype": "init"' in line for line in lines):
            lines = [self.line(init("local")), *lines]
        path = self.home / f"worker-{uuid.uuid4().hex[:8]}.py"
        path.write_text(f"for line in {lines!r}:\n    print(line, flush=True)\n")
        return path

    def batch_args(self, **kw):
        base = dict(
            deadline=time.monotonic() + 60,
            warn=600,
            idle=1200,
            limit=None,
            launcher="qwen-project",
            investigate=True,
            final_check=[],
            check=[],
            model="local",
            inspect_first=False,
            repairs=2,
            unit="one",
            kind="initial",
        )
        base.update(kw)
        return SimpleNamespace(**base)

    def run_batch(self, path, args):
        popen = subprocess.Popen
        out = io.StringIO()

        def fake(command, **kwargs):
            return popen([sys.executable, "-B", str(path)], **kwargs)

        with (
            patch.object(run, "identity", return_value=("head", "branch")),
            patch.object(run.sp, "Popen", side_effect=fake),
            redirect_stdout(out),
        ):
            batch = run.Batch(args, self.home)
            try:
                batch.run(["one change"])
            except (run.Stop, ValueError) as exc:
                return batch, exc, out
            return batch, None, out


class InvestigationDeliveryTest(StreamFixture):
    def setUp(self):
        super().setUp()
        self.home = self.home.resolve() / "batch"
        self.home.mkdir(mode=0o700)
        self.path = self.home / "findings-1-1.txt"
        self.record = self.home / "pass-1-1.json"
        # Batch normally runs under the CLI's private umask.
        self.addCleanup(os.umask, os.umask(0o077))

    def send(self, summary, status="ready", **args):
        data = completion(structured_result=dict(status=status, summary=summary))
        worker = self.worker([self.line(data)])
        return self.run_batch(worker, self.batch_args(**args))

    def test_long_report_keeps_private_tail_without_expanding_status(self):
        prefix = "evidence " * 250
        text = prefix + (
            '\nsecret=OMIT\n"api_key": "OMIT"\n/home/dev/file\n~/notes\n'
            "-----BEGIN RSA PRIVATE KEY-----\nOMIT\n-----END RSA PRIVATE KEY-----\n"
            "\n- Verify the second caller.\n\t例\ud800\x1b\u202e"
        )
        batch, error, out = self.send(text)
        self.assertIsNone(error)
        self.assertNotIn("item", batch.state)
        self.assertNotIn("progress_line", batch.state)
        reviewed = self.record.read_bytes()
        row = json.loads(reviewed)
        self.assertEqual(row["outcome"], "investigation_complete")
        self.assertEqual(row["summary"], prefix[:1980] + " [truncated]")
        self.assertEqual(row["findings"], batch.state["findings"])
        self.assertEqual(row["findings"]["status"], "saved")
        for compact in (out.getvalue(), (self.home / "status.json").read_text(), reviewed.decode()):
            self.assertNotIn("second caller", compact)
            self.assertNotIn("OMIT", compact)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(
            run.read_findings(self.home, reviewed),
            prefix + "\n[sensitive line withheld]\n"
            "[sensitive line withheld]\n"
            "[private path]\n[private path]\n[sensitive line withheld]\n\n- Verify the second caller.\n\t例",
        )

    def test_reject_stale_pass_and_malformed_or_mismatched_identity(self):
        self.send("a" * 2001)
        reviewed = self.record.read_bytes()
        self.assertEqual(run.read_findings(self.home, reviewed), "a" * 2001)
        row = json.loads(reviewed)
        for wrong in (
            dict(attempt="../1"),
            dict(part=True),
            dict(attempt=0),
            dict(dir="other"),
            dict(investigate=False),
            dict(session="other"),
            dict(findings=None),
            dict(findings={"status": "saved"}),
            dict(findings={**row["findings"], "status": "truncated"}),
            dict(findings={"status": "saved", "sha256": []}),
        ):
            with self.subTest(change=wrong):
                self.record.write_text(json.dumps(row | wrong))
                for raw in (reviewed, self.record.read_bytes()):
                    with self.assertRaises(ValueError):
                        run.read_findings(self.home, raw)
        for malformed in (None, b"[]", b'{"part":1,"part":1}', b"\xff", b"{}"):
            with self.assertRaises(ValueError):
                run.read_findings(self.home, malformed)
        self.record.unlink()
        with self.assertRaises(ValueError):
            run.read_findings(self.home, reviewed)

    def test_unsafe_paths_or_changed_files_are_not_evidence(self):
        self.send("x" * 2100)
        reviewed = self.record.read_bytes()

        def reject(folder):
            with self.assertRaises(ValueError):
                run.read_findings(folder, reviewed)

        reject(self.home / ".." / self.home.name)
        self.home.chmod(0o755)
        reject(self.home)
        self.home.chmod(0o700)
        with patch.object(os, "getuid", return_value=os.getuid() + 1):
            reject(self.home)
        for file in (self.path, self.record):
            file.chmod(0o644)
            reject(self.home)
            file.chmod(0o600)
            link = self.home / "link"
            link.hardlink_to(file)
            reject(self.home)
            file.unlink()
            file.symlink_to(link)
            reject(self.home)
            file.unlink()
            link.rename(file)
        self.assertEqual(run.read_findings(self.home, reviewed), "x" * 2100)
        for replacement in (b"stale", b"\xff", b"x" * 32769):
            self.path.write_bytes(replacement)
            reject(self.home)
        self.path.unlink()
        reject(self.home)

    def test_utf8_limit_and_blocked_outcome(self):
        for size, expected in [(32768, "saved"), (32769, "truncated")]:
            with self.subTest(size=size):
                text = "abc " * 8191 + "a" * (size - 32768) + "🧪"
                batch, error, _ = self.send(text, status="blocked", item=3)
                self.assertEqual(str(error), "developer blocked")
                reviewed = self.record.read_bytes()
                row = json.loads(reviewed)
                self.assertEqual(row["outcome"], "worker_reported_blocked")
                self.assertEqual(batch.state["item"], 3)
                self.assertEqual(row["findings"]["status"], expected)
                self.assertEqual(run.read_findings(self.home, reviewed), text if size == 32768 else text[:-1])
                self.path.unlink()

    def test_replaced_directory_cannot_supply_or_receive_findings(self):
        self.send("x" * 2100)
        reviewed = self.record.read_bytes()
        original = self.home.lstat()
        self.home.rename(self.home.with_name("old"))
        self.home.mkdir(mode=0o700)
        self.record.write_bytes(reviewed)
        self.path.write_text("x" * 2100)
        with self.assertRaises(ValueError):
            run.read_findings(self.home, reviewed)
        self.path.unlink()
        row = json.loads(reviewed)
        self.assertEqual(run._save_findings(self.home, original, row, "x" * 2100), {"status": "unavailable"})
        self.assertFalse(self.path.exists())

    def test_partial_write_preserves_outcome_and_never_supplies_evidence(self):
        fdopen = os.fdopen

        def partial(fd, mode, *args, **kwargs):
            if mode != "wb":
                return fdopen(fd, mode, *args, **kwargs)
            with fdopen(fd, mode) as stream:
                stream.write(b"partial")
            raise OSError("interrupted write")

        with patch.object(run.os, "fdopen", side_effect=partial):
            batch, error, _ = self.send("x" * 2100)
        self.assertIsNone(error)
        self.assertEqual(batch.state["findings"], {"status": "unavailable"})
        self.assertEqual(self.path.read_bytes(), b"partial")
        with self.assertRaises(ValueError):
            run.read_findings(self.home, self.record.read_bytes())

    def test_no_findings_leak_into_repair_after_failed_check(self):
        args = self.batch_args(check=["check"], repairs=2)
        with patch.object(run, "identity", return_value=("head", "branch")):
            batch = run.Batch(args, self.home)
        texts = ["long " * 500 + tail for tail in ("first", "second")]
        results = [completion(structured_result=dict(status="ready", summary=text)) for text in texts]
        with (
            patch.object(batch, "supervise", side_effect=[(0, r) for r in [*results, completion()]]),
            patch.object(batch, "checks", side_effect=["failure", "failure", None]),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(batch.run(["investigate"]), 0)
        for attempt, text in enumerate(texts, 1):
            reviewed = (self.home / f"pass-1-{attempt}.json").read_bytes()
            self.assertEqual(run.read_findings(self.home, reviewed), text)
        self.assertNotIn("findings", json.loads((self.home / "pass-1-3.json").read_bytes()))
        self.assertNotIn("findings", batch.state)
        self.assertNotIn(texts[0], (self.home / "assignment-1-2.md").read_text())

    def test_no_overwrite_or_policy_bypass(self):
        target = self.home / "protected"
        target.write_text("existing")
        self.path.symlink_to(target)
        batch, error, _ = self.send("data " * 510)
        self.assertIsNone(error)
        self.assertEqual(batch.state["findings"], {"status": "unavailable"})
        self.assertEqual(target.read_text(), "existing")
        self.assertTrue(self.path.is_symlink())
        self.path.unlink()
        self.path.write_text("partial")
        batch, error, _ = self.send("data " * 510, status="blocked")
        self.assertEqual(str(error), "developer blocked")
        self.assertEqual(batch.state["findings"], {"status": "unavailable"})
        self.assertEqual(self.path.read_text(), "partial")
        with self.assertRaises(ValueError):
            run.read_findings(self.home, self.record.read_bytes())

    def test_no_new_record_for_short_development_or_invalid_completions(self):
        for text, args, status, expected in (
            ("a" * 2000, {}, "ready", None),
            ("data " * 500, {"investigate": False, "kind": "correction"}, "ready", None),
            ("data " * 500, {"investigate": False, "inspect_first": True}, "ready", "unverified"),
            ("data " * 500, {}, "bad", "incomplete structured"),
            ("Permission blocked: edit " + "data " * 500, {}, "blocked", "native access"),
        ):
            with self.subTest(status=status, args=args):
                batch, error, _ = self.send(text, status=status, **args)
                if expected:
                    self.assertIn(expected, str(error))
                else:
                    self.assertIsNone(error)
                self.assertNotIn("findings", batch.state)
                self.assertFalse(self.path.exists())
        self.assertEqual(batch.state["failure_category"], "permission")
        interrupted = completion(
            terminal_reason="cancelled", structured_result=dict(status="ready", summary="x" * 2100)
        )
        _, error, _ = self.run_batch(self.worker([self.line(interrupted)]), self.batch_args())
        self.assertIn("cancelled", str(error))
        self.assertFalse(self.path.exists())


class NativeRetryTest(StreamFixture):
    def test_work_can_continue_after_compression_or_backoff_and_stream_restarts(self):
        # Both native paths can precede an interrupted stream and multiple restarts.
        thinking = dict(type="assistant", message=dict(content=[dict(type="thinking", thinking="work")]))
        for notice in (
            dict(type="system", subtype="chat_compressed", data=dict(triggerReason="repetitive_tool_calls")),
            retry(attempt=1, maxRetries=10, delayMs=1),
        ):
            with self.subTest(notice=notice):
                events = [
                    notice,
                    retry(),
                    thinking,
                    retry(),
                    thinking,
                    retry(),
                    retry(),
                    thinking,
                    retry(),
                    edit_request(),
                    completion(),
                ]
                worker = self.worker(list(map(self.line, events)))
                batch, error, out = self.run_batch(worker, self.batch_args(investigate=False))
                self.assertIsNone(error)
                self.assertEqual(batch.state["attempt"], 1)
                self.assertEqual(batch.state["tool_requests"], {"edit": 1})
                self.assertEqual(batch.state["summary_source"], "qwen")
                self.assertEqual(json.loads(out.getvalue().splitlines()[-1])["event"], "review")


class MalformedEventTest(StreamFixture):
    """Malformed worker events must never crash a guard or fabricate evidence."""

    def setUp(self):
        super().setUp()
        self.state = dict(session=self.session, model="local")

    def corrupt(self, event):
        return dict(type="stream_event", session_id=self.session, event=event)

    def test_guards_survive_corrupt_events(self):
        guard = run.RepetitionGuard(self.state)
        events = [
            "corrupt",
            ["corrupt"],
            7,
            True,
            None,
            {},
            {"type": "other"},
            {"type": "content_block_delta"},
            {"type": "content_block_delta", "content_block": "corrupt"},
            {"type": "content_block_delta", "delta": "corrupt"},
            {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "x"}},
        ]
        for event in events:
            self.assertFalse(guard.observe(self.corrupt(event)))
        for msg in [
            dict(type="assistant", session_id=self.session, message="corrupt"),
            dict(
                type="assistant", session_id=self.session, message={"content": [{"type": "text", "text": 5}]}
            ),
        ]:
            self.assertFalse(guard.observe(msg))
        self.assertNotIn("repetitive_generation", self.state)

    def test_noise_tolerated_incomplete_messages_refused(self):
        lines = [
            self.line(init("local")),
            "keepalive\n",
            "not json\n",
            "[1, 2, 3]\n",
            self.line(self.corrupt("corrupt")),
            self.line(self.corrupt(["corrupt"])),
            self.line(completion()),
        ]
        _, exc, _ = self.run_batch(
            self.worker([*lines, self.line(dict(type="assistant", message={"content": "corrupt"}))]),
            self.batch_args(),
        )
        self.assertIsInstance(exc, run.Stop)
        lines = [
            *lines[:-1],
            self.line(edit_request("write_file")),
            self.line(completion(num_turns=2, usage=dict(total_tokens=42))),
        ]
        batch, exc, out = self.run_batch(self.worker(lines), self.batch_args())
        self.assertIsNone(exc)
        event = json.loads(out.getvalue().splitlines()[-1])
        self.assertEqual((event["event"], event["qa_evidence"]), ("review", "none"))
        self.assertEqual(batch.state["summary"], "done")
        self.assertEqual((batch.state["turns"], batch.state["tokens"]), (2, 42))


class NativePermissionsTest(StreamFixture):
    def test_unavailability_requires_a_matching_failed_call_and_leading_diagnostic(self):
        text = (
            'Tool "list_directory" is a built-in tool that is disabled by default because '
            "glob covers directory listing in most cases. Enable it with the "
            "tools.listDirectory.enabled setting. Use glob instead."
        )
        for name, prefix, failed, alert in (
            ("list_directory", " ", True, True),
            ("list_directory", "", False, False),
            ("list_directory", "quoted output", True, False),
            ("read_file", "", True, False),
        ):
            with self.subTest(name=name, prefix=prefix, failed=failed):
                use = edit_request(name)
                use["message"]["content"][0]["id"] = "w"
                blocks = [dict(type="text", text=t) for t in (prefix, text)]
                result = dict(type="tool_result", tool_use_id="w", is_error=failed, content=blocks)
                answer = dict(type="user", message=dict(content=[result]))
                lines = [self.line(dict(m, parent_tool_use_id="p")) for m in (use, answer)]
                lines.append(self.line(completion()))
                batch, error, out = self.run_batch(self.worker(lines), self.batch_args())
                self.assertEqual(error is not None, alert)
                self.assertEqual(out.getvalue().count('"event": "permission"'), int(alert))
                if alert:
                    self.assertEqual(
                        batch.state["permission_issue"], dict(tool=name, reason="tool unavailable")
                    )
                    self.assertNotIn("tools.listDirectory", out.getvalue())

    def test_registry_failure_needs_matching_native_request(self):
        template = 'Tool "{}" not found in registry. Tools must use the exact names that are registered.'
        message = template.format("edit")
        for name, tid, failed, text, alert in (
            ("edit", "e", True, message, True),
            ("edit", "e", True, message + ' Did you mean "structured_output"?', True),
            ("edit", "e", True, message + ' Did you mean one of: "glob", "read_file"?', True),
            ("edit", "e", True, message + ' Did you mean "glob"? quoted output', False),
            ("run_shell_command", "e", True, template.format("run_shell_command"), True),
            ("run_shell_command", "e", True, message, False),
            ("edit", "other", True, message, False),
            ("edit", "e", False, message, False),
            ("edit", "e", True, "HTTP 404: " + message, False),
            ("edit", "e", True, "no matching text", False),
            ("edit", "e", True, "quoted: " + message, False),
            ("typo", "e", True, template.format("typo"), False),
        ):
            with self.subTest(name=name, tid=tid, text=text):
                use = edit_request(name)
                use["message"]["content"][0]["id"] = "e"
                block = dict(type="tool_result", tool_use_id=tid, is_error=failed, content=text)
                answer = dict(type="user", message=dict(content=[block]))
                lines = list(map(self.line, [use, answer, completion()]))
                batch, error, _ = self.run_batch(self.worker(lines), self.batch_args())
                self.assertEqual(error is not None, alert)
                self.assertEqual("permission_issue" in batch.state, alert)

    def test_plan_mode_refusals_require_a_failed_shell_request(self):
        blocked = (
            "Plan mode blocked this shell command because it was classified as state-modifying. "
            "Do not retry it through wrappers or obfuscation; continue read-only investigation "
            "and include the action in the plan."
        )
        ask = (
            "Plan mode could not determine whether this shell command is read-only, "
            "and no approval surface is available. The command was not run; Plan mode remains active."
        )
        stale = (
            "Plan-mode shell approval is no longer valid because the mode, permission policy, "
            "or exact invocation changed. Submit a new tool call."
        )
        shell = "run_shell_command"
        for name, tid, failed, content, reason in (
            (shell, "e", True, blocked, "blocked by client plan mode"),
            (shell, "e", True, ask, "needs confirmation"),
            (shell, "e", True, stale, "needs confirmation"),
            (shell, "other", True, blocked, None),
            ("edit", "e", True, ask, None),
            (shell, "e", False, blocked, None),
            (shell, "e", True, "quoted: " + ask, None),
        ):
            with self.subTest(name=name, tid=tid, failed=failed, content=content):
                use = edit_request(name)
                use["message"]["content"][0]["id"] = "e"
                result = dict(type="tool_result", tool_use_id=tid, is_error=failed, content=content)
                answer = dict(type="user", message=dict(content=[result]))
                lines = list(map(self.line, [use, answer, completion()]))
                batch, error, out = self.run_batch(self.worker(lines), self.batch_args())
                self.assertEqual(error is not None, reason is not None)
                self.assertEqual(
                    batch.state.get("permission_issue"), reason and dict(tool=shell, reason=reason)
                )
                self.assertNotIn(content, out.getvalue())

    def test_refusal_survives_malformed_or_conflicting_requests(self):
        edit = dict(type="tool_use", id="e", name="edit", input={})
        bad = dict(edit, id="report", name="structured_output", input=None)
        registry = 'Tool "edit" not found in registry. Tools must use the exact names that are registered.'
        denied = 'This "edit" invocation was denied by permission rules. Matching deny rule: private-rule'
        failed = dict(type="tool_result", tool_use_id="e", is_error=True, content=registry)
        terminal = completion(permission_denials=[dict(tool_name="edit", tool_use_id="e")])

        def use(*blocks, **kw):
            return dict(type="assistant", message=dict(content=blocks), **kw)

        def reply(**kw):
            return dict(type="user", message=dict(content=[failed | kw]))

        for records, expected in (
            ([use(edit, bad), terminal], "edit"),
            ([use(bad, edit), reply()], "edit"),
            ([use(bad, edit), completion()], None),
            ([use(edit), use(dict(edit, name="read_file")), reply()], "unknown"),
            ([use(edit), reply(is_error=False), reply()], "edit"),
            ([use(edit), use(dict(edit, name="read_file"), parent_tool_use_id="child"), reply()], "edit"),
            ([use(edit), reply(content=denied, tool_name="read_file")], "unknown"),
            ([use(edit), reply(content=denied, id="other")], "unknown"),
            ([use(dict(edit, name="run_shell_command")), reply(content=denied)], "unknown"),
            ([use(dict(edit, name="read_file")), terminal], "unknown"),
            ([use(dict(edit, name=None)), reply()], "unknown"),
            ([reply(tool_use_id=None)], "edit"),
            ([use(edit), reply(content="quoted: " + denied), completion()], None),
        ):
            with self.subTest(records=records):
                batch, error, out = self.run_batch(
                    self.worker(list(map(self.line, records))), self.batch_args()
                )
                self.assertEqual(out.getvalue().count('"event": "permission"'), int(bool(expected)))
                self.assertNotIn("private-rule", out.getvalue())
                if expected:
                    self.assertIsNotNone(error)
                    self.assertEqual(batch.state["permission_issue"]["tool"], expected)
                    self.assertNotIn('"event": "review"', out.getvalue())
                elif bad in records[0]["message"]["content"]:
                    self.assertIsNotNone(error)
                else:
                    self.assertIsNone(error)

    def test_permission_notice_without_qa_or_item(self):
        for text in (
            """Tool "edit" was not run: it needs the user's confirmation""",
            'Qwen Code requires permission to use "edit", but that permission was declined.',
            '"edit" is not listed in the active core tools allowlist',
            'Qwen Code could not ask the user to confirm "edit" in non-interactive mode',
            "Qwen Code requires permission to use edit, but that permission was declined.",
            '[tool_call bridge refused] This "edit" invocation was denied by permission rules.',
            'Tool blocked by plan mode: "edit" is not a read-only tool.',
        ):
            result = dict(type="tool_result", is_error=True, content=[dict(type="text", text=text)])
            lines = [self.line(dict(type="user", message=dict(content=[result])))]
            batch, error, out = self.run_batch(self.worker(lines), self.batch_args(investigate=True))
            self.assertIsNotNone(error)
            self.assertEqual(batch.state["permission_issue"]["tool"], "edit")
            self.assertIn('"event": "permission"', out.getvalue())

    def test_explicit_tool_policy_and_call_surface_refusals(self):
        for name, diagnostic, expected, reason in (
            (
                "read_file",
                'Tool "read_file" is unavailable on this CodeModeOnly call surface.',
                "read_file",
                "tool unavailable",
            ),
            (
                "tool_call",
                """Tool "read_file" is not permitted by this agent's tool policy (execution allowlist or disallowedTools blocklist).""",
                "unknown",
                "access denied",
            ),
        ):
            call = dict(type="tool_use", id="t", name=name)
            for failed in (True, False):
                result = dict(type="tool_result", tool_use_id="t", is_error=failed, content=diagnostic)
                lines = [
                    self.line(dict(type=role, message=dict(content=[block])))
                    for role, block in (("assistant", call), ("user", result))
                ]
                lines.append(self.line(completion()))
                batch, error, out = self.run_batch(self.worker(lines), self.batch_args())
                self.assertEqual(error is not None, failed)
                self.assertEqual(
                    batch.state.get("permission_issue"),
                    dict(tool=expected, reason=reason) if failed else None,
                )
                self.assertEqual(out.getvalue().count('"event": "permission"'), int(failed))

    def test_permission_notice_from_native_metadata_or_worker(self):
        denied = dict(tool_name="write_file", tool_input={"file_path": str(self.home / "hidden")})
        for denials, tool in (([denied], "write_file"), ([], "unknown")):
            done = completion(permission_denials=denials)
            done["structured_result"] = dict(status="blocked", summary="Permission blocked: unknown")
            batch, error, out = self.run_batch(self.worker([self.line(done)]), self.batch_args())
            self.assertIsNotNone(error)
            self.assertEqual(batch.state["permission_issue"]["tool"], tool)
            self.assertNotIn("hidden", out.getvalue())

    def test_refusal_stops_before_later_edit_or_ready(self):
        refused = dict(
            type="tool_result",
            is_error=True,
            content='This "edit" invocation was denied by permission rules. Matching deny rule: private-rule',
        )
        event = dict(type="user", message=dict(content=[refused]))
        for first in (event, dict(event, parent_tool_use_id="child")):
            lines = [self.line(first), self.line(edit_request()), self.line(completion())]
            batch, error, out = self.run_batch(self.worker(lines), self.batch_args(investigate=True))
            self.assertIsNotNone(error)
            self.assertEqual(batch.state["permission_issue"]["tool"], "edit")
            self.assertEqual(batch.state["checks_passed"], 0)
            self.assertEqual(batch.state["tool_requests"], {})
            self.assertEqual(batch.state["repairs"], 0)
            self.assertNotIn("private-rule", out.getvalue())

    def test_hook_denial_precedes_further_requests_and_terminal_metadata(self):
        denial = 'Permission denied by hook for "edit"'
        late = 'A PreToolUse hook was registered after "edit" was checked, so the call was not run. Call the tool again.'
        for failed, text, stop in (
            (True, denial, True),
            (True, late, True),
            (False, late, False),
            (False, denial, False),
            (True, "log " + denial, False),
        ):
            result = dict(type="tool_result", tool_use_id="a", is_error=failed, content=text)
            request = edit_request()
            request["message"]["content"][0]["id"] = "a"
            done = completion(permission_denials=[dict(tool_name="edit", tool_use_id="a")] if stop else [])
            lines = [
                self.line(request),
                self.line(dict(type="user", message=dict(content=[result]))),
                self.line(edit_request("structured_output")),
                self.line(done),
            ]
            batch, exc, _ = self.run_batch(self.worker(lines), self.batch_args())
            self.assertEqual(exc is not None, stop)
            self.assertEqual("structured_output" in batch.state["tool_requests"], not stop)
            if stop:
                self.assertEqual(batch.state["permission_issue"], dict(tool="edit", reason="access denied"))

    def test_worker_fallback_reports_tool_without_private_arguments(self):
        summary = "Permission blocked: edit (private-target)"
        done = completion(structured_result=dict(status="blocked", summary=summary))
        batch, error, out = self.run_batch(self.worker([self.line(done)]), self.batch_args())
        self.assertIsNotNone(error)
        self.assertEqual(batch.state["permission_issue"]["tool"], "edit")
        self.assertNotIn("private-target", out.getvalue())
        self.assertNotIn("worker_status", batch.state)
        self.assertEqual(json.loads((self.home / "pass-1-1.json").read_text())["outcome"], "interrupted")

    def test_ready_can_describe_a_permission_regression(self):
        done = completion(
            structured_result=dict(
                status="ready", summary="Permission blocked for malformed requests in new test."
            )
        )
        batch, error, _ = self.run_batch(self.worker([self.line(done)]), self.batch_args())
        self.assertIsNone(error)
        self.assertNotIn("permission_issue", batch.state)

    def test_ready_cannot_override_permission_fallbacks(self):
        for done in (
            completion(permission_denials=[{"tool_name": "write_file"}]),
            completion(
                permission_denials=[{"tool_name": "edit"}],
                structured_result=dict(status="ready", summary="Permission blocked: edit"),
            ),
        ):
            batch, error, out = self.run_batch(self.worker([self.line(done)]), self.batch_args())
            self.assertIsNotNone(error)
            self.assertIn("permission_issue", batch.state)
            self.assertNotIn('"event": "review"', out.getvalue())

    def test_ordinary_failures_and_quoted_refusals_are_not_permission_events(self):
        for failed, text in (
            (True, "make: Permission denied in fixture"),
            (False, 'This "edit" invocation was denied by permission rules.'),
        ):
            result = dict(type="tool_result", is_error=failed, content=text)
            lines = [self.line(dict(type="user", message=dict(content=[result]))), self.line(completion())]
            batch, error, _ = self.run_batch(self.worker(lines), self.batch_args())
            self.assertIsNone(error)
            self.assertNotIn("permission_issue", batch.state)


class CompletionDefectTest(StreamFixture):
    """A malformed completion never reaches review."""

    def refuse(self, lines, reason):
        batch, exc, out = self.run_batch(self.worker(lines), self.batch_args())
        self.assertIsInstance(exc, run.Stop)
        self.assertIn(reason, str(exc))
        self.assertNotIn('"event": "review"', out.getvalue())
        self.assertEqual(batch.state["checks_passed"], 0)
        self.assertFalse(batch.state.get("qa_passed"))

    def test_only_main_session_can_supply_completion(self):
        use = dict(
            type="assistant",
            message={
                "content": [
                    dict(type="tool_use", name="run_shell_command", id="q", input=dict(command="make qa"))
                ]
            },
        )
        answer = dict(
            type="user",
            message={
                "content": [dict(type="tool_result", tool_use_id="q", is_error=False, content="./check")]
            },
        )
        complete = [init("local"), use, answer, completion()]
        for index in range(4):
            for change in (
                {},
                {"session_id": "other"},
                {"parent_tool_use_id": "child", "session_id": "other"},
            ):
                if index in (1, 2) and "parent_tool_use_id" in change:
                    # Valid child tool activity is separate from main-session completion.
                    continue
                lines = list(map(self.line, complete))
                lines[index] = json.dumps(dict(complete[index], **change))
                _, exc, out = self.run_batch(self.worker(lines), self.batch_args(investigate=False))
                self.assertIsNotNone(exc)
                self.assertNotIn('"event": "review"', out.getvalue())
        self.refuse(
            [self.line(init("local")), self.line(completion()), '{"type":"result","is_error":'], "ambiguous"
        )

    def test_additional_native_tool_is_observed(self):
        info = init("local")
        request = self.line(edit_request("prune_tool_result"))
        lines = [self.line(info), request, self.line(completion())]
        batch, error, _ = self.run_batch(self.worker(lines), self.batch_args())
        self.assertIsNone(error)
        self.assertEqual(batch.state["tool_requests"], {"prune_tool_result": 1})

    def test_incomplete_tool_blocks_are_not_noise(self):
        for block in (
            {"id": "e", "name": "edit", "input": {}},
            {"type": "", "id": "e", "name": "write_file"},
            {"type": "unknown", "id": "e", "name": "edit", "input": {}},
            {"tool_use_id": "e", "is_error": False, "content": "ok"},
        ):
            kind = "user" if "tool_use_id" in block else "assistant"
            line = self.line(dict(type=kind, message=dict(content=[block])))
            self.refuse([line, self.line(completion())], "ambiguous")
        valid = [
            {"type": "text", "text": "edit tool_use_id input"},
            {"type": "thinking", "thinking": "inspect edits"},
            {"type": "metadata", "name": "trace", "id": "m"},
            {"type": "metadata", "tool_use_id": "w", "elapsed": 3},
        ]
        lines = [self.line(dict(type="assistant", message=dict(content=valid))), self.line(completion())]
        _, error, _ = self.run_batch(self.worker(lines), self.batch_args())
        self.assertIsNone(error)

    def test_tool_slots_and_partial_starts(self):
        # Native partial starts precede the complete message. Only the
        # latter supplies arguments. Forwarded text and tool data are opaque.
        edit = dict(type="tool_use", id="w", name="edit", input=dict(file_path="x"))
        shell = dict(type="tool_use", id="q", name="run_shell_command", input=dict(command="make qa"))

        def use(block, **outer):
            return dict(
                type="assistant", message=dict(role="assistant", type="message", content=[block]), **outer
            )

        def start(block):
            event = dict(type="content_block_start", index=0, content_block=dict(block, input={}))
            return dict(type="stream_event", event=event)

        def close(tid, **outer):
            result = dict(type="tool_result", tool_use_id=tid, is_error=False, content="ok")
            return dict(type="user", message=dict(role="user", content=[result]), **outer)

        def check(records, accepted=False):
            lines = [json.dumps({"session_id": self.session, **m}) + "\n" for m in [*records, completion()]]
            batch, exc, out = self.run_batch(self.worker(lines), self.batch_args(investigate=False))
            self.assertNotIn("permission_issue", batch.state)
            if accepted:
                self.assertIsNone(exc)
                self.assertEqual(batch.state["qa_evidence"], "none")
            else:
                self.assertIsNotNone(exc)
                self.assertNotIn('"event": "review"', out.getvalue())

        qa = [use(shell), close("q")]
        text = dict(type="text", text=json.dumps(edit))
        metadata = dict(type="metadata", id="m", name="trace")
        for parent in (None, "p"):
            for block in (
                dict(edit, type=None),
                dict(edit, type="other"),
                dict(edit, name="edit\t"),
                dict(edit, name=" "),
                dict(edit, name=None),
                dict(edit, input=None),
                dict(type="other", name="edit", id="w"),
            ):
                record = use(block, parent_tool_use_id=parent)
                record["message"]["content"] = [text, block, metadata]
                with self.subTest(block=block, parent=parent):
                    check([*qa, record, close("w", parent_tool_use_id=parent)])
                    check([record, close("w", parent_tool_use_id=parent), *qa])
        for record in (
            edit,
            dict(use(edit), type=None),
            dict(use(edit), type="status"),
            dict(use(edit), message=dict(role="user", content=[edit])),
            dict(use(edit), message=dict(content=edit)),
            dict(start(edit), type="other"),
            dict(start(edit), event=dict(content_block=edit)),
            dict(start(edit), event=dict(type="content_block_start", content_block=[edit])),
            dict(type="assistant", message=dict(content=[dict(edit, id="")])),
        ):
            with self.subTest(record=record):
                check([*qa, record])
        # Neither partial starts nor overlapping calls certify or invalidate a report.
        check([start(edit), *qa, use(edit), close("w")], accepted=True)
        check([use(edit), start(shell), close("w"), *qa], accepted=True)
        check([use(shell), start(edit), close("q"), use(edit), close("w")], accepted=True)
        check([use(shell), close("q", session_id="foreign")])
        for records, index, slot in (
            ([start(shell), *qa], 0, "event"),
            ([use(shell), close("q")], 0, "message"),
            ([use(shell), close("q")], 1, "message"),
        ):
            records[index][slot]["session_id"] = "other"
            check(records)
        check([use(edit), use(dict(edit, id="b")), close("b"), close("w"), *qa], accepted=True)
        check([start(edit), use(edit), close("w"), start(shell), *qa], accepted=True)
        check(
            [
                *qa,
                dict(type="user", message=dict(role="user", content=[text])),
                use(dict(metadata, name="edit")),
                dict(type="status", data=use(edit)),
                use(dict(edit, name="read_file", input=edit)),
                dict(type="stream_event", event=dict(type="tool_progress", content=edit)),
            ],
            accepted=True,
        )

    def test_structured_output_must_be_alone_in_a_complete_main_tool_turn(self):
        report = dict(type="tool_use", id="r", name="structured_output", input={})
        edit = dict(type="tool_use", id="e", name="edit", input={"text": "structured_output"})
        shell = dict(type="tool_use", id="s", name="run_shell_command", input={"command": "echo Skipped"})
        text = dict(type="text", text=json.dumps([report, edit]))

        def turn(*blocks, **fields):
            return self.line(dict(type="assistant", message=dict(content=blocks), **fields))

        for actions in ([edit, report], [report, shell], [edit, text, report, shell]):
            # Even an invalid first report followed by a separate retry cannot undo a skipped call.
            self.refuse([turn(*actions), turn(report), self.line(completion())], "separate turn")
        lines = [
            self.line(
                dict(type="stream_event", event=dict(type="content_block_start", content_block=report))
            ),
            turn(edit, text, shell),
            turn(edit, report, parent_tool_use_id="child"),
            turn(text, report),
            self.line(completion()),
        ]
        batch, exc, _ = self.run_batch(self.worker(lines), self.batch_args())
        self.assertIsNone(exc)
        self.assertEqual(
            batch.state["tool_requests"], {"edit": 1, "structured_output": 1, "run_shell_command": 1}
        )

    def test_split_native_turn_and_boundaries(self):
        def stream(kind):
            return self.line(dict(type="stream_event", event=dict(type=kind)))

        start, end = stream("message_start"), stream("message_stop")
        edit = self.line(edit_request())
        report = self.line(edit_request("structured_output"))
        text = self.line(dict(type="assistant", message=dict(content=[dict(type="text", text="more")])))
        child = self.line(
            dict(type="stream_event", parent_tool_use_id="child", event=dict(type="message_stop"))
        )
        done = self.line(completion())
        for first, last in ((edit, report), (report, edit), (report, report)):
            self.refuse([start, first, text, child, last, end, done], "separate turn")
        for between in ([end, start], [self.line(retry()), start]):
            lines = [start, edit, *between, report, end, done]
            _, exc, _ = self.run_batch(self.worker(lines), self.batch_args())
            self.assertIsNone(exc)

    def test_ambiguous_completion_records(self):
        first = self.line(init("local"))
        self.refuse(
            [first, '{"type":"result","type":"duplicate"}', self.line(completion())], "duplicate object key"
        )
        self.refuse([first, self.line(completion()), self.line(completion())], "ambiguous completion")
        self.refuse([first, self.line(completion()), self.line(edit_request())], "ambiguous completion")

    def test_incomplete_blank_or_invalid_report(self):
        first = self.line(init("local"))
        for summary in (None, 42, "", "  ", "\u00a0\t\n"):
            with self.subTest(summary=summary):
                report = {} if summary is None else dict(status="ready", summary=summary)
                self.refuse(
                    [first, self.line(completion(structured_result=report))], "incomplete structured report"
                )

    def test_invalid_usage_and_turns(self):
        first = self.line(init("local"))
        for extra, reason in [
            (dict(usage="42"), "invalid completion usage"),
            (dict(usage=[]), "invalid completion usage"),
            (dict(usage=dict(total_tokens="42")), "invalid completion usage"),
            (dict(usage=dict(total_tokens=True)), "invalid completion usage"),
            (dict(usage=dict(total_tokens=0)), "invalid completion usage"),
            (dict(usage=dict(total_tokens=-1)), "invalid completion usage"),
            (dict(num_turns="2"), "invalid completion turn count"),
            (dict(num_turns=0), "invalid completion turn count"),
        ]:
            with self.subTest(extra=extra):
                self.refuse([first, self.line(completion(**extra))], reason)


class RepetitionStreamTest(unittest.TestCase):
    """Long legitimate streams with resets never trip; exact boundaries still do."""

    def setUp(self):
        self.session = str(uuid.uuid4())
        self.state = dict(session=self.session, model="local")
        self.guard = run.RepetitionGuard(self.state)

    def delta(self, text, index=0):
        return self.guard.observe(
            dict(
                type="stream_event",
                session_id=self.session,
                event=dict(
                    type="content_block_delta", index=index, delta=dict(type="thinking_delta", thinking=text)
                ),
            )
        )

    def barrier(self, msg):
        self.guard.observe(dict(msg, session_id=self.session))

    def test_long_legitimate_stream_never_trips(self):
        punctuation = string.punctuation
        text = "".join(punctuation[i % len(punctuation)] for i in range(2050))
        self.assertFalse(self.delta(text))
        self.assertFalse(self.delta(text, index=1))
        for number, msg in enumerate(
            (
                dict(type="assistant", message=dict(content=[dict(type="text", text="ok")])),
                dict(type="stream_event", event=dict(type="message_stop")),
                dict(
                    type="stream_event",
                    event=dict(type="content_block_start", content_block=dict(type="thinking")),
                ),
                dict(type="result", subtype="success"),
            )
        ):
            # A distinct block index restarts the count, so each 2047-char burst
            # and its post-barrier tail stay below the limit.
            self.assertFalse(self.delta("." * 2047, index=number))
            self.barrier(msg)
            self.assertFalse(self.delta("." * 10, index=number + 50))
        self.assertNotIn("repetitive_generation", self.state)

    def test_exact_limit_still_trips_after_resets(self):
        self.assertFalse(self.delta("." * 2047))
        self.barrier(dict(type="result", subtype="success"))
        self.assertFalse(self.delta("." * 1000))
        self.assertTrue(self.delta("." * 1048))
        self.assertEqual(self.state["repeated_characters"], 2048)
        self.assertEqual(self.state["repetitive_generation"], 1)


if __name__ == "__main__":
    unittest.main()
