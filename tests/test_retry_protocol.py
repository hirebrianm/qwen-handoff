"""Encode known request histories independently into the two Qwen Code 0.30.6 streams."""

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from itertools import product
from pathlib import Path
from unittest.mock import patch

import run
import test_repos
from retry_guard import OutputLimitGuard, RetryGuard, session_file

SESSION = str(uuid.UUID(int=1))
MODEL = "fixture"
CAP = 100


def attempt(action, number, reasoning):
    """Return the telemetry and stdout of one execution, including its native restart if any."""
    key = str(number)
    request = {"event.name": "request_lifecycle", "executionId": key, "promptId": "p", "model": MODEL}
    api = dict(execution_id=key, prompt_id="p", model=MODEL)
    start = dict(request, phase="started")
    end = dict(request, phase="ended", outcome="error")
    messages = []

    def emit(kind, **fields):
        messages.append(dict(type=kind, session_id=SESSION, parent_tool_use_id=None, **fields))

    def retry(**extra):
        data = dict(reason="retry", preserveText=False, discardedToolCalls=0) | extra
        emit("system", subtype="retry", uuid=str(uuid.UUID(int=number * 10 + len(messages))), data=data)

    if action in ("internal", "replay", "server", "media", "timeout", "conflict", "override", "payload"):
        error = {"event.name": "qwen-code.api_error", **api, "failure_reason": "network_error"}
        if action == "override":
            # Responses honors a retry directive that is absent from telemetry.
            error.update(status_code=400, failure_reason="invalid_request")
        if action == "timeout":
            error.update(status_code=408, failure_reason="timeout")
        if action == "conflict":
            error.update(status_code=409, failure_reason="invalid_request")
        if action == "server":
            error.update(status_code=500, failure_reason="server_error")
        if action in ("media", "payload"):
            error.update(status_code=413, failure_reason="context_length_exceeded")
        if action in ("replay", "media"):
            retry()
        return [start, error, end], messages

    if action == "partial":
        emit(
            "stream_event",
            event=dict(type="content_block_delta", delta=dict(type="thinking_delta", thinking="x")),
        )
        emit("assistant", message=dict(id=key, content=[dict(type="thinking", thinking="x")]))
        emit("stream_event", event=dict(type="message_stop"))
        action = "cut"
    if action in ("cut", "overload", "interrupted", "silent", "backoff", "limited"):
        if action == "interrupted":
            retry()
            return [start, dict(end, outcome="interrupted")], messages
        error = {"event.name": "qwen-code.api_error", **api}
        if action in ("cut", "overload"):
            retry()
            error["failure_reason"] = "network_error"
            if action == "overload":
                error.update(status_code=529, failure_reason="overloaded")
            return [start, end, error], messages
        error.update(status_code=429, failure_reason="rate_limited")
        if action != "silent":
            retry(attempt=1, maxRetries=3, delayMs=1000)
            retry()
        return [start, end, error] if action == "limited" else [start, error, end], messages

    tokens = {"short": 5, "empty": 0, "bare": 50, "unmetered": 0}.get(action, CAP)
    response = {
        "event.name": "qwen-code.api_response",
        **api,
        "status_code": 200,
        "duration_ms": 10,
        "output_token_count": tokens,
        "thoughts_token_count": tokens if reasoning and action != "short" else 0,
    }
    records = [start, dict(end, outcome="success"), response]
    if action not in ("empty", "bare"):
        block = dict(type="thinking", thinking="work")
        if action in ("tool", "text_tool", "discard"):
            block = dict(type="tool_use", id=key, name="edit", input={})
        elif action == "text":
            block = dict(type="text", text="progress")
        emit(
            "assistant",
            message=dict(
                id=key,
                role="assistant",
                content=[dict(type="text", text="progress"), block] if action == "text_tool" else [block],
                stop_reason="tool_use" if block["type"] == "tool_use" else None,
            ),
        )
        emit("stream_event", event=dict(type="message_stop"))
    if action in ("tool", "text_tool", "discard"):
        result = dict(type="tool_result", tool_use_id=key, is_error=True)
        emit("user", message=dict(role="user", content=[result]))
        if action != "discard":
            records.append({"event.name": "qwen-code.tool_call", "call_id": key})
            return records, messages
    if action == "keep":
        retry(preserveText=True)
    else:
        retry(discardedToolCalls=int(action == "discard"))
        retry()
    return records, messages


def encode(records):
    return "".join(json.dumps(dict(sessionId=SESSION, systemPayload=dict(uiEvent=e))) + "\n" for e in records)


class RetryProtocolTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        env = patch.dict(os.environ, HOME=str(self.home), QWEN_RUNTIME_DIR=str(self.home))
        env.start()
        self.addCleanup(env.stop)
        self.file = session_file(SESSION, "telemetry.json")
        self.file.parent.mkdir(parents=True)

    def exercise(self, steps, reasoning, mode, expected):
        state = dict(session=SESSION, model=MODEL)
        guard = RetryGuard(state) if reasoning else OutputLimitGuard(state, CAP, MODEL)
        log = "".join(records for records, _ in steps)
        self.file.write_text(log if mode == "ahead" else "")
        for i, (records, messages) in enumerate(steps):
            if mode in ("ordered", "buffered"):
                with self.file.open("a") as f:
                    f.write(records)
            for msg in messages:
                guard.observe(msg)
                if mode != "buffered" and guard.confirmed():
                    self.assertEqual(i, expected)
                    return
        if mode == "late":
            self.file.write_text(log)
        with patch("retry_guard.time.monotonic", return_value=time.monotonic() + 1):
            self.assertEqual(guard.confirmed(), expected is not None)

    @staticmethod
    def steps(actions, reasoning, *, native=False):
        result = []
        for i, action in enumerate(actions, 1):
            records, messages = attempt(action, i, reasoning)
            if native:
                for event in records:
                    if event["event.name"] == "request_lifecycle":
                        event["sessionId"] = SESSION
            result.append((encode(records), messages))
        return result

    def check_prefix(self, prefix, *, native=False):
        for reasoning, mode in product((False, True), ("ordered", "ahead", "buffered", "late")):
            steps = self.steps((*prefix, "hit", "hit"), reasoning, native=native)
            records, messages = steps.pop()
            with self.subTest(prefix=prefix, reasoning=reasoning, mode=mode):
                # Both hits on disk, only one abandoned. Then announce the
                # second abandonment without waiting for another restart.
                self.exercise([*steps, (records, [])], reasoning, mode, None)
                self.exercise([*steps, (records, messages[:-1])], reasoning, mode, len(steps))

    def test_exhausted_connection_reset(self):
        # The last connection error escapes the inner loop. It has the same
        # telemetry order as the silent errors but one ordinary replay notice.
        for exhausted, first in product((True, False), ("text", "short")):
            prefix = ["internal"] * 6 + (["replay"] if exhausted else [])
            self.check_prefix([*prefix, first])

    def test_compression_has_no_abandonment(self):
        for reasoning, mode in product((False, True), ("ordered", "ahead", "late", "buffered")):
            for aux, last in (("hit", "short"), ("short", "hit")):
                records, _ = attempt(aux, 3, reasoning)
                records[-1]["timing_excluded"] = True
                steps = self.steps(("hit", last), reasoning)
                self.exercise([(encode(records), []), *steps], reasoning, mode, 2 if last == "hit" else None)
                self.exercise(steps, reasoning, mode, 1 if last == "hit" else None)

    def test_internal_failures_cannot_claim_a_stream_replay(self):
        for failure, cut in product(("internal", "server"), ("cut", "interrupted", "overload")):
            for count in (1, 2):
                self.check_singles(["tool", failure, *([cut] * count)])

    def test_connection_exhaustion_changes_ownership_of_the_plain_notice(self):
        # Both histories emit plain, framed, framed. In the second, the
        # first frame belongs to the cut and the last response is ahead.
        prefix = ["tool"] + ["internal"] * 6
        for reasoning, exhausted in product((True, False), repeat=2):
            with self.subTest(reasoning=reasoning, exhausted=exhausted):
                failures = ["replay", "partial"] if exhausted else ["cut"]
                steps = self.steps([*prefix, *failures, "hit", "hit"], reasoning, native=True)
                steps[-2:] = [(records, messages[:-1]) for records, messages in steps[-2:]]
                if exhausted:
                    steps[-1] = (steps[-1][0], [])
                self.exercise(steps, reasoning, "ahead", None if exhausted else len(steps) - 1)

    def test_responses_http_errors_share_the_transport_budget(self):
        for failure in ("timeout", "conflict"):
            for suffix in (["cut"], ["internal"] * 5 + ["replay"], ["conflict", "timeout", "interrupted"]):
                prefix = ["tool", failure, *suffix]
                self.check_singles(prefix)
                self.check_prefix(prefix, native=True)

    def test_escalation_and_nested_invalid_responses(self):
        # After a tool, the adapter hides MAX_TOKENS. Escalation and each
        # subsequent invalid response emit one ordinary retry. Streamed
        # thought fragments and provider usage can arrive independently.
        for reasoning, mode in product((False, True), ("ordered", "ahead", "late", "buffered")):
            for history, expected in (
                (("hit", "bare", "unmetered"), None),
                (("hit", "internal", "bare", "hit", "unmetered"), None),
                (("hit", "timeout", "bare", "hit", "unmetered"), None),
                (("hit", "bare", "hit"), None),
                (("hit", "bare", "hit", "hit"), 4 if reasoning else None),
                # A zero count fits either an empty nested abandonment or
                # unmetered escalation after a restart. A leading completion
                # cannot decide between them. A further retry can.
                (("hit", "empty", "hit", "hit"), None),
                (("hit", "empty", "hit", "hit", "hit"), 5),
                (("hit", "unmetered", "empty", "hit", "hit"), 5),
                (("hit", "unmetered", "conflict", "empty", "hit", "hit"), 6),
                (("hit", "unmetered", "empty", "short", "hit"), None),
            ):
                with self.subTest(history=history, reasoning=reasoning, mode=mode):
                    steps = self.steps(("tool", *history), reasoning, native=True)
                    steps[1:] = [(records, messages[:-1]) for records, messages in steps[1:]]
                    self.exercise(steps, reasoning, mode, expected)
                    self.exercise([*steps[:-1], (steps[-1][0], [])], reasoning, mode, None)

            # The same four notices and counts as hit/empty/hit/hit can
            # be an outer retry and restart, an unmetered escalation and
            # just one nested retry, with the next completion already on disk.
            steps = self.steps(("tool", "hit", "unmetered", "hit", "hit"), reasoning, native=True)
            steps[2:] = [(records, messages[:-1]) for records, messages in steps[2:]]
            self.exercise([*steps[:-1], (steps[-1][0], [])], reasoning, mode, None)
            self.exercise(steps, reasoning, mode, 4)

    def test_auxiliary_record_does_not_erase_a_pending_main_completion(self):
        for reasoning in (False, True):
            first, messages = attempt("hit", 1, reasoning)
            second, more = attempt("hit", 2, reasoning)
            extra = dict(second[-1], execution_id="aux", timing_excluded=True)
            records = [*second[:-1], extra, second[-1]]
            self.exercise([(encode(first), messages), (encode(records), more)], reasoning, "ahead", 1)

    def test_exhausted_replays_before_empty_or_further_exhaustion(self):
        exhausted = ["internal"] * 6 + ["replay"]
        for suffix in (["empty"], exhausted, ["cut"], ["internal", "interrupted"]):
            prefix = ["tool", *exhausted, *suffix]
            self.check_prefix(prefix, native=True)
            self.check_singles(prefix)

    def test_capacity_waits_and_payload_recovery(self):
        backoff = ["silent"] * 6 + ["backoff"]
        for prefix in (
            ["media", "keep"],
            ["media", "cut"],
            [*backoff, "media"],
            [*backoff, *(["internal"] * 6), "replay"],
            [*(["silent"] * 9), "replay"],
            [*(["silent"] * 9), "limited", "interrupted"],
        ):
            self.check_singles(prefix)

    def check_singles(self, prefix):
        for reasoning, mode, first in product(
            (False, True), ("ordered", "ahead", "late", "buffered"), ("short", "hit")
        ):
            steps = self.steps((*prefix, first, "hit"), reasoning, native=True)
            steps[-2:] = [(records, messages[:-1]) for records, messages in steps[-2:]]
            with self.subTest(prefix=prefix, reasoning=reasoning, mode=mode, first=first):
                self.exercise([*steps[:-1], (steps[-1][0], [])], reasoning, mode, None)
                self.exercise(steps, reasoning, mode, len(steps) - 1 if first == "hit" else None)

    def test_mixed_failures(self):
        for prefix in (
            ("internal", "cut"),
            ("internal", "replay", "partial"),
            ("internal", "replay", "cut", "limited"),
            ("silent", "replay", "backoff", "overload"),
            ("backoff", "internal", "replay", "short"),
            ("internal", "limited", "replay", "text"),
            ("tool", "internal", "replay", "short"),
            ("tool", "replay", "text"),
            ("replay", "interrupted", "short"),
        ):
            # Supply the native session binding for the connection failure.
            # Without it the first bare notice can also belong to a replay.
            self.check_prefix(prefix, native=prefix == ("internal", "cut"))

    def test_sparse_disconnect_or_recovery_before_a_partial_stream(self):
        # Plain, framed, plain, framed has two readings. A silent failure,
        # a disconnect and two outer hits, or recovery, a partial disconnect
        # and two nested retries of which only the second emitted thinking.
        for mode in ("ordered", "ahead", "late", "buffered"):
            steps = self.steps(("internal", "cut", "hit", "hit"), True)
            steps[-1] = (steps[-1][0], steps[-1][1][:-1])
            self.exercise(steps, True, mode, None)
            self.exercise(steps, False, mode, 3)

    def test_provider_directed_silent_retry(self):
        for failure in ("override", "payload"):
            for prefix in (["tool", failure], ["tool", failure, "partial"], [failure] * 6 + ["replay"]):
                self.check_prefix(prefix, native=True)
                self.check_singles(prefix)
            for mode in ("ordered", "ahead", "late", "buffered"):
                steps = self.steps(("tool", failure, "empty", "hit", "text"), True, native=True)
                # A productive response is on disk before its text is delivered.
                steps[-1] = (steps[-1][0], [])
                self.exercise(steps, False, mode, None)

    def test_interleaved_child_and_auxiliary_executions(self):
        for kind, offset, reasoning in product(("child", "aux", "classifier"), range(3), (True, False)):
            with self.subTest(kind=kind, offset=offset, reasoning=reasoning):
                first, messages = attempt("hit", 1, reasoning)
                extra, noise = attempt("hit", 2, reasoning)
                second, more = attempt("hit", 3, reasoning)
                if kind == "child":
                    for event in extra:
                        event["subagentId" if "phase" in event else "subagent_id"] = "child"
                        event["promptId" if "phase" in event else "prompt_id"] = "other"
                    extra.append({"event.name": "qwen-code.tool_call", "parent_call_id": "parent"})
                    messages.extend(dict(msg, parent_tool_use_id="parent") for msg in noise)
                else:
                    extra[-1]["timing_excluded" if kind == "aux" else "permission_classifier"] = True
                first[offset:offset] = extra
                steps = [(encode(first), messages), (encode(second), more)]
                self.exercise([(encode(first), messages), (encode(second), [])], reasoning, "ahead", None)
                self.exercise(steps, reasoning, "ahead", 1)

    def test_silent_capacity_wait_does_not_take_a_stream_notice(self):
        for reason, status in (("service_unavailable", 503), ("overloaded", 529)):
            for reasoning in (True, False):
                records, _ = attempt("silent", 10, reasoning)
                records[1].update(failure_reason=reason, status_code=status)
                steps = self.steps(("cut", "hit", "hit"), reasoning, native=True)
                steps[-2:] = [(events, messages[:-1]) for events, messages in steps[-2:]]
                self.exercise([(encode(records), []), *steps], reasoning, "ahead", 3)

    def test_numbered_wait_cannot_hide_a_later_cut_or_interruption(self):
        # The partial stream or interruption has its own notice. The
        # nonqualifying record after the two hits is ahead of stdout.
        for failure, reasoning in product(("partial", "interrupted"), (True, False)):
            steps = self.steps(("backoff", failure, "hit", "hit", "short"), reasoning, native=True)
            steps[2:4] = [(records, messages[:-1]) for records, messages in steps[2:4]]
            steps[-1] = (steps[-1][0], [])
            self.exercise(steps, reasoning, "ahead", 3)
            steps[3] = (steps[3][0], [])
            self.exercise(steps, reasoning, "ahead", None)

    def test_fresh_frames_distinguish_retries_from_restarts(self):
        for frame in (
            "message_start",
            "content_block_start",
            "content_block_delta",
            "content_block_stop",
            "message_delta",
            "message_stop",
        ):
            with self.subTest(frame=frame):
                steps = self.steps(("override", "hit", "hit"), False, native=True)
                for i in (1, 2):
                    events, messages = steps[i]
                    event = dict(type=frame)
                    if frame == "content_block_start":
                        event["content_block"] = dict(type="thinking", thinking="")
                    elif frame.endswith("_delta"):
                        event["delta"] = {}
                    activity = dict(type="stream_event", session_id=SESSION, event=event)
                    steps[i] = (events, [activity, messages[-2]])
                self.exercise(steps, False, "ahead", 2)
                # No output on the second request leaves the restart possible.
                steps[-1][1].pop(0)
                self.exercise(steps, False, "ahead", None)

    def test_payload_recovery_and_silent_retry_can_be_identical(self):
        for reasoning in (True, False):
            # A recovered request and a partial cut can produce the same
            # notices as a silent connection failure, a cut and two hits
            # when the next response is already on disk.
            steps = self.steps(("payload", "cut", "hit", "hit"), reasoning, native=True)
            steps[-2:] = [(records, messages[:-1]) for records, messages in steps[-2:]]
            self.exercise(steps, reasoning, "ahead", None)

    def test_shared_snapshot(self):
        state = dict(session=SESSION, model=MODEL)
        limits = OutputLimitGuard(state, CAP, MODEL)
        guard = RetryGuard(state, limits)
        steps = self.steps(("hit", "hit"), True)
        self.file.write_text("".join(records for records, _ in steps))
        with patch("retry_guard.json.loads", wraps=json.loads) as parse:
            for _, messages in steps:
                for msg in messages:
                    guard.observe(msg)
            self.assertTrue(guard.confirmed())
            self.assertTrue(limits.confirmed())
            self.assertEqual(parse.call_count, 6)

    def test_single_retries_and_unresolved_replays(self):
        for reasoning, mode in product((False, True), ("ordered", "ahead", "late", "buffered")):
            # Escalation and its nested invalid response have no restart.
            for first in ("short", "hit"):
                steps = self.steps((first, "hit"), reasoning)
                singles = [(records, messages[:-1]) for records, messages in steps]
                self.exercise(singles, reasoning, mode, 1 if first == "hit" else None)

            # Two replays or two silent errors and an empty abandonment?
            # Early records cannot settle ownership of the two bare notices.
            steps = self.steps(("internal", "internal", "empty", "hit", "hit"), reasoning)
            self.exercise([*steps[:-1], (steps[-1][0], [])], reasoning, mode, None)

    def test_duplicate_while_next_completion_is_pending(self):
        for reasoning, mode in product((False, True), ("ordered", "ahead", "late", "buffered")):
            first, messages = attempt("hit", 1, reasoning)
            second, more = attempt("hit", 2, reasoning)
            for duplicate in (first, first[-1:], first[1:2]):
                for index in (1, 2):
                    repeated = second[:index] + duplicate + second[index:]
                    with self.subTest(reasoning=reasoning, mode=mode, index=index, duplicate=duplicate):
                        self.exercise(
                            [(encode(first), messages), (encode(repeated), more)], reasoning, mode, 1
                        )

    def test_incomplete_or_child_evidence(self):
        for reasoning in (False, True):
            first, messages = attempt("hit", 1, reasoning)
            second, more = attempt("hit", 2, reasoning)
            child = [*second[:-1], dict(second[-1], subagent_id="child")]
            orphan, _ = attempt("internal", 3, reasoning)
            for records in (first + child, orphan[::2] + first + second):
                self.exercise([(encode(records), messages + more)], reasoning, "ahead", None)

    def test_interleavings(self):
        # The oracle uses the worker's actions alone. No notice counts, file
        # ordering or guard state enter into the expected stopping position.
        barriers = (
            "cut",
            "overload",
            "partial",
            "interrupted",
            "empty",
            "backoff",
            "limited",
            "silent",
            "keep",
            "tool",
            "text_tool",
            "text",
            "short",
        )
        histories = [
            *((a, b, "hit", "hit") for a, b in product(barriers, repeat=2)),
            *(("hit", b, "hit", "hit") for b in barriers),
            ("partial", "empty", "silent", "silent", "backoff", "hit", "hit"),
            ("backoff", "limited", "cut", "empty", "short", "hit", "hit"),
            ("backoff", "overload", "short", "hit", "hit"),
            ("discard", "discard", "hit", "hit"),
            ("hit", "discard", "hit", "hit"),
        ]
        for reasoning, actions in product((False, True), histories):
            hits = {"hit"} if reasoning else {"hit", "discard"}
            stop = next(i for i in range(1, len(actions)) if set(actions[i - 1 : i + 1]) <= hits)
            steps = []
            for i, action in enumerate(actions[: stop + 1], 1):
                records, messages = attempt(action, i, reasoning)
                steps.append((encode(records), messages))
            for mode in ("ordered", "ahead", "late", "buffered"):
                with self.subTest(reasoning=reasoning, actions=actions, mode=mode):
                    self.exercise(steps, reasoning, mode, stop)
                    if mode in ("late", "buffered"):
                        # Identical file, but the last attempt never announces abandonment.
                        self.exercise([*steps[:-1], (steps[-1][0], [])], reasoning, mode, None)

    def test_incomplete_request_cannot_borrow_future_completions(self):
        for reasoning, fault in product((False, True), ("end", "api", "status", "cause", "id", "start")):
            with self.subTest(reasoning=reasoning, fault=fault):
                if fault in ("cause", "id", "start"):
                    actions = ("backoff", "limited", "cut", "short", "hit", "hit")
                else:
                    actions = ("hit", "hit", "hit")
                steps = []
                for i, action in enumerate(actions, 1):
                    records, messages = attempt(action, i, reasoning)
                    if action == "cut" or (i == 1 and action == "hit"):
                        if fault == "status":
                            records[-1]["status_code"] = 200.0
                        elif fault == "id":
                            del records[-1]["execution_id"]
                        elif fault == "start":
                            records[0]["executionId"] = "other"
                        else:
                            del records[1 if fault == "end" else 2 :]
                    steps.append((encode(records), messages if i < len(actions) else []))
                self.exercise(steps, reasoning, "ahead", None)

    def test_cli_disconnect_empty_and_backoff(self):
        repo = self.home / "repo"
        test_repos.initialize(repo, with_file=True)
        worker = self.home / "worker"
        brief = self.home / "brief"
        brief.write_text("Offline fixture")
        worker.write_text(
            f"#!{sys.executable} -IB\n"
            + """
import json, time
from pathlib import Path
path, steps = json.loads(Path.home().joinpath('events').read_text())
Path('example.py').write_text('partial')
for records, messages in steps:
    with open(path, 'a') as f:
        f.write(records)
    for msg in messages:
        print(json.dumps(msg), flush=True)
time.sleep(3)
"""
        )
        worker.chmod(0o700)
        for reasoning, outcome in ((True, "reasoning_only"), (False, "output_limit")):
            actions = ["partial", "empty"]
            if reasoning:
                actions.extend(["silent", "silent", "backoff"])
            actions.extend(["hit", "hit"])
            steps = [("", [dict(type="system", subtype="init", model=MODEL, session_id=SESSION)])]
            for i, action in enumerate(actions, 1):
                records, messages = attempt(action, i, reasoning)
                steps.append((encode(records), messages))
            path = (
                self.home
                / "projects"
                / re.sub("[^A-Za-z0-9]", "-", str(repo))
                / "chats"
                / f"{SESSION}.telemetry.json"
            )
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("")
            (self.home / "events").write_text(json.dumps((str(path), steps)))
            (repo / "example.py").write_text("before")
            result = subprocess.run(
                [
                    sys.executable,
                    "-IB",
                    run.__file__,
                    brief,
                    "--model",
                    MODEL,
                    "--launcher",
                    worker,
                    "--verified-output-limit",
                    str(CAP),
                ],
                cwd=repo,
                capture_output=True,
                text=True,
                timeout=12,
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            final = json.loads(result.stdout.splitlines()[-1])
            self.assertEqual(final["event"], "attention")
            self.assertEqual(final["changed_paths"], ["example.py"])
            self.assertTrue(final["reason"].startswith(outcome), final)
