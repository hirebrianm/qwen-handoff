"""Offline supervisor regressions. No Qwen client, model, shared home or network."""

import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from contextlib import redirect_stdout
from itertools import product
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import run
from retry_guard import RetryGuard, metrics, session_file


def retry(**kw):
    data = dict(reason="retry", discardedToolCalls=0, preserveText=False)
    data.update(kw)
    return dict(type="system", subtype="retry", uuid=str(uuid.uuid4()), data=data)


def thinking():
    return dict(type="assistant", message={"content": [{"type": "thinking", "thinking": "x"}]})


class GuardFixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        home = patch.object(Path, "home", return_value=self.home)
        home.start()
        self.addCleanup(home.stop)
        self.session = str(uuid.uuid4())
        self.state = dict(session=self.session, model="local")
        self.guard = RetryGuard(self.state)
        env = patch.dict(os.environ, HOME=str(self.home))
        env.start()
        self.addCleanup(env.stop)
        directory = session_file(self.session, "jsonl").parent
        directory.mkdir(parents=True)
        self.file = directory / (self.session + ".telemetry.json")

    def write(self, *events):
        with self.file.open("a") as f:
            for event in events:
                print(json.dumps(dict(sessionId=self.session, systemPayload=dict(uiEvent=event))), file=f)

    def record(self, key, **kw):
        request = dict(
            executionId=key,
            outcome="success",
            phase="ended",
            model=self.state["model"],
            promptId="p",
            **{"event.name": "request_lifecycle"},
        )
        response = dict(
            execution_id=key,
            prompt_id="p",
            status_code=200,
            model=self.state["model"],
            duration_ms=120000,
            output_token_count=9,
            thoughts_token_count=9,
            input_token_count=1000,
            **{"event.name": "qwen-code.api_response", "event.timestamp": "2000-01-01T00:00:00.000Z"},
        )
        response.update(kw)
        self.write(request, response)

    def send(self, msg):
        self.guard.observe(dict(session_id=self.session, **msg))
        return self.guard.confirmed()

    def attempt(self, key, **kw):
        self.record(key, **kw)
        self.assertFalse(self.send(thinking()))
        return self.send(retry())


class GuardTest(GuardFixture):
    def native_guard(self, guard):
        self.file.write_text("")
        self.state = dict(session=self.session, model="local")
        self.guard = guard(self.state) if guard is RetryGuard else guard(self.state, 9, "local")

    def tool_result(self, key, failed=False):
        block = dict(type="tool_result", tool_use_id=key, is_error=failed)
        self.send(dict(type="user", message=dict(role="user", content=[block])))

    def test_delayed_tool_requires_distinct_matching_main_calls(self):
        first = {"event.name": "qwen-code.tool_call", "call_id": "first"}
        second = dict(first, call_id="second")
        for guard, extra in product(
            (RetryGuard, run.OutputLimitGuard),
            (
                first,
                dict(first, call_id="other"),
                dict(second, parent_call_id="first"),
                dict(first, call_id=""),
            ),
        ):
            with self.subTest(guard=guard, extra=extra):
                self.native_guard(guard)
                self.write(first, extra)
                self.tool_result("first")
                for key in ("a", "b"):
                    self.record(key)
                    self.send(thinking())
                    self.send(retry(preserveText=True))
                self.tool_result("second")
                for _ in range(2):
                    self.send(thinking())
                    self.assertFalse(self.send(retry()))
                self.write(second)
                self.record("c")
                self.record("d")
                with patch("retry_guard.time.monotonic", return_value=time.monotonic() + 1):
                    self.assertTrue(self.guard.confirmed())

    def test_fresh_pair_after_discarded_calls_or_transport_error(self):
        for guard, discard in product((RetryGuard, run.OutputLimitGuard), (False, True)):
            with self.subTest(guard=guard, discard=discard):
                self.native_guard(guard)
                self.write({"event.name": "qwen-code.tool_call", "call_id": "real"})
                self.tool_result("real")
                self.record("preserved")
                if discard:
                    for key in ("x", "y"):
                        self.tool_result(key, failed=True)
                    self.send(retry(preserveText=True, discardedToolCalls=2))
                else:
                    self.send(retry(preserveText=True))
                    self.write({"event.name": "qwen-code.api_error"})
                    self.send(retry(attempt=1))
                self.assertFalse(self.attempt("one"))
                self.assertTrue(self.attempt("two"))

    def failed_request(self, key, outcome="error", status=None, *, internal=False, reason=None):
        base = {"event.name": "request_lifecycle", "executionId": key, "model": "local", "promptId": "p"}
        self.write(dict(base, phase="started"))
        end = dict(base, phase="ended", outcome=outcome)
        if outcome != "error":
            self.write(end)
            return
        error = {
            "event.name": "qwen-code.api_error",
            "execution_id": key,
            "prompt_id": "p",
            "model": "local",
        }
        if status is not None:
            error["status_code"] = status
        if reason is not None:
            error["failure_reason"] = reason
        if internal:
            self.write(error, end)
        else:
            self.write(end, error)

    def test_internal_backoff_breaks_streak_without_consuming_retries(self):
        for guard, late in product((RetryGuard, run.OutputLimitGuard), (False, True)):
            with self.subTest(guard=guard, late=late):
                self.native_guard(guard)
                self.assertFalse(self.attempt("prior"))
                self.failed_request("silent1", status=503, internal=True)
                self.failed_request("silent2", status=503, internal=True)
                self.assertFalse(self.attempt("one"))
                self.assertFalse(self.send(thinking()))
                if late:
                    self.assertFalse(self.send(retry()))
                    self.record("two")
                    with patch("retry_guard.time.monotonic", return_value=time.monotonic() + 1):
                        self.assertTrue(self.guard.confirmed())
                else:
                    self.record("two")
                    self.assertTrue(self.send(retry()))

    def test_silent_and_announced_rate_limits_before_fresh_pair(self):
        for guard, internal, late in product(
            (RetryGuard, run.OutputLimitGuard), (False, True), (False, True)
        ):
            with self.subTest(guard=guard, internal=internal, late=late):
                self.native_guard(guard)
                for key in ("silent1", "silent2"):
                    self.failed_request(key, status=429, internal=True)
                # Either a stream was rate limited or internal backoff ran out.
                self.failed_request("limited", status=429, internal=internal)
                self.send(retry(attempt=1))
                self.send(retry())
                if internal:
                    self.failed_request("reset", reason="network_error")
                    self.assertFalse(self.send(retry()))
                if not late:
                    self.record("one")
                    self.record("two")
                for i in range(2):
                    self.assertFalse(self.send(thinking()))
                    self.assertEqual(self.send(retry()), i == 1 and not late)
                if late:
                    self.record("one")
                    self.record("two")
                    with patch("retry_guard.time.monotonic", return_value=time.monotonic() + 1):
                        self.assertTrue(self.guard.confirmed())

    def test_backoff_cannot_hide_an_interruption_or_borrow_future_output(self):
        for guard, outcome in product((RetryGuard, run.OutputLimitGuard), ("error", "interrupted")):
            with self.subTest(guard=guard, outcome=outcome):
                self.native_guard(guard)
                self.failed_request("exhausted", status=429, internal=True)
                self.send(retry(attempt=1))
                self.send(retry())
                self.failed_request("busy", status=503, reason="service_unavailable")
                self.send(retry(attempt=2))
                self.send(retry())
                self.failed_request("cut", outcome, reason="network_error")
                self.assertFalse(self.send(retry()))
                self.record("small", output_token_count=1)
                self.record("one")
                self.record("preserved")
                for _ in range(2):
                    self.send(thinking())
                    self.assertFalse(self.send(retry()))
                self.send(thinking())
                self.assertFalse(self.send(retry(preserveText=True, isContinuation=True)))
                self.assertFalse(self.attempt("fresh"))
                self.assertTrue(self.attempt("last"))

    def test_internal_failure_does_not_displace_announced_stream_failures(self):
        for guard in (RetryGuard, run.OutputLimitGuard):
            with self.subTest(guard=guard):
                self.native_guard(guard)
                self.failed_request("silent", status=503, internal=True)
                self.failed_request("rate", status=429)
                self.send(retry(attempt=1))
                self.send(retry())
                self.failed_request("stream", status=503)
                self.send(thinking())
                self.send(retry())
                self.record("small", output_token_count=1)
                self.record("one")
                self.record("future")
                for _ in range(2):
                    self.send(thinking())
                    self.assertFalse(self.send(retry()))
                self.send(thinking())
                self.assertTrue(self.send(retry()))

    def test_transport_failure_before_rate_limit_or_continuation(self):
        for guard, outcome, boundary, late in product(
            (RetryGuard, run.OutputLimitGuard),
            ("error", "interrupted"),
            ("429", "preserved", "none"),
            (True, False),
        ):
            with self.subTest(guard=guard, outcome=outcome, boundary=boundary, late=late):
                self.native_guard(guard)
                self.failed_request("cut", outcome)
                self.send(thinking())
                self.assertFalse(self.send(retry(preserveText=boundary == "preserved")))
                if boundary == "429":
                    self.failed_request("limited", status=429)
                    self.send(retry(attempt=1))
                    self.send(retry())
                if not late:
                    self.record("a", output_token_count=1)
                    self.record("b")
                    self.record("future")
                for _ in range(2):
                    self.assertFalse(self.send(thinking()))
                    self.assertFalse(self.send(retry()))
                if late:
                    self.record("a")
                    with patch("retry_guard.time.monotonic", return_value=time.monotonic() + 1):
                        self.assertFalse(self.guard.confirmed())
                    self.record("b")
                    with patch("retry_guard.time.monotonic", return_value=time.monotonic() + 2):
                        self.assertTrue(self.guard.confirmed())
                else:
                    self.send(thinking())
                    self.assertTrue(self.send(retry()))

    def test_transport_failure_breaks_the_pair_and_does_not_affect_metrics(self):
        for guard in (RetryGuard, run.OutputLimitGuard):
            with self.subTest(guard=guard):
                self.native_guard(guard)
                self.assertFalse(self.attempt("prior"))
                self.failed_request("limited", status=429)
                self.send(retry(attempt=1))
                self.send(retry())
                self.failed_request("cut", status=503)
                self.send(thinking())
                self.assertFalse(self.send(retry()))
                self.assertFalse(self.attempt("first"))
                self.assertTrue(self.attempt("second"))
                self.assertEqual(metrics(self.session, "local", 0)["api_responses"], 3)

    def test_adjacent_stream_failures_and_sparse_rate_limit(self):
        for guard, sparse in product((RetryGuard, run.OutputLimitGuard), (False, True)):
            with self.subTest(guard=guard, sparse=sparse):
                self.native_guard(guard)
                if sparse:
                    self.write({"event.name": "qwen-code.api_error", "status_code": 429})
                    self.send(retry(attempt=1))
                    self.send(retry())
                for key in ("cut", "again"):
                    self.failed_request(key)
                    self.assertFalse(self.send(retry()))
                self.assertFalse(self.attempt("a"))
                self.assertTrue(self.attempt("b"))

    def test_duplicate_or_unrelated_failed_lifecycles_do_not_shift_retries(self):
        for guard in (RetryGuard, run.OutputLimitGuard):
            with self.subTest(guard=guard):
                self.native_guard(guard)
                self.failed_request("cut")
                self.send(thinking())
                self.send(retry())
                self.failed_request("cut")
                base = {
                    "event.name": "request_lifecycle",
                    "phase": "ended",
                    "outcome": "error",
                    "model": "local",
                    "promptId": "p",
                    "executionId": "other",
                }
                self.write(
                    dict(base, subagentId="child"),
                    dict(base, model="other"),
                    dict(base, sessionId="foreign"),
                    dict(base, executionId=""),
                )
                self.assertFalse(self.attempt("a"))
                self.assertTrue(self.attempt("b"))

    def test_rate_limit_is_one_failure_in_either_order(self):
        request = {
            "event.name": "request_lifecycle",
            "executionId": "rate",
            "model": "local",
            "promptId": "p",
        }
        end = dict(request, phase="ended", outcome="error")
        error = {
            "event.name": "qwen-code.api_error",
            "execution_id": "rate",
            "model": "local",
            "prompt_id": "p",
            "status_code": 429,
        }
        for guard, pair, qualifies in product(
            (RetryGuard, run.OutputLimitGuard),
            ((error, end), (end, error), (error,), (error, error, end)),
            (True, False),
        ):
            with self.subTest(guard=guard, pair=pair, qualifies=qualifies):
                self.native_guard(guard)
                self.write(dict(request, phase="started"), *pair)
                self.send(retry(attempt=1))
                self.send(retry())
                self.record("kept", output_token_count=1 if qualifies else 9)
                self.send(thinking())
                self.send(retry(preserveText=True, isContinuation=True))
                self.assertFalse(self.attempt("a"))
                self.send(thinking())
                self.assertFalse(self.send(retry()))
                self.record("b", output_token_count=9 if qualifies else 1)
                with patch("retry_guard.time.monotonic", return_value=time.monotonic() + 1):
                    self.assertEqual(self.guard.confirmed(), qualifies)

    def test_delayed_rate_limit_duplicate_does_not_break_a_new_pair(self):
        error = {"event.name": "qwen-code.api_error", "execution_id": "rate", "status_code": 429}
        end = {
            "event.name": "request_lifecycle",
            "executionId": "rate",
            "phase": "ended",
            "outcome": "error",
            "model": "local",
            "promptId": "p",
        }
        for guard, pair in product((RetryGuard, run.OutputLimitGuard), ((error, end), (end, error))):
            with self.subTest(guard=guard, pair=pair):
                self.native_guard(guard)
                self.write(pair[0])
                self.send(retry(attempt=1))
                self.send(retry())
                self.assertFalse(self.attempt("a"))
                self.write(pair[1])
                self.assertTrue(self.attempt("b"))

    def test_rate_limit_restart_consumes_no_completion(self):
        for guard, restart, buffered in product(
            (RetryGuard, run.OutputLimitGuard), (False, True), (False, True)
        ):
            with self.subTest(guard=guard, restart=restart, buffered=buffered):
                self.native_guard(guard)
                self.assertFalse(self.attempt("before"))
                for n in (1, 2):
                    self.write({"event.name": "qwen-code.api_error", "status_code": 429})
                    self.assertFalse(self.send(retry(attempt=n, maxRetries=3, delayMs=1000)))
                    if restart:
                        self.assertFalse(self.send(retry()))
                if buffered:
                    self.record("first")
                    self.record("second")
                for key in ("first", "second"):
                    if not buffered:
                        self.record(key)
                    self.assertFalse(self.send(thinking()))
                    self.assertEqual(self.send(retry()), key == "second")

    def test_only_announced_positions_supply_retry_evidence(self):
        for guard, first, buffered in product(
            (RetryGuard, run.OutputLimitGuard), (False, True), (False, True)
        ):
            with self.subTest(guard=guard, first=first, buffered=buffered):
                self.native_guard(guard)
                # The third completion belongs to a continuation whose
                # notification has not yet reached the supervisor.
                for key, qualifies in (("a", first), ("b", True), ("future", not first)):
                    self.record(key, output_token_count=9 if qualifies else 1)
                for i in range(2):
                    self.guard.observe(dict(thinking(), session_id=self.session))
                    self.guard.observe(dict(retry(), session_id=self.session))
                    if not buffered and i == 0:
                        self.assertFalse(self.guard.confirmed())
                self.assertEqual(self.guard.confirmed(), first)
                if not first:
                    self.assertFalse(self.send(retry(preserveText=True, isContinuation=True)))
                    self.assertFalse(self.attempt("c"))
                    self.assertTrue(self.attempt("d"))

    def test_future_tool_turn_waits_for_delivery(self):
        for guard, named in product((RetryGuard, run.OutputLimitGuard), (False, True)):
            with self.subTest(guard=guard, named=named):
                self.native_guard(guard)
                self.record("a", output_token_count=1)
                self.record("b")
                tool = {"event.name": "qwen-code.tool_call"}
                if named:
                    tool["call_id"] = "next"
                self.write(tool)
                self.record("c")
                self.record("d")
                for _ in range(2):
                    self.send(thinking())
                    self.assertFalse(self.send(retry()))
                self.tool_result("next")
                for i in range(2):
                    self.send(thinking())
                    self.assertEqual(self.send(retry()), i == 1)

    def test_later_response_waits_for_its_retry_notice(self):
        for guard in (RetryGuard, run.OutputLimitGuard):
            with self.subTest(guard=guard):
                self.native_guard(guard)
                self.record("a", output_token_count=1)
                self.record("b")
                self.record("c")
                for i in range(3):
                    self.assertFalse(self.send(thinking()))
                    self.assertEqual(self.send(retry()), i == 2)

    def test_restart_notice_is_not_another_abandoned_response(self):
        for partial, ahead in product((False, True), (False, True)):
            with self.subTest(partial=partial, ahead=ahead):
                self.native_guard(run.OutputLimitGuard)
                self.record("a")
                if ahead:
                    self.record("b")
                for key in ("a", "b"):
                    msg = thinking()
                    msg["message"]["id"] = key
                    self.assertFalse(self.send(msg))
                    if partial:
                        self.assertFalse(
                            self.send(dict(type="stream_event", event=dict(type="message_stop")))
                        )
                    self.assertEqual(self.send(retry()), key == "b" and ahead)
                    if key == "a" or not ahead:
                        self.assertFalse(self.send(retry()))
                if not ahead:
                    self.record("b")
                    with patch("retry_guard.time.monotonic", return_value=time.monotonic() + 1):
                        self.assertTrue(self.guard.confirmed())

    def test_bare_restart_notices_wait_for_distinct_completions(self):
        self.native_guard(run.OutputLimitGuard)
        self.record("a")
        for _ in range(4):
            self.assertFalse(self.send(retry()))
        self.record("b")
        with patch("retry_guard.time.monotonic", return_value=time.monotonic() + 1):
            self.assertTrue(self.guard.confirmed())

    def test_bare_notice_pair_cannot_claim_preloaded_completions(self):
        for buffered in (False, True):
            with self.subTest(buffered=buffered):
                self.native_guard(run.OutputLimitGuard)
                self.record("a")
                self.record("b")
                self.guard.observe(dict(retry(), session_id=self.session))
                if not buffered:
                    self.assertFalse(self.guard.confirmed())
                self.assertFalse(self.send(retry()))
                self.assertFalse(self.send(thinking()))
                self.assertTrue(self.send(retry()))

    def test_restart_does_not_shift_later_continuation_boundary(self):
        for guard in (RetryGuard, run.OutputLimitGuard):
            with self.subTest(guard=guard):
                self.native_guard(guard)
                self.assertFalse(self.attempt("a"))
                self.assertFalse(self.send(retry()))
                self.record("preserved")
                self.send(thinking())
                self.send(retry(preserveText=True, isContinuation=True))
                self.assertFalse(self.attempt("b"))
                self.assertTrue(self.attempt("c"))

    def test_abandoned_calls_are_classified_only_when_retry_arrives(self):
        # The native adapter finalizes assistant tools and emits synthetic
        # error results before disclosing that the calls never ran.
        for n, late in product((1, 2), (False, True)):
            with self.subTest(count=n, late=late):
                self.native_guard(run.OutputLimitGuard)
                for key in ("a", "b"):
                    if key == "a" or not late:
                        self.record(key, finish_reason="length")
                    tools = [dict(type="tool_use", id=f"{key}-{i}", name="edit", input={}) for i in range(n)]
                    self.assertFalse(
                        self.send(dict(type="assistant", message=dict(content=tools, stop_reason="tool_use")))
                    )
                    self.assertFalse(self.send(dict(type="stream_event", event=dict(type="message_stop"))))
                    for tool in tools:
                        self.tool_result(tool["id"], failed=True)
                        self.assertFalse(self.guard.confirmed())
                    self.assertEqual(self.send(retry(discardedToolCalls=n)), key == "b" and not late)
                if late:
                    self.record("b", finish_reason="length")
                    with patch("retry_guard.time.monotonic", return_value=time.monotonic() + 1):
                        self.assertTrue(self.guard.confirmed())

    def test_discarded_calls_across_assistant_blocks(self):
        for second, result, expected in (("y", "y", True), ("y", "other", False), ("x", "x", False)):
            self.native_guard(run.OutputLimitGuard)
            self.assertFalse(self.attempt("a"))
            self.record("b", finish_reason="length")
            for tid in ("x", second):
                tool = dict(type="tool_use", id=tid, name="edit", input={})
                self.send(dict(type="assistant", message=dict(content=[tool], stop_reason="tool_use")))
                self.send(thinking())
            for tid in ("x", result):
                self.tool_result(tid, failed=True)
            self.assertEqual(self.send(retry(discardedToolCalls=2)), expected)

    def test_discard_needs_matching_errors_and_no_conflicting_finish(self):
        for case in ("other_id", "success", "no_result", "conflict", "wrong_count", "continuation"):
            with self.subTest(case=case):
                self.native_guard(run.OutputLimitGuard)
                self.assertFalse(self.attempt("a"))
                self.record("b", finish_reason="length")
                tool = dict(type="tool_use", id="x", name="edit", input={})
                message = dict(content=[tool], stop_reason="tool_use")
                if case == "conflict":
                    message["finish_reason"] = "stop"
                self.send(dict(type="assistant", message=message))
                if case != "no_result":
                    self.tool_result("y" if case == "other_id" else "x", failed=case != "success")
                count = 2 if case == "wrong_count" else 1
                self.assertFalse(
                    self.send(retry(discardedToolCalls=count, preserveText=case == "continuation"))
                )

    def test_real_failed_tool_separates_abandoned_attempts(self):
        self.native_guard(run.OutputLimitGuard)
        self.assertFalse(self.attempt("a"))
        self.tool_result("actual", failed=True)
        self.write({"event.name": "qwen-code.tool_call", "call_id": "actual"})
        self.assertFalse(self.attempt("b"))
        self.assertTrue(self.attempt("c"))

    def test_subagent_completions_cannot_confirm_main_retries(self):
        for guard in (RetryGuard, run.OutputLimitGuard):
            self.native_guard(guard)
            for key in ("a", "b"):
                self.write(
                    {
                        "event.name": "request_lifecycle",
                        "phase": "started",
                        "subagentId": "child",
                        "executionId": key,
                        "promptId": "p",
                        "model": "local",
                    }
                )
                self.assertFalse(self.attempt(key))

    def test_preserved_response_cannot_replace_delayed_second_retry(self):
        for guard, late, qualifies in product(
            (RetryGuard, run.OutputLimitGuard), ("none", "a", "b", "after_tool"), (False, True)
        ):
            with self.subTest(guard=guard, late=late, qualifies=qualifies):
                self.file.write_text("")
                self.state = dict(session=self.session, model="local")
                self.guard = guard(self.state)
                counter = "reasoning_only" if guard is RetryGuard else "output_limit_streak"
                if late == "after_tool":
                    self.record("old", finish_reason="tool_calls", thoughts_token_count=1)
                    self.write({"event.name": "qwen-code.tool_call"})
                    self.send(dict(type="user"))
                elif late != "a":
                    self.record("a", finish_reason="length")
                self.send(thinking())
                preserved = retry(preserveText=True, isContinuation=True)
                self.assertFalse(self.send(preserved))
                self.assertFalse(self.send(preserved))
                if late in ("a", "after_tool"):
                    self.record("a", finish_reason="length")
                self.send(thinking())
                if late != "b":
                    self.record("b", finish_reason="length")
                self.assertFalse(self.send(retry()))
                self.assertEqual(self.state.get(counter, 0), int(late != "b"))
                if late == "b":
                    self.record("b", finish_reason="length")
                self.send(thinking())
                self.assertFalse(self.send(retry()))
                self.assertEqual(self.state[counter], 1)
                self.record(
                    "c",
                    finish_reason="length" if qualifies else "stop",
                    thoughts_token_count=9 if qualifies else 1,
                )
                with patch("retry_guard.time.monotonic", return_value=time.monotonic() + 1):
                    self.assertEqual(self.guard.confirmed(), qualifies)
                if qualifies:
                    self.assertEqual(self.state[counter], 2)

    def test_late_tool_boundary_excludes_continuation_until_two_fresh_completions(self):
        for guard, split, qualifies in product(
            (RetryGuard, run.OutputLimitGuard), (False, True), (False, True)
        ):
            with self.subTest(guard=guard, split=split, qualifies=qualifies):
                self.file.write_text("")
                self.guard = guard(dict(session=self.session, model="local"))
                self.record("old", finish_reason="tool_calls", thoughts_token_count=1)
                self.write({"event.name": "qwen-code.tool_call"})
                history = self.file.read_text()
                self.file.write_text(history[:-3] if split else "")
                block = dict(type="tool_result", tool_use_id="t")
                self.send(dict(type="user", message=dict(content=[block])))
                self.send(thinking())
                self.send(retry(preserveText=True, isContinuation=True))
                self.file.write_text(history)
                self.record("preserved", finish_reason="length")
                self.assertFalse(self.attempt("one", finish_reason="length"))
                self.send(thinking())
                self.assertFalse(self.send(retry()))
                self.record(
                    "two",
                    finish_reason="length" if qualifies else "stop",
                    thoughts_token_count=9 if qualifies else 1,
                )
                with patch("retry_guard.time.monotonic", return_value=time.monotonic() + 1):
                    self.assertEqual(self.guard.confirmed(), qualifies)

    def test_previous_tool_turn_is_not_evidence_for_current_retries(self):
        for guard in (RetryGuard, run.OutputLimitGuard):
            with self.subTest(guard=guard):
                self.file.write_text("")
                self.guard = guard(dict(session=self.session, model="local"))
                self.write({"event.name": "qwen-code.tool_call"})
                self.send(dict(type="tool_result"))
                for key in ("a", "b"):
                    self.record(key, finish_reason="length")
                    self.send(thinking())
                    self.send(retry(preserveText=True, isContinuation=True))
                self.send(dict(type="tool_result"))
                for _ in range(2):
                    self.send(thinking())
                    self.assertFalse(self.send(retry()))
                self.write({"event.name": "qwen-code.tool_call"})
                for key in ("c", "d"):
                    self.record(key, finish_reason="length")
                with patch("retry_guard.time.monotonic", return_value=time.monotonic() + 1):
                    self.assertTrue(self.guard.confirmed())

    def test_retry_evidence_requires_two_well_formed_notifications(self):
        self.record("a", finish_reason="length")
        self.record("b", finish_reason="length")
        omitted = object()
        for guard in (RetryGuard, run.OutputLimitGuard):
            for key, invalid in (
                ("uuid", [omitted, None, False, 0, " ", ""]),
                ("reason", [omitted, None, False, 0, "other"]),
                ("preserveText", [omitted, None, True, 0, "false"]),
                ("discardedToolCalls", [omitted, None, False, -1, 0.0, "0"]),
                ("isContinuation", [None, True, 0, "false"]),
                ("attempt", [0, None, False]),
            ):
                for value in invalid:
                    with self.subTest(guard=guard, key=key, value=value):
                        self.guard = guard(self.state)
                        event = retry()
                        target = event if key == "uuid" else event["data"]
                        if value is omitted:
                            del target[key]
                        else:
                            target[key] = value
                        self.send(thinking())
                        self.assertFalse(self.send(event))
                        self.send(thinking())
                        self.assertFalse(self.send(retry(isContinuation=False)))

    def test_consecutive_completions_require_typed_matching_evidence(self):
        for guard in (RetryGuard, run.OutputLimitGuard):
            self.file.write_text("")
            self.record("a", finish_reason="length")
            self.record("b", finish_reason="length")
            ended_a, api_a, ended_b, api_b = [
                json.loads(line)["systemPayload"]["uiEvent"] for line in self.file.read_text().splitlines()
            ]
            opening = {"event.name": "request_lifecycle", "phase": "started", "executionId": "b"}
            for change in (
                [dict(opening, executionId="gap"), ended_b, api_b],
                [dict(opening, executionId="gap"), opening, ended_b, api_b],
                [dict(opening, model="other"), ended_b, api_b],
                [dict(opening, promptId="other"), ended_b, api_b],
                [dict(ended_b, sessionId="other"), api_b],
                [ended_b],
                [api_b],
                [api_b, ended_b],
                [ended_b, ended_b, api_b],
                [dict(ended_b, promptId=13), dict(api_b, prompt_id=13)],
                [dict(ended_b, executionId=True), dict(api_b, execution_id=True)],
                [dict(ended_b, model=None), dict(api_b, model=None)],
                [ended_b, dict(api_b, status_code=200.0)],
                [dict(ended_b, executionId="gap"), ended_b, api_b],
            ):
                with self.subTest(guard=guard, change=change):
                    self.file.write_text("")
                    self.write(ended_a, api_a, *change)
                    self.guard = guard(self.state)
                    for _ in range(2):
                        self.send(thinking())
                        self.assertFalse(self.send(retry()))

    def test_reasoning_needs_real_counts_and_live_thinking(self):
        for thoughts, duration, text in (
            (True, 0, "x"),
            (1.0, 0, "x"),
            (1, False, "x"),
            (1, 0, True),
            (1, 0, " "),
            (1, 0, "x"),
        ):
            with self.subTest(thoughts=thoughts, duration=duration, text=text):
                self.file.write_text("")
                self.guard = RetryGuard(self.state)
                for key in ("a", "b"):
                    self.record(
                        key, output_token_count=1, thoughts_token_count=thoughts, duration_ms=duration
                    )
                    event = thinking()
                    event["message"]["content"][0]["thinking"] = text
                    self.send(event)
                    valid = type(thoughts) is int and type(duration) is int and text == "x"
                    self.assertEqual(self.send(retry()), valid and key == "b")

    def test_thinking_must_come_from_the_advertised_stream_slot(self):
        delta = dict(type="thinking_delta", thinking="x")
        for fields in (
            dict(content_block=delta),
            dict(delta=delta, content_block={}),
            dict(delta=dict(type="thinking", thinking="x")),
        ):
            with self.subTest(fields=fields):
                self.guard = RetryGuard(self.state)
                self.send(dict(type="stream_event", event=dict(type="content_block_delta", **fields)))
                self.send(retry())
                self.assertFalse(self.guard.pending)

    def test_two_distinct_completed_attempts(self):
        self.assertFalse(
            self.attempt("a", duration_ms=10000, output_token_count=100, thoughts_token_count=100)
        )
        restart = retry()
        self.assertFalse(self.send(restart))
        self.record("a")
        # A duplicate notification has the same UUID. A fresh frame and
        # UUID would instead require their own execution (tested below).
        self.assertFalse(self.send(restart))
        self.assertTrue(
            self.attempt(
                "b",
                duration_ms=20000,
                output_token_count=200,
                thoughts_token_count=200,
                **{"event.timestamp": "2000-01-01T00:00:22.025Z"},
            )
        )
        self.assertEqual(self.state["reasoning_only"], 2)
        self.assertEqual(self.state["reasoning_tokens"], 300)
        self.assertEqual(self.state["reasoning_ms"], 30000)
        self.assertAlmostEqual(self.state["retry_gap_s"], 2.025)

    def test_extra_frame_and_uuid_wait_for_a_distinct_execution(self):
        self.assertFalse(self.attempt("a"))
        self.assertFalse(self.send(retry()))
        self.assertFalse(self.attempt("a"))
        self.assertFalse(self.attempt("b"))
        self.record("c")
        self.assertTrue(self.guard.confirmed())

    def test_visible_or_tool_activity_breaks_streak(self):
        for block in ({"type": "tool_use"}, {"type": "text", "text": "ok"}, {"type": "other"}):
            with self.subTest(block=block):
                self.guard = RetryGuard(self.state)
                self.assertFalse(self.attempt(str(uuid.uuid4())))
                self.send(thinking())
                self.send(dict(type="assistant", message={"content": [block]}))
                self.record(str(uuid.uuid4()))
                self.assertFalse(self.send(retry()))
                self.assertFalse(self.attempt(str(uuid.uuid4())))

    def test_transport_continuation_and_discarded_calls(self):
        for info in [
            dict(attempt=1),
            dict(preserveText=True),
            dict(discardedToolCalls=1),
            dict(reason="model_fallback"),
        ]:
            self.record(str(uuid.uuid4()))
            self.send(thinking())
            self.assertFalse(self.send(retry(**info)))
        self.assertNotIn("reasoning_only", self.state)

    def test_missing_or_partial_metadata(self):
        self.send(thinking())
        self.assertFalse(self.send(retry()))
        self.file.write_text('{"part":')
        self.assertFalse(self.guard.confirmed())
        self.assertEqual(metrics(self.session, "local", time.time()), {})
        self.file.write_text("")
        self.record("a")
        self.assertFalse(self.guard.confirmed())
        self.assertEqual(self.state["reasoning_only"], 1)
        self.assertFalse(self.guard.confirmed())

    def test_no_stop_during_stream_or_after_success(self):
        self.assertFalse(self.attempt("a"))
        self.record("b")
        for _ in range(100):
            self.assertFalse(
                self.send(
                    dict(
                        type="stream_event",
                        event=dict(
                            type="content_block_delta", delta={"type": "thinking_delta", "thinking": "x"}
                        ),
                    )
                )
            )
        self.assertFalse(self.send(thinking()))
        self.assertFalse(self.send(dict(type="result", subtype="success")))
        self.assertEqual(self.state["reasoning_only"], 1)

    def test_mixed_counts_errors_and_other_models(self):
        for kw in [
            dict(output_token_count=11),
            dict(status_code=429),
            dict(model="fast"),
            dict(thoughts_token_count=0, output_token_count=0),
            dict(prompt_id="other"),
            dict(thoughts_token_count=None),
            dict(duration_ms="bad"),
        ]:
            self.assertFalse(self.attempt(str(uuid.uuid4()), **kw))
        self.assertNotIn("reasoning_only", self.state)

    def test_intervening_tool_or_api_error(self):
        for name in ["qwen-code.tool_call", "qwen-code.api_error"]:
            self.guard = RetryGuard(self.state)
            self.assertFalse(self.attempt(str(uuid.uuid4())))
            self.write({"event.name": name})
            self.assertFalse(self.attempt(str(uuid.uuid4())))

    def test_noise_and_deltas_are_not_completions(self):
        self.record("a")
        self.record("b")
        orphan = dict(retry(), session_id=str(uuid.uuid4()))
        self.guard.observe(orphan)
        self.assertFalse(self.send(retry()))
        self.assertFalse(self.send(retry()))
        self.assertNotIn("reasoning_only", self.state)
        self.send(thinking())
        self.send(
            dict(
                type="stream_event",
                event=dict(type="content_block_delta", delta={"type": "text_delta", "text": "done"}),
            )
        )
        self.assertFalse(self.send(retry()))
        self.assertNotIn("reasoning_only", self.state)

    def test_late_telemetry_and_duplicates(self):
        self.assertFalse(self.attempt("a"))
        self.send(thinking())
        signal = retry()
        self.assertFalse(self.send(signal))
        self.assertFalse(self.send(signal))
        self.assertEqual(self.state["reasoning_only"], 1)
        self.record("b")
        self.assertTrue(self.guard.confirmed())

    def test_split_flush_only_confirms_during_same_backoff(self):
        for boundary in (
            None,
            thinking(),
            dict(type="user"),
            dict(type="result"),
            dict(type="system", subtype="model_fallback"),
            dict(type="assistant", message=dict(content=[dict(type="text", text="progress")])),
        ):
            with self.subTest(boundary=boundary):
                self.file.write_text("")
                self.guard = RetryGuard(self.state)
                self.send(thinking())
                self.assertFalse(self.send(retry()))
                self.send(thinking())
                self.record("a")
                signal = retry()
                self.assertFalse(self.send(signal))
                self.assertTrue(self.guard.pending)
                with patch("retry_guard.responses", side_effect=AssertionError):
                    self.assertFalse(self.send(signal))
                if boundary:
                    self.assertFalse(self.send(boundary))
                self.record("b")
                self.assertEqual(self.guard.confirmed(), boundary is None)
                self.assertFalse(self.guard.pending)
                self.assertFalse(self.guard.confirmed())

    def test_split_flush_requires_a_second_qualifying_response(self):
        self.send(thinking())
        self.assertFalse(self.send(retry()))
        self.send(thinking())
        self.record("a")
        self.assertFalse(self.send(retry()))
        self.record("a")
        self.assertFalse(self.guard.confirmed())
        self.record("unrelated", model="other")
        self.assertFalse(self.guard.confirmed())
        self.record("b")
        self.assertFalse(self.guard.confirmed())
        self.send(dict(type="user"))
        self.assertFalse(self.attempt("c"))

    def test_progress_before_late_telemetry(self):
        self.assertFalse(self.attempt("a"))
        self.send(thinking())
        self.assertFalse(self.send(retry()))
        self.send(dict(type="user"))
        self.record("b")
        self.assertFalse(self.guard.confirmed())
        self.assertFalse(self.attempt("c"))

    def test_worker_stop_preserves_edits_and_bypasses_qa_repair(self):
        # Emit Qwen-shaped records and stream events in order from an offline worker.
        self.record("a")
        self.record("b")
        records = self.file.read_text().splitlines(True)
        self.file.write_text("")
        worker = self.home / "worker.py"
        worker.write_text("""
from pathlib import Path
import time
base = Path(__file__).parent
(base/'edited').write_text('partial change')
print(init,flush=True)
destination = Path.home() / sidecar
destination.parent.mkdir(parents=True, exist_ok=True)
for record, event in attempts:
    with destination.open('a') as out:
        out.write(record)
    print(assistant, flush=True)
    print(event, flush=True)
time.sleep(4)
(base/'third').touch()
""")

        def stream(msg):
            return json.dumps(dict(session_id=self.session, **msg))

        setup = dict(
            init=stream(
                dict(
                    type="system",
                    subtype="init",
                    tools=["structured_output"],
                    model="local",
                )
            ),
            assistant=stream(thinking()),
            sidecar=str(self.file.relative_to(self.home)),
            attempts=[("".join(records[i : i + 2]), stream(retry())) for i in (0, 2)],
        )
        worker.write_text("globals().update(" + repr(setup) + ")\n" + worker.read_text())
        args = SimpleNamespace(
            limit=None,
            warn=600,
            idle=1200,
            launcher="qwen-project",
            final_check=["probe"],
            check=[],
            model="local",
            inspect_first=False,
            repairs=2,
            unit="one",
            kind="initial",
        )
        popen = subprocess.Popen

        def fake(command, **kwargs):
            self.assertEqual(command[0], "qwen-project")
            return popen([sys.executable, "-B", str(worker)], **kwargs)

        with (
            patch.object(run, "identity", return_value=("head", "branch")),
            patch.object(run.sp, "Popen", side_effect=fake) as spawn,
        ):
            batch = run.Batch(args, self.home)
            with self.assertRaisesRegex(run.Stop, "reasoning_only"):
                batch.run(["one change"])
            self.assertEqual(spawn.call_count, 1)
        self.assertEqual((self.home / "edited").read_text(), "partial change")
        self.assertFalse((self.home / "third").exists())
        record = json.loads((self.home / "pass-1-1.json").read_text())
        self.assertEqual(record["outcome"], "reasoning_only")
        self.assertEqual(record["api_responses"], 2)
        self.assertEqual(record["checks_s"], 0)
        self.assertFalse(record.get("qa_passed"))
        self.assertEqual(record["repairs"], 0)

    def test_checks_and_metrics_are_per_attempt(self):
        args = SimpleNamespace(
            limit=None,
            warn=600,
            idle=1200,
            launcher="qwen-project",
            final_check=["probe"],
            check=[],
            model="local",
            inspect_first=False,
            repairs=1,
            unit="one",
            kind="initial",
        )
        with patch.object(run, "identity", return_value=("head", "branch")):
            batch = run.Batch(args, self.home)

        def check(cmd, phase, log, **kwargs):
            if phase == "qwen":
                if batch.state["attempt"] == 1:
                    batch.state.update(reasoning_only=1, reasoning_ms=25)
                return 0, dict(
                    subtype="success",
                    is_error=False,
                    terminal_reason="completed",
                    structured_result=dict(status="ready", summary="ready"),
                )
            log.write_text("example failure")
            return (1 if batch.state["attempt"] == 1 else 0), None

        with patch.object(batch, "supervise", side_effect=check), redirect_stdout(io.StringIO()):
            self.assertEqual(batch.run(["change"]), 0)
        a, b = [json.loads((self.home / f"pass-1-{n}.json").read_text()) for n in (1, 2)]
        self.assertEqual((a["outcome"], b["outcome"]), ("checks_failed", "checks_passed"))
        self.assertEqual((a["kind"], b["kind"]), ("initial", "correction"))
        self.assertNotIn("reasoning_ms", b)
        self.assertEqual((a["reasoning_only"], b["reasoning_only"]), (1, 0))
        self.assertEqual(batch.state["qa_evidence"], "checks_only")


class OutputLimitTest(GuardFixture):
    def setUp(self):
        super().setUp()
        self.guard = run.OutputLimitGuard(self.state)
        clock = patch("retry_guard.time", monotonic=lambda: 99)
        clock.start()
        self.addCleanup(clock.stop)

    def limit(self, key, **kw):
        data = dict(
            output_token_count=32768,
            thoughts_token_count=8192,
            input_token_count=2000,
            max_output_tokens=32768,
        )
        data.update(kw)
        self.record(key, **data)

    def fail(self, key, **kw):
        self.limit(key, **kw)
        self.send(thinking())
        return self.send(retry())

    def test_real_limit_without_thought_equality(self):
        self.state["model"] = "qwen4:35b"
        for i in range(2):
            self.record(
                str(i),
                model=self.state["model"],
                output_token_count=32768,
                max_output_tokens=32768,
                thoughts_token_count=8192,
                input_token_count=2000,
            )
            self.send(
                dict(
                    type="stream_event",
                    event=dict(type="content_block_delta", delta=dict(type="thinking_delta", thinking=".")),
                )
            )
            self.assertEqual(self.send(retry()), bool(i))
        self.assertEqual(self.state["output_limit_evidence"], ["token_count"] * 2)
        self.assertNotIn("reasoning_only", self.state)

    def test_delayed_response_uses_its_own_finish_reason(self):
        self.assertFalse(self.send(retry()))
        self.record("first")
        self.assertFalse(self.send(retry(finish_reason="length")))
        self.assertEqual(self.state["output_limit_streak"], 0)
        self.record("second")
        with patch("retry_guard.time", monotonic=lambda: 100):
            self.assertFalse(self.guard.confirmed())
        self.assertEqual(self.state["output_limit_streak"], 1)
        self.assertFalse(self.send(retry(finish_reason="length")))
        self.assertEqual(self.state["output_limit_streak"], 1)
        self.record("third")
        with patch("retry_guard.time", monotonic=lambda: 100):
            self.assertTrue(self.guard.confirmed())

    def test_explicit_reason_overrides_inferred_limit(self):
        self.assertFalse(self.fail("a", finish_reason="stop"))
        self.assertFalse(self.fail("b", output_token_count=None, finish_reason="length"))
        self.assertTrue(
            self.fail("c", thoughts_token_count=None, output_token_count=9000, finish_reason="MAX_TOKENS")
        )

    def test_visible_final_and_tool_results_clear_streak(self):
        for msg in [
            dict(type="user"),
            dict(type="result", subtype="success", structured_result=dict(status="ready", summary="done")),
            dict(type="assistant", message=dict(content=[dict(type="text", text="useful")])),
            dict(type="assistant", message=dict(content=[dict(type="tool_use")])),
            dict(type="system", subtype="chat_compressed"),
            retry(preserveText=True),
            retry(attempt=1),
            retry(reason="model_fallback"),
            retry(isContinuation=True),
            retry(preserveText=None),
        ]:
            with self.subTest(kind=msg["type"]):
                self.guard.reset()
                self.assertFalse(self.fail(str(uuid.uuid4())))
                self.assertFalse(self.send(msg))
                self.assertFalse(self.fail(str(uuid.uuid4())))

    def test_delivered_call_and_preserved_continuation(self):
        for barrier in [
            dict(type="user", message=dict(content=[dict(type="tool_result")])),
            retry(preserveText=True),
        ]:
            self.guard.reset()
            self.assertFalse(self.fail(str(uuid.uuid4())))
            self.send(
                dict(
                    type="stream_event",
                    event=dict(
                        type="content_block_start",
                        content_block=dict(type="tool_use", name="structured_output"),
                    ),
                )
            )
            self.assertFalse(self.send(barrier))
            self.assertFalse(self.fail(str(uuid.uuid4())))

    def test_model_without_verified_limit_and_unknown_thought_count(self):
        for i in "ab":
            self.assertFalse(self.attempt(i, output_token_count=32768, thoughts_token_count=None))
        self.assertFalse(self.fail("c", thoughts_token_count=None))
        self.assertTrue(self.fail("d", thoughts_token_count=None))

    def test_preloaded_records_cannot_replace_two_retry_signals(self):
        self.limit("a")
        self.limit("b")
        event = retry()
        self.assertFalse(self.send(event))
        self.assertFalse(self.send(event))
        self.assertFalse(self.send(thinking()))
        self.assertTrue(self.send(retry()))

    def test_long_success_no_retry(self):
        for key in "ab":
            self.limit(key)
            self.assertFalse(self.send(thinking()))
            self.assertFalse(
                self.send(
                    dict(
                        type="stream_event",
                        event=dict(type="content_block_delta", delta=dict(type="text_delta", text="work")),
                    )
                )
            )
        self.assertFalse(self.send(dict(type="result", subtype="success")))
        self.assertEqual(self.state["output_limit_streak"], 0)

    def test_telemetry_boundaries(self):
        for event in [
            {"event.name": "qwen-code.tool_call", "success": True},
            {"event.name": "qwen-code.api_error"},
            {"event.name": "request_lifecycle", "phase": "ended", "outcome": "cancelled"},
            {"event.name": "request_lifecycle", "phase": "ended", "outcome": "success"},
            {"event.name": "qwen-code.api_response"},
        ]:
            self.guard.reset()
            self.assertFalse(self.fail(str(uuid.uuid4())))
            self.write(event)
            self.assertFalse(self.fail(str(uuid.uuid4())))

    def test_partial_or_unrelated_data_is_not_evidence(self):
        for kw in [
            dict(output_token_count=None),
            dict(output_token_count=32767),
            dict(output_token_count="32768"),  # noqa: S106 - synthetic regression fixture
            dict(max_output_tokens=None),
            dict(prompt_id="wrong"),
            dict(model="fast"),
            dict(status_code=500),
            dict(finish_reason="tool_calls"),
            dict(max_output_tokens=65536),
        ]:
            self.guard.reset()
            self.assertFalse(self.fail(str(uuid.uuid4())))
            self.assertFalse(self.fail(str(uuid.uuid4()), **kw))
        self.file.write_text('{"partial":')
        self.assertFalse(self.send(retry()))

    def test_discarded_buffered_calls_and_partial_text(self):
        self.assertFalse(self.fail("a"))
        self.limit("b")
        for block in [dict(type="text_delta", text="partial"), dict(type="input_json_delta")]:
            self.send(dict(type="stream_event", event=dict(type="content_block_delta", delta=block)))
        self.assertTrue(self.send(retry(discardedToolCalls=1)))

    def test_nonexecuted_or_duplicate_retries(self):
        self.limit("a")
        signal = retry()
        self.assertFalse(self.send(signal))
        self.assertFalse(self.send(signal))
        self.assertFalse(self.fail("a"))
        self.send(
            dict(
                type="stream_event",
                event=dict(type="content_block_start", content_block=dict(type="tool_use")),
            )
        )
        self.limit("b")
        self.assertFalse(self.send(retry()))
        self.assertFalse(self.fail("c"))

    def test_other_sessions_and_children(self):
        self.assertFalse(self.fail("a"))
        self.limit("b")
        for extra in [
            dict(session_id="unrelated"),
            dict(session_id=self.session, parent_tool_use_id="child"),
        ]:
            self.guard.observe(dict(retry(), **extra))
            self.assertFalse(self.guard.confirmed())
        self.assertFalse(self.send(retry()))  # Restart of a, even though b is already on disk.
        self.assertFalse(self.send(thinking()))
        self.assertTrue(self.send(retry()))

    def test_late_completion_with_stream_in_flight(self):
        self.assertFalse(self.fail("a"))
        self.assertFalse(self.send(thinking()))
        self.assertFalse(self.send(retry()))
        self.assertFalse(self.send(thinking()))
        self.limit("b")
        self.write({"event.name": "request_lifecycle", "phase": "started", "executionId": "c"})
        with patch("retry_guard.time", monotonic=lambda: 100):
            self.assertTrue(self.guard.confirmed())

    def test_late_cancel_and_success_take_precedence(self):
        self.assertFalse(self.fail("a"))
        self.assertFalse(self.send(thinking()))
        self.assertFalse(self.send(retry()))
        self.limit("b")
        self.write({"event.name": "request_lifecycle", "phase": "ended", "outcome": "cancelled"})
        with patch("retry_guard.time", monotonic=lambda: 100):
            self.assertFalse(self.guard.confirmed())
        self.assertFalse(self.send(dict(type="result", subtype="success")))

    def test_reasoning_only_at_limit_still_uses_old_guard(self):
        self.guard = RetryGuard(self.state)
        self.assertFalse(self.fail("a", thoughts_token_count=32768))
        self.assertTrue(self.fail("b", thoughts_token_count=32768))
        self.assertEqual(self.state["reasoning_tokens"], 65536)

    def test_finished_turn_vetoes_exact_counts(self):
        self.assertFalse(self.fail("a"))
        self.limit("b")
        self.send(
            dict(type="stream_event", event=dict(type="message_delta", delta=dict(stop_reason="end_turn")))
        )
        self.assertFalse(self.send(retry()))
        self.assertFalse(self.fail("c"))

    def test_cancel_racing_guard_keeps_user_stop(self):
        # Simulate STOP arriving during the metadata check.
        with patch.object(run, "identity", return_value=("head", "branch")):
            args = SimpleNamespace(limit=None, warn=600, idle=1200)
            batch = run.Batch(args, self.home)

        def race():
            (self.home / "STOP").touch()
            return True

        cmd = [sys.executable, "-B", "-c", "import time; print('{}', flush=True); time.sleep(5)"]
        for guard in (run.OutputLimitGuard, run.RetryGuard):
            (self.home / "STOP").unlink(missing_ok=True)
            with (
                self.subTest(guard=guard),
                patch.object(guard, "confirmed", side_effect=race),
                self.assertRaisesRegex(run.Stop, "stop requested"),
            ):
                batch.supervise(cmd, "qwen", self.home / "stderr", inference=True)

    def test_worker_cleanup_with_immediate_third_request(self):
        # A synthetic worker streams continuously, and flushes metadata after the retry.
        self.limit("a")
        self.limit("b")
        records = self.file.read_text()
        self.file.write_text("")

        def emit(msg):
            return json.dumps(dict(msg, session_id=self.session))

        worker = self.home / "fake.py"
        worker.write_text(f"""
from pathlib import Path
import time
base = Path(__file__).parent
(base / "edited").write_text("partial")
print({emit(dict(type="system", subtype="init", tools=["structured_output"], model="local"))!r})
print({emit(thinking())!r})
print({emit(retry())!r})
print({emit(thinking())!r})
print({emit(retry())!r}, flush=True)
time.sleep(.1)
destination = Path.home() / {str(self.file.relative_to(self.home))!r}
destination.parent.mkdir(parents=True, exist_ok=True)
destination.write_text({records!r})
for _ in range(300):
    print({emit(dict(type="stream_event", event=dict(type="content_block_delta", delta=dict(type="thinking_delta", thinking="."))))!r},flush=True)
    time.sleep(.01)
(base / "finished").touch()
""")
        args = SimpleNamespace(
            limit=None,
            warn=600,
            idle=1200,
            launcher="qwen-project",
            final_check=["probe"],
            check=[],
            model="local",
            inspect_first=False,
            repairs=2,
            unit="one",
            kind="initial",
        )
        popen = subprocess.Popen

        def fake(cmd, **kwargs):
            self.assertEqual(cmd[0], "qwen-project")
            return popen([sys.executable, "-B", str(worker)], **kwargs)

        with (
            patch.object(run, "identity", return_value=("head", "branch")),
            patch.object(run.sp, "Popen", side_effect=fake) as spawn,
            patch("retry_guard.time", time),
        ):
            with self.assertRaises(run.OutputLimit):
                run.Batch(args, self.home).run(["one change"])
        self.assertEqual(spawn.call_count, 1)
        self.assertEqual((self.home / "edited").read_text(), "partial")
        self.assertFalse((self.home / "finished").exists())
        detail = json.loads((self.home / "pass-1-1.json").read_text())
        self.assertEqual(detail["outcome"], "output_limit")
        self.assertEqual(detail["output_limit_streak"], 2)
        self.assertEqual(detail["checks_s"], 0)
        self.assertEqual(detail["repairs"], 0)
        self.assertFalse(detail.get("qa_passed"))


class RepetitionTest(GuardFixture):
    def setUp(self):
        super().setUp()
        self.guard = run.RepetitionGuard(self.state)

    def delta(self, text, index=0, **extra):
        msg = dict(
            type="stream_event",
            session_id=self.session,
            event=dict(
                type="content_block_delta", index=index, delta=dict(type="thinking_delta", thinking=text)
            ),
        )
        msg.update(extra)
        return self.guard.observe(msg)

    def test_boundary_across_deltas(self):
        self.assertFalse(self.delta("intro" + "." * 1024))
        self.assertFalse(self.delta("." * 1023))
        self.assertTrue(self.delta("."))
        self.assertEqual(self.state["repeated_characters"], 2048)
        self.assertEqual(self.state["repetitive_generation"], 1)
        self.assertIsNone(self.guard.last)

    def test_ascii_punctuation_only(self):
        import string

        for char in string.punctuation:
            self.assertTrue(self.delta(char * 2048))
        for char in "aZ0 \t\n…。—🙂":
            self.assertFalse(self.delta(char * 5000))
        self.assertFalse(self.delta(".!" * 4096))
        self.assertFalse(self.delta("?" * 2047 + "a" + "?" * 2047))

    def test_retry_block_and_message_boundaries(self):
        for barrier in [
            retry(),
            dict(type="assistant"),
            dict(type="result"),
            dict(type="stream_event", event=dict(type="content_block_stop")),
            dict(type="stream_event", event=dict(type="message_start")),
        ]:
            self.guard.reset()
            self.assertFalse(self.delta("*" * 2047))
            self.assertFalse(self.guard.observe(dict(barrier, session_id=self.session)))
            self.assertFalse(self.delta("*" * 2047))
            self.assertFalse(self.delta("*", index=1))

    def test_tool_text_replay_malformed_and_child_excluded(self):
        run_text = "!" * 10000
        self.assertFalse(self.delta(run_text, session_id="different"))
        self.assertFalse(self.delta(run_text, parent_tool_use_id="child"))
        self.assertFalse(self.delta(run_text, index=None))
        self.assertFalse(self.delta(None))
        for kind, key in [("input_json_delta", "partial_json"), ("text_delta", "text")]:
            self.assertFalse(
                self.delta(
                    run_text,
                    event=dict(type="content_block_delta", index=0, delta={"type": kind, key: run_text}),
                )
            )
        self.assertFalse(
            self.guard.observe(
                dict(
                    type="assistant",
                    session_id=self.session,
                    message=dict(content=[dict(type="thinking", thinking=run_text)]),
                )
            )
        )
        self.assertNotIn("repetitive_generation", self.state)

    def test_live_worker_stops_without_persisting_output(self):
        init = json.dumps(
            dict(
                type="system",
                subtype="init",
                tools=["structured_output"],
                session_id=self.session,
                model="local",
            )
        )
        worker = self.home / "repeat.py"
        worker.write_text(f"""
import json,time
from pathlib import Path
base = Path(__file__).parent
(base/"edited").write_text("keep")
print({init!r})
for size in [2047, 1]:
    print(json.dumps(dict(type='stream_event', session_id={self.session!r},
          event=dict(type="content_block_delta", index=0,
                     delta=dict(type="thinking_delta",thinking="~"*size)))),flush=True)
time.sleep(4)
(base/"finished").touch()
""")
        args = SimpleNamespace(
            limit=None,
            warn=600,
            idle=1200,
            launcher="qwen-project",
            final_check=["probe"],
            check=[],
            model="local",
            inspect_first=False,
            repairs=2,
            unit="one",
            kind="initial",
        )
        popen = subprocess.Popen

        def fake(cmd, **kwargs):
            self.assertEqual(cmd[0], "qwen-project")
            return popen([sys.executable, "-B", str(worker)], **kwargs)

        with (
            patch.object(run, "identity", return_value=("head", "branch")),
            patch.object(run.sp, "Popen", side_effect=fake) as spawn,
        ):
            with self.assertRaises(run.RepetitiveGeneration):
                run.Batch(args, self.home).run(["one change"])
        self.assertEqual(spawn.call_count, 1)
        self.assertEqual((self.home / "edited").read_text(), "keep")
        self.assertFalse((self.home / "finished").exists())
        detail = json.loads((self.home / "pass-1-1.json").read_text())
        self.assertEqual(detail["outcome"], "repetitive_generation")
        self.assertEqual(detail["repeated_characters"], 2048)
        self.assertEqual(detail["checks_s"], 0)
        self.assertEqual(detail["repairs"], 0)
        for path in self.home.iterdir():
            if path.is_file() and path != worker:
                self.assertNotIn("~", path.read_text())


if __name__ == "__main__":
    unittest.main()
