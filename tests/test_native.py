"""Synthetic standalone headless telemetry. Never launch a client or use a real native home."""

import io
import json
import os
import re
import time
import uuid
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import accounting
import native
import run
from test_stream import StreamFixture, completion, init, retry


class NativeTest(StreamFixture):
    def setUp(self):
        super().setUp()
        self.home = self.home.resolve()
        self.root = self.home / "checkout"
        self.root.mkdir()
        self.base = self.home / ".qwen"
        environment = patch.dict(os.environ, QWEN_HOME=str(self.base), QWEN_RUNTIME_DIR="")
        environment.start()
        self.addCleanup(environment.stop)
        self.prompt = self.session + "########0"
        self.state = dict(
            session=self.session,
            model="local",
            qwen_started=100,
            qwen_s=10,
            launched=True,
            usage={"partial": []},
        )
        self.evidence = native.Evidence(self.root)
        self.evidence.changed = set()
        self.events = []

    def lifecycle(self, start, end, outcome="success", **fields):
        key = str(uuid.uuid4())
        kind = "request"
        base = dict(
            {"event.name": kind + "_lifecycle"},
            v=1,
            kind=kind,
            sessionId=self.session,
            executionId=key,
            startedAt=start,
            **fields,
        )
        self.events.append(dict(base, phase="started"))
        if end:
            self.events.append(
                dict(
                    base,
                    phase="ended",
                    endedAt=end,
                    outcome=outcome,
                )
            )
        return key

    def response(self, **override):
        key = self.lifecycle(101000, 102000, model="local", promptId=self.prompt)
        event = dict(
            {"event.name": "qwen-code.api_response"},
            execution_id=key,
            prompt_id=self.prompt,
            model="local",
            status_code=200,
            input_token_count=30,
            output_token_count=20,
            total_token_count=50,
            thoughts_token_count=5,
            duration_ms=980,
            generation_ms=500,
        )
        event.update(override)
        self.events.append(event)
        return event

    def tool(self, name, target, when, outcome="success", chars=2, *, results=None, **options):
        key = str(uuid.uuid4())
        args = {"command" if name == "run_shell_command" else "file_path": target, **options}
        self.evidence.observe(dict(id=key, input=args), name)
        if results is None:
            results = (outcome != "success",)
        for error in results:
            self.evidence.observe(dict(tool_use_id=key, is_error=error), None)
        self.events.append(
            dict(
                {"event.name": "qwen-code.tool_call"},
                call_id=key,
                function_name=name,
                started_at_ms=when - 100,
                duration_ms=100,
                function_args={"private": "DO-NOT-COPY"},
                prompt_id=self.prompt,
                tool_type="native",
                status=outcome,
                execution_status=outcome,
                success=outcome == "success",
                metadata=dict(model_added_chars=chars, model_removed_chars=0),
            )
        )
        return key

    def write(self, **override):
        folder = self.base / "projects" / re.sub("[^a-zA-Z0-9]", "-", str(self.root)) / "chats"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / (self.session + ".telemetry.json")
        row = dict(
            type="system",
            subtype="ui_telemetry",
            sessionId=self.session,
            cwd=str(self.root),
            version="0.32.0",
            timestamp=datetime.fromtimestamp(109, timezone.utc).isoformat(timespec="milliseconds"),
        )
        row.update(override)
        path.write_text(
            "".join(
                json.dumps(dict(row, uuid=str(uuid.uuid4()), systemPayload=dict(uiEvent=e))) + "\n"
                for e in self.events
            )
        )
        path.chmod(0o600)
        return path

    def measure(self, finished=True):
        return self.evidence.measure(self.state, time.monotonic() + 5, finished)

    def test_per_response_peak_wait_and_terminal_outcomes(self):
        one = self.response(ttft_ms=250, cached_content_token_count=22)
        self.events.append(one.copy())
        self.response(input_token_count=180, total_token_count=200, ttft_ms=0)
        self.write()
        totals = accounting.totals([dict(self.state, native=self.measure())])
        self.assertEqual(totals["peak_context"], 200)
        self.assertFalse(totals["context_partial"])
        self.assertNotIn("peak_utilization", totals)
        self.assertEqual(totals["ttft"], dict(mean_ms=125, responses=2, partial=False))
        self.assertEqual(totals["request_failures"], 0)
        for outcome in ("error", "cancelled", "interrupted"):
            self.lifecycle(103000, 104000, outcome, model="local", promptId=self.prompt)
        self.events.append(self.events[-1].copy())
        self.lifecycle(104000, None, model="local", promptId=self.prompt)
        self.write()
        result = self.measure(False)
        self.assertEqual((result["request_failures"], result["request_interruptions"]), (1, 2))
        self.assertTrue(result["outcomes_partial"])
        self.assertTrue(result["context_partial"])
        self.assertNotIn("compactions", result)
        self.assertNotIn("retry_notices", result)

    def test_failed_request_union_and_rate_ignore_replays_and_interruptions(self):
        self.response()
        for start, end, outcome in (
            (103000, 106000, "error"),
            (102000, 104000, "error"),
            (103100, 103200, "error"),
            (107000, 107500, "error"),
            (107500, 107500, "error"),
            (108000, 109000, "cancelled"),
            (100000, 100500, "interrupted"),
        ):
            self.lifecycle(start, end, outcome, model="local", promptId=self.prompt)
            self.events.extend(self.events[-2:])
        self.write()
        metrics = accounting.totals([dict(self.state, native=self.measure())])
        self.assertEqual(metrics["inference_requests"], 8)
        self.assertEqual(metrics["request_successes"], 1)
        self.assertEqual(metrics["request_failures"], 5)
        self.assertEqual(metrics["request_interruptions"], 2)
        self.assertFalse(metrics["outcomes_partial"])
        self.assertEqual(metrics["failure_pct"], 500 / 6)
        self.assertEqual(
            metrics["failure_time"], dict(failures=5, seconds=4.5, worker_s=10, pct=45, partial=False)
        )

    def test_unmatched_ends_missing_boundaries_and_conflicts_are_not_failures(self):
        self.response()
        self.events[1]["outcome"] = "error"  # Contradicts the successful API response.
        for field in ("start", "startedAt", "endedAt", "outcome", "mismatch"):
            self.lifecycle(102000, 102300, "error", model="local", promptId=self.prompt)
            if field == "start":
                self.events.pop(-2)
            elif field == "mismatch":
                self.events[-1]["startedAt"] += 1
            else:
                del self.events[-1][field]
        self.lifecycle(104000, None, model="local", promptId=self.prompt)
        self.write()
        observed = self.measure(False)
        self.assertNotIn("request_failures", observed)
        self.assertNotIn("failed_ms", observed)
        self.lifecycle(106000, 106100, "error", model="local", promptId=self.prompt)
        self.lifecycle(106200, 106300, "success", model="local", promptId=self.prompt)
        self.write()
        metrics = accounting.totals([dict(self.state, native=self.measure(False))])
        self.assertEqual(metrics["failure_pct"], 50)
        self.assertTrue(metrics["outcomes_partial"])
        self.assertEqual(
            metrics["failure_time"], dict(failures=1, seconds=0.1, worker_s=10, pct=1, partial=True)
        )
        self.assertNotIn("peak_context", metrics)
        self.events.append(dict(self.events[-1], outcome="error"))
        self.write()
        self.assertTrue(self.measure()["unavailable"])

    def test_interruptions_alone_cannot_establish_a_failure_rate(self):
        self.lifecycle(101000, 102000, "cancelled", model="local", promptId=self.prompt)
        self.write()
        totals = accounting.totals([dict(self.state, native=self.measure())])
        self.assertEqual(totals["request_interruptions"], 1)
        self.assertNotIn("failure_pct", totals)
        self.assertEqual(totals["failure_time"]["seconds"], 0)

    def test_context_and_ttft_are_independent_of_throughput(self):
        self.response(ttft_ms=1001, generation_ms=None)
        self.response(input_token_count=900, total_token_count=3000, ttft_ms=200)
        self.response(input_token_count=False, total_token_count=20, ttft_ms=-1)
        self.response(input_token_count=0, total_token_count=20, ttft_ms=True)
        self.write()
        result = self.measure()
        self.assertEqual(result["peak_context"], 50)
        self.assertTrue(result["context_partial"])
        self.assertEqual((result["ttft_ms"], result["ttft_responses"]), (200, 1))
        self.assertTrue(result["ttft_partial"])
        self.assertEqual(result["generation_responses"], 3)

    def test_conflicting_optional_fields_preserve_established_usage(self):
        response = self.response(ttft_ms=17)
        self.events.append(dict(response, ttft_ms=19, input_token_count=50, total_token_count=70))
        self.write()
        result = self.measure()
        self.assertNotIn("peak_context", result)
        self.assertNotIn("ttft_ms", result)
        self.assertEqual(result["generation_tokens"], 20)
        self.assertEqual(result["usage"]["matched_reasoning"], 5)
        self.assertEqual(result["retry_notices"], 0)
        self.assertNotIn("compactions", result)

    def test_auxiliary_does_not_establish_compaction_or_inflate_peak(self):
        self.response(ttft_ms=15)
        self.response(input_token_count=400, total_token_count=420, timing_excluded=True, ttft_ms=500)
        self.write()
        result = self.measure()
        self.assertEqual(result["peak_context"], 50)
        self.assertEqual(result["ttft_ms"], 15)
        self.assertEqual((result["generation_tokens"], result["generation_ms"]), (20, 500))
        self.assertNotIn("auxiliary_ms", result)
        self.assertEqual(result["request_successes"], 2)
        self.assertNotIn("compactions", result)
        self.response(timing_excluded=True)
        self.write()
        self.assertNotIn("auxiliary_ms", self.measure())

    def test_headless_notices_survive_missing_sidecar_without_counting_replays(self):
        startup = dict(init("local"), uuid=self.session, cwd=str(Path.cwd()), qwen_code_version="0.32.0")
        startup["contextWindowSize"] = 1000  # Unverified hint, outside the supported init contract.
        notice = dict(
            type="system",
            subtype="chat_compressed",
            uuid=str(uuid.uuid4()),
            data=dict(
                triggerReason="repetitive_tool_calls",
                originalTokenCount=1623,
                newTokenCount=361,
                newTokenCountIsEstimated=True,
                detail="DO-NOT-COPY",
            ),
        )
        restart = retry()
        message_id = str(uuid.uuid4())
        assistant = dict(
            type="assistant",
            uuid=message_id,
            message=dict(
                id=message_id,
                model="local",
                content=[],
                usage=dict(input_tokens=70, output_tokens=30, total_tokens=100),
            ),
        )
        events = [
            startup,
            assistant,
            restart,
            notice,
            notice,
            restart,
            dict(notice, uuid=str(uuid.uuid4()), parent_tool_use_id="child"),
            completion(usage=dict(input_tokens=1000, output_tokens=100, total_tokens=1100)),
            retry(),
        ]
        lines = list(map(self.line, events))
        lines.insert(2, json.dumps(dict(retry(), session_id="other")) + "\n")
        batch, error, _ = self.run_batch(self.worker(lines), self.batch_args())
        self.assertIsNone(error)
        metrics = accounting.totals([batch.state])
        self.assertNotIn("DO-NOT-COPY", json.dumps(batch.state))
        self.assertNotIn("peak_context", metrics)
        self.assertNotIn("peak_utilization", metrics)
        self.assertEqual(metrics["usage"]["output"], 100)
        self.assertEqual(metrics["retry_notices"], 1)
        self.assertEqual(metrics["fallback_notices"], 0)
        compact = metrics["compactions"]
        self.assertEqual((compact["successes"], compact["reduction"]), (1, 1262))
        self.assertTrue(compact["estimated"] and compact["partial"])
        self.assertNotIn("failed", compact)
        self.assertNotIn("duration", compact)

    def test_compaction_gaps_do_not_affect_retry_coverage(self):
        restart = dict(retry(), session_id=self.session)
        notice = dict(retry(), session_id=self.session, subtype="chat_compressed")
        data = dict(triggerReason="stalled_tool_calls", originalTokenCount=99, newTokenCount=45)
        for msg in (
            restart,
            dict(notice, data=None),
            dict(notice, data=data),
            dict(notice, data=dict(data, newTokenCount=42)),
            dict(notice, data=data),
        ):
            self.evidence.observe_notice(msg)
        result = self.measure()
        self.assertEqual(result["retry_notices"], 1)
        self.assertFalse(result["notices_partial"])
        self.assertNotIn("compactions", result)

    def test_retry_notices_do_not_infer_retries_from_fallback_or_malformed_data(self):
        restart = retry()
        conflict = dict(restart, data=dict(reason="model_fallback"))
        for msg in (
            restart,
            conflict,
            restart,
            retry(reason="model_fallback"),
            dict(retry(), data=None),
            dict(retry(), subtype="chat_compressed", data=dict(triggerReason="manual")),
            dict(
                retry(),
                subtype="chat_compressed",
                data=dict(triggerReason="stalled_tool_calls", originalTokenCount=True, newTokenCount=5),
            ),
        ):
            self.evidence.observe_notice(dict(msg, session_id=self.session))
        result = {}
        self.evidence.stream_metrics(result, False)
        self.assertEqual(result["retry_notices"], 0)
        self.assertEqual(result["fallback_notices"], 1)
        self.assertTrue(result["notices_partial"])
        metrics = accounting.totals([dict(self.state, native=result)])
        self.assertEqual(metrics["compactions"]["successes"], 1)
        self.assertNotIn("reduction", metrics["compactions"])

    def test_join_and_partial_independent_of_effort(self):
        self.state["usage"]["output"] = 60
        event = self.response()
        self.events.extend([event.copy(), self.events[0].copy()])
        self.response(generation_ms=0, thoughts_token_count=0)
        del self.response(thoughtsTokenCount=5)["thoughts_token_count"]
        self.write()
        observed = self.measure()
        totals = accounting.totals([dict(self.state, native=observed)])
        self.assertEqual(totals["inference_requests"], 3)
        self.assertEqual(totals["usage"]["reasoning"], 10)
        self.assertEqual(totals["usage"]["reasoning_source"], "native-reported")
        self.assertEqual(totals["usage"]["matched_output"], 60)
        self.assertEqual(totals["generation_tps"], 40)
        self.assertTrue(totals["generation_coverage"]["partial"])
        self.assertEqual(totals["effective_tps"], 6)
        self.assertFalse(totals["effective_coverage"]["partial"])
        self.assertEqual(observed["edit"], "none")
        del event["thoughts_token_count"]
        self.events.pop(3)
        self.write()
        counts = accounting.totals([dict(self.state, native=self.measure())])["usage"]
        self.assertIn("matched_output", counts["partial"])
        self.assertEqual((counts["matched_output"], counts["matched_reasoning"]), (40, 5))

    def test_session_checkout_prompt_model_and_execution_boundaries(self):
        event = self.response()
        for fields in (
            dict(sessionId="other"),
            dict(cwd=str(self.root) + "-other"),
            dict(version="unknown"),
            dict(timestamp="1970-01-01T00:00:20.000Z"),
        ):
            self.write(**fields)
            self.assertTrue(self.measure()["unavailable"])
        for field in (
            "model",
            "prompt_id",
            "execution_id",
            "status_code",
            "subagent_id",
            "permission_classifier",
        ):
            self.events[-1] = dict(event, **{field: str(uuid.uuid4())})
            self.write()
            self.assertNotIn("generation_ms", self.measure())
        self.events[-1] = event
        self.events.append(dict(event, thoughts_token_count=9))
        self.write()
        self.assertTrue(self.measure()["unavailable"])
        self.events.pop()
        self.events[1]["outcome"] = "cancelled"
        self.write()
        obs = self.measure(False)
        self.assertEqual(obs["inference_requests"], 1)
        self.assertNotIn("generation_ms", obs)
        self.events[0]["startedAt"] = 90000
        self.write()
        self.assertTrue(self.measure()["unavailable"])

    def test_no_unsafe_or_unbounded_reads(self):
        self.assertTrue(self.measure()["unavailable"])
        self.response()
        path = self.write()
        for data in (b"{", b'{"type":"system","type":"system"}\n', b"[]\n", b"\xff\n"):
            path.write_bytes(data)
            self.assertTrue(self.measure()["unavailable"])
        self.write()
        self.assertTrue(self.evidence.measure(self.state, 0, True)["unavailable"])
        path.chmod(0o644)
        self.assertTrue(self.measure()["unavailable"])
        path.chmod(0o600)
        other = path.with_suffix(".other")
        other.hardlink_to(path)
        self.assertTrue(self.measure()["unavailable"])
        path.unlink()
        path.symlink_to(other)
        self.assertTrue(self.measure()["unavailable"])
        self.state["session"] = "../other"
        self.assertTrue(self.measure()["unavailable"])

    def test_evidence_for_edit_and_qa_survives_missing_generation(self):
        self.response(generation_ms=None, thoughts_token_count=None)
        self.tool("edit", "file", 102200, "error")
        self.tool("write_file", "file", 102300, chars=0)
        self.tool("edit", "probe", 102400)
        self.tool("write_file", str(self.home / "private"), 102500)
        self.tool("edit", str(self.root / "file"), 103000)
        self.evidence.retained({"file": "before"}, {"file": "after"})
        for command, outcome in (
            ("make qa", "success"),
            ("/usr/bin/make qa", "error"),
            ("make qa", "cancelled"),
            ("make qa | tail", "success"),
            ("make qa && false", "error"),
            ("false; make qa", "success"),
            ("ls", "error"),
        ):
            self.tool("run_shell_command", command, 104000, outcome)
        self.write()
        observed = self.measure()
        self.assertNotIn("DO-NOT-COPY", json.dumps(observed))
        self.assertNotIn("make qa", json.dumps(observed))
        self.assertNotIn("generation_ms", observed)
        self.assertEqual(observed["edit"], dict(candidate_s=2, target="file", order_clear=False))
        self.assertEqual(
            observed["qa"], dict(executed=3, passed=1, failed=1, interrupted=1, ambiguous=3, partial=True)
        )
        self.evidence.results.clear()
        incomplete = self.measure(False)
        self.assertNotIn("edit", incomplete)
        self.assertEqual(incomplete["qa"]["passed"], 0)
        self.assertEqual(observed["qa_ambiguity"], {"command": 3})
        self.assertEqual(incomplete["qa_ambiguity"], {"command": 3, "unclear_result": 2})

    def test_qa_ambiguity_preserves_outcomes_and_explains_each_gap_once(self):
        self.response()
        self.tool(native.SHELL, "/usr/bin/make qa", 103000)
        self.tool(native.SHELL, "gmake qa", 103100, "error")
        self.tool(native.SHELL, "make qa", 103200, "cancelled")
        self.write()
        self.assertNotIn("qa_ambiguity", self.measure())

        # An unsupported form in the wrong directory with no record still counts once.
        self.tool(native.SHELL, "make qa | secret-pipe", 104000, directory="secret-folder")
        self.events.pop()
        self.tool(native.SHELL, "make qa", 104000, is_background=True)
        self.tool(native.SHELL, "make qa | secret-pipe", 104000)
        self.tool(native.SHELL, "make qa", 104000, results=())
        self.events.pop()
        self.tool(native.SHELL, "make qa", 104000)
        self.events[-1]["success"] = False  # Internally inconsistent native record.
        self.tool(native.SHELL, "make qa", 104000, results=(False, False))
        self.tool(native.SHELL, "make qa", 104000, "error", results=(False,))
        self.events.append(self.events[-1].copy())
        self.write()
        observed = self.measure()
        self.assertNotIn("secret-", json.dumps(observed))
        self.assertEqual(
            observed["qa_ambiguity"],
            dict(context=2, command=1, unmatched_tool=2, unclear_result=1, conflict=1),
        )
        self.assertEqual(
            observed["qa"], dict(executed=5, passed=1, failed=1, interrupted=1, ambiguous=7, partial=True)
        )
        self.assertEqual(sum(observed["qa_ambiguity"].values()), observed["qa"]["ambiguous"])
        self.assertEqual(self.measure()["qa_ambiguity"], observed["qa_ambiguity"])
        self.events[-1].update(status="success", execution_status="success", success=True)
        self.write()
        disputed = self.measure()
        self.assertTrue(disputed["unavailable"])
        self.assertNotIn("qa_ambiguity", disputed)
        self.assertNotIn("qa", disputed)

    def test_qa_stream_result_must_be_unique_boolean_and_agree(self):
        self.response()
        for errors, reason in (
            ((), "unclear_result"),
            ((0,), "unclear_result"),
            ((False, True), "unclear_result"),
            ((True,), "conflict"),
            ((False,), None),
        ):
            with self.subTest(errors=errors):
                self.evidence = native.Evidence(self.root)
                self.tool(native.SHELL, "make qa", 103000, results=errors)
                self.write()
                self.events.pop()
                observed = self.measure()
                self.assertEqual(observed.get("qa_ambiguity"), {reason: 1} if reason else None)
                self.assertEqual(observed["qa"]["executed"], 1)
                self.assertEqual(observed["qa"]["passed"], int(reason is None))
                self.assertEqual(observed["qa"]["partial"], bool(reason))

    def test_opaque_operations_only_cast_doubt_through_first_completion(self):
        self.response()
        self.tool("edit", "file", 103000)
        self.evidence.retained({"file": "before"}, {"file": "after"})
        # Arrival order cannot establish execution order. Even a failed shell can write.
        for name in ("run_shell_command", "other_tool"):
            self.tool(name, "private", 104000, "error")
            for start in (102000, 102950, 103000, 103001, None):
                with self.subTest(name=name, start=start):
                    self.events[-1]["started_at_ms"] = start
                    self.write()
                    edit = self.measure(False)["edit"]
                    self.assertEqual(edit["candidate_s"], 2)
                    self.assertEqual(edit["order_clear"], start == 103001)
            self.events[-1]["started_at_ms"] = 103001
        self.tool("write_file", "second", 103000)
        self.evidence.retained({}, {"file": "after", "second": "new"})
        self.write()
        self.assertFalse(self.measure()["edit"]["order_clear"])

    def test_interrupted_edit_clock_is_independent_of_usage_coverage(self):
        self.response()
        self.tool("edit", "file", 103000)
        self.evidence.retained({"file": "before"}, {"file": "after"})
        self.lifecycle(104000, 105000, model="local", promptId=self.prompt)
        candidate = dict(candidate_s=2, target="file", order_clear=True)
        for auxiliary in (False, True):
            if auxiliary:
                self.response(timing_excluded=True)
            self.write()
            for total in (20, 40):
                self.state["usage"]["output"] = total
                observed = self.measure(False)
                self.assertEqual(observed["edit"], candidate)
                self.assertEqual(observed["missing_usage"], 1)
                self.assertEqual(observed["auxiliary_tokens"], 20 if auxiliary else 0)
                self.assertEqual(observed["generation_tokens"], 20)
                self.assertTrue(observed["partial"])

        # Excess native output still disqualifies the disputed generation sample.
        self.state["usage"]["output"] = 10
        observed = self.measure(False)
        self.assertNotIn("generation_tokens", observed)
        self.assertEqual(observed["edit"], candidate)

        # A missing or conflicting lifecycle start still defeats attribution.
        first = self.events.pop(0)
        self.write()
        self.assertNotIn("edit", self.measure(False))
        self.events.append(dict(first, startedAt=100500))
        self.write()
        self.assertNotIn("edit", self.measure(False))

    def edit_worker(self, *tail):
        self.root = Path.cwd()
        self.response()
        call = self.tool("edit", "tracked.py", 103000)
        tool = dict(type="tool_use", id=call, name="edit", input=dict(file_path="tracked.py"))
        result = dict(type="tool_result", tool_use_id=call, is_error=False)
        return self.worker(
            [
                self.line(
                    dict(init("local"), uuid=self.session, cwd=str(self.root), qwen_code_version="0.32.0")
                ),
                self.line(
                    dict(type="assistant", message=dict(id="a", content=[tool], usage=dict(output_tokens=16)))
                ),
                self.line(dict(type="user", message=dict(content=[result]))),
                *tail,
            ]
        )

    def edit_telemetry(self, root, session, start, end, deadline):
        self.events[0].update(startedAt=start)
        self.events[1].update(startedAt=start, endedAt=end)
        self.events[-1].update(started_at_ms=start, duration_ms=end - start)
        return self.events

    def test_repetition_stop_uses_only_completed_retained_edit_audit(self):
        repeat = dict(
            type="content_block_delta", index=0, delta=dict(type="thinking_delta", thinking="!" * 4096)
        )
        worker = self.edit_worker(self.line(dict(type="stream_event", event=repeat)))
        before = {"tracked.py": "old"}
        for after in ({"tracked.py": "new"}, before, None, run.Stop("incomplete audit")):
            with (
                self.subTest(after=after),
                patch("native._events", side_effect=self.edit_telemetry),
                patch.object(run.Batch, "audit", side_effect=[before, after]) as audit,
            ):
                batch, exc, _ = self.run_batch(worker, self.batch_args(investigate=False))
                self.assertIn("repet", str(exc).lower())
                self.assertIsNotNone(batch.cleaned_at)
                self.assertEqual(audit.call_count, 2)
                row = json.loads((self.home / "pass-1-1.json").read_bytes())
                self.assertEqual(row["outcome"], "repetitive_generation")
                edit = row["native"].get("edit")
                if after == {"tracked.py": "new"}:
                    self.assertEqual(edit["target"], "tracked.py")
                    self.assertGreaterEqual(edit["candidate_s"], 0)
                else:
                    self.assertIsNone(edit)

    def test_stop_reconciles_partial_sidecar_only_after_cleanup(self):
        worker = self.edit_worker()
        stop = self.home / "STOP"
        observe = run.Batch.observe_tools

        def request_stop(batch, msg, *args):
            observe(batch, msg, *args)
            if msg["type"] == "user":
                stop.touch()

        def telemetry(root, session, start, end, deadline):
            self.assertTrue(cleanup.called)
            self.assertTrue(audit.call_args.kwargs["stopping"])
            self.assertLessEqual(deadline - time.monotonic(), run.GRACE_S / 10)
            return self.edit_telemetry(root, session, start, end, deadline)

        for after in ({"tracked.py": "new"}, run.Stop("incomplete audit")):
            stop.unlink(missing_ok=True)
            with (
                patch.object(run.Batch, "observe_tools", request_stop),
                patch.object(run.Batch, "audit", side_effect=[{}, after]) as audit,
                patch.object(run, "cleanup", wraps=run.cleanup) as cleanup,
                patch("native._events", side_effect=telemetry) as read,
                patch("native._checkpoints") as checkpoints,
            ):
                batch, exc, _ = self.run_batch(worker, self.batch_args(investigate=False))
                self.assertEqual(str(exc), "stop requested")
                self.assertIsNotNone(batch.cleaned_at)
                read.assert_called_once()
                checkpoints.assert_not_called()
                row = json.loads((self.home / "pass-1-1.json").read_bytes())
                self.assertEqual(row["outcome"], "interrupted")
                self.assertEqual("edit" in row["native"], isinstance(after, dict))
                self.assertEqual(row["usage"]["output"], 16)
                totals = accounting.totals([row])
                self.assertEqual(totals["usage"]["output"], 20)
                self.assertEqual(totals["usage"]["matched_reasoning"], 5)
                self.assertIn("output", totals["usage"]["partial"])
                self.assertTrue(totals["inference_partial"])

    def test_stop_during_audit_cannot_restart_expired_grace(self):
        def audit(batch, checkpoint=None, **kwargs):
            if checkpoint:
                batch.cleaned_at -= run.GRACE_S  # simulate time spent auditing
                (self.home / "STOP").touch()
                batch.remaining()
            return {}

        args = self.batch_args(investigate=False)
        with patch.object(run.Batch, "audit", audit), patch("native.config._open_private") as read:
            batch, exc, _ = self.run_batch(self.edit_worker(), args)
            self.assertEqual(str(exc), "stop requested")
            self.assertEqual(batch.deadline, args.deadline)
            read.assert_not_called()
            self.assertTrue(batch.state["native"]["unavailable"])

    def test_no_measurement_when_cleanup_cannot_be_confirmed(self):
        cleanup = run.cleanup

        def unconfirmed(proc):
            cleanup(proc)
            raise run.Stop("unconfirmed cleanup")

        with patch.object(run, "cleanup", unconfirmed), patch("native._events") as read:
            batch, exc, _ = self.run_batch(self.edit_worker(), self.batch_args(investigate=False))
            self.assertEqual(str(exc), "unconfirmed cleanup")
            self.assertIsNone(batch.cleaned_at)
            read.assert_not_called()
            self.assertNotIn("native", batch.state)

    def test_runner_reads_once_after_worker_and_preserves_truncated_summary(self):
        self.root = Path.cwd()
        self.response()
        call = self.tool("run_shell_command", "make qa", 103000)
        path = self.write()
        msg = dict(init("local"), uuid=self.session, cwd=str(self.root), qwen_code_version="0.32.0")
        summary = "QA: 1 passed, 0 failed, 0 interrupted. 18 packages passed. " + "x" * 2400
        worker = self.worker(
            [
                self.line(msg),
                self.line(
                    dict(
                        type="assistant",
                        message=dict(
                            content=[
                                dict(
                                    type="tool_use",
                                    id=call,
                                    name="run_shell_command",
                                    input={"command": "make qa"},
                                )
                            ]
                        ),
                    )
                ),
                self.line(
                    dict(
                        type="user",
                        message=dict(content=[dict(type="tool_result", tool_use_id=call, is_error=False)]),
                    )
                ),
                self.line(
                    completion(
                        usage=dict(output_tokens=20), structured_result=dict(status="ready", summary=summary)
                    )
                ),
            ]
        )
        # Simulate native persistence at exit. The runner must wait for cleanup.
        worker.write_text(
            worker.read_text()
            + f"""
import json
from datetime import datetime, timezone
from pathlib import Path
path = Path({str(path)!r})
rows = [json.loads(line) for line in path.read_text().splitlines()]
now = datetime.now(timezone.utc)
for row in rows:
    row["timestamp"] = now.isoformat(timespec="milliseconds")
    event = row["systemPayload"]["uiEvent"]
    event["duration_ms"] = 0
    for key in ("startedAt","endedAt","started_at_ms"):
        if key in event:
            event[key] = int(now.timestamp()*1000)
path.write_text("".join(json.dumps(row)+"\\n" for row in rows))
"""
        )
        with patch("native._events", wraps=native._events) as read:
            batch, exc, _ = self.run_batch(worker, self.batch_args(investigate=False))
            self.assertIsNone(exc)
            self.assertEqual(read.call_count, 1)
            row = json.loads((self.home / "pass-1-1.json").read_bytes())
            self.assertEqual(row["native"]["inference_requests"], 1)
            self.assertEqual(accounting.totals([row])["developer_qa"]["passed"], 1)
            self.assertNotIn("DO-NOT-COPY", json.dumps(row))
            self.assertEqual(accounting.totals([row])["reported_qa"]["passed"], 1)
            self.assertTrue(row["summary"].endswith("[truncated]"))
            self.assertTrue(row["summary"].startswith("QA: 1 passed, 0 failed, 0 interrupted."))
            self.assertEqual(accounting.totals([row])["usage"]["think_pct"], 25)
            self.assertEqual(read.call_count, 1)

    def test_unsupported_and_mismatched_launch_skip_telemetry(self):
        msg = dict(init("local"), uuid=self.session, cwd=str(Path.cwd()), qwen_code_version="0.32.0")
        with patch("native._events") as read:
            for change in (dict(qwen_code_version="0.33.0"), dict(model="other"), dict(uuid="other")):
                worker = self.worker([self.line(dict(msg, **change)), self.line(completion())])
                batch, exc, _ = self.run_batch(worker, self.batch_args(investigate=False))
                self.assertIsNone(exc)
                self.assertNotIn("native", batch.state)
            read.assert_not_called()

    def test_reused_call_id_never_becomes_attributable_again(self):
        msg = dict(init("local"), uuid=self.session, cwd=str(Path.cwd()), qwen_code_version="0.32.0")
        call = dict(type="tool_use", name="run_shell_command", id="repeat", input={"command": "make qa"})
        request = self.line(dict(type="assistant", message=dict(content=[call] * 3)))
        worker = self.worker([self.line(msg), request, self.line(completion())])
        with patch.object(native.Evidence, "measure", autospec=True, return_value={}) as measure:
            batch, exc, _ = self.run_batch(worker, self.batch_args(investigate=False))
        self.assertIsNone(exc)
        self.assertEqual(batch.state["tool_requests"]["run_shell_command"], 3)
        evidence = measure.call_args.args[0]
        self.assertTrue(evidence.uncertain)
        self.assertNotIn("repeat", evidence.calls)

    def test_replaced_private_file_rejected_before_decoding(self):
        self.response()
        path = self.write()
        replacement = path.with_suffix(".replacement")
        replacement.write_bytes(path.read_bytes())
        replacement.chmod(0o600)
        original = os.open

        def swap(name, flags):
            replacement.replace(path)
            return original(name, flags)

        with patch("native.os.open", side_effect=swap), patch("config._parse") as decode:
            self.assertTrue(self.measure()["unavailable"])
            decode.assert_not_called()

    def test_runtime_directory_must_be_external_and_safe(self):
        self.response()
        self.base = self.root / "runtime"
        self.write()
        with patch.dict(os.environ, QWEN_RUNTIME_DIR=str(self.base)), patch("native.os.open") as opened:
            self.assertTrue(self.measure()["unavailable"])
            opened.assert_not_called()

    def test_concurrent_files_partial_worker_and_bounded_read(self):
        self.response()
        path = self.write()
        # Another worker in the same checkout and time window must never be opened.
        path.with_name(str(uuid.uuid4()) + ".telemetry.json").write_text("unrelated")
        with patch("native.os.open", wraps=os.open) as opened:
            result = self.measure(False)
            self.assertEqual([c.args[0] for c in opened.call_args_list], [path])
        report = accounting.totals([dict(self.state, native=result)])
        self.assertTrue(report["generation_coverage"]["partial"])
        self.assertTrue(report["inference_partial"])
        self.assertNotIn("edit", result)
        self.assertIn("reasoning", report["usage"]["partial"])
        with patch("native.MAX_BYTES", path.stat().st_size - 1):
            self.assertTrue(self.measure()["unavailable"])
        with patch("native.MAX_EVENTS", 2):
            self.assertTrue(self.measure()["unavailable"])
        with patch("native.os.open", side_effect=PermissionError):
            self.assertTrue(self.measure()["unavailable"])

    def test_exclusive_counts_and_untrusted_provenance(self):
        self.state["usage"]["output"] = 20
        event = self.response(total_token_count=55, provider_confirmed=True)
        self.write()
        totals = accounting.totals([dict(self.state, native=self.measure())])
        self.assertEqual(totals["usage"]["output"], 25)
        self.assertEqual(totals["usage"]["reasoning_source"], "native-reported")
        self.assertEqual(totals["usage"]["think_pct"], 20)
        self.assertEqual(totals["generation_tps"], 50)
        self.assertEqual(totals["effective_tps"], 2.5)
        self.assertEqual(self.state["usage"]["output"], 20)
        self.assertEqual(totals["peak_context"], 55)
        event["thoughtsTokenCount"] = event.pop("thoughts_token_count")
        self.write()
        self.assertEqual(self.measure()["peak_context"], 55)
        event["thoughts_token_count"] = 4
        self.write()
        self.assertNotIn("peak_context", self.measure())

    def test_no_completion_or_duration_substitution(self):
        self.response(generation_ms=-2)
        self.lifecycle(102000, None, model="local", promptId=self.prompt)
        self.write()
        observed = self.measure(False)
        self.assertNotIn("generation_ms", observed)
        self.assertEqual(observed["inference_requests"], 2)
        self.assertEqual(observed["responses"], 1)
        self.assertTrue(observed["partial"])
        self.assertNotIn("edit", observed)

    def test_incomplete_tool_evidence_and_no_op(self):
        self.response()
        self.tool("edit", "file", 102200, chars=0)
        self.write()
        self.assertEqual(self.measure()["edit"], "none")
        self.events[-1].pop("started_at_ms")
        self.tool("write_file", "file", 102600)
        self.evidence.retained({"file": "before"}, {"file": "after"})
        self.write()
        result = self.measure()
        self.assertNotIn("edit", result)
        self.assertEqual(result["generation_tokens"], 20)
        self.assertNotIn("qa", result)

    def test_unsupported_initialization_never_reads(self):
        msg = dict(
            init("local"),
            uuid=self.session,
            cwd=str(self.root),
            qwen_code_version="0.32.0",
            session_id=self.session,
        )
        for field in ("cwd", "uuid", "qwen_code_version", "model"):
            self.assertIsNone(native.for_worker(dict(msg, **{field: "different"}), self.root, "local"))

    def test_no_request_clock_preserves_qa_and_independent_claims(self):
        self.tool("run_shell_command", "make qa", 103000)
        self.assertNotIn("qa_ambiguity", self.measure())  # No sidecar yet.
        self.write()
        observed = self.measure()
        self.assertEqual(observed["qa"]["passed"], 1)
        self.assertTrue(observed["qa"]["partial"])
        self.assertNotIn("edit", observed)
        self.assertNotIn("inference_requests", observed)
        self.evidence.observe(dict(id="missing", input=dict(command="make qa")), native.SHELL)
        unmatched = self.measure()
        self.assertTrue(unmatched["unavailable"])
        self.assertEqual(unmatched["qa"]["passed"], 1)
        self.assertEqual(unmatched["qa_ambiguity"], {"unmatched_tool": 1})
        self.state["investigate"] = True
        investigation = self.measure()
        self.assertNotIn("qa", investigation)
        self.assertNotIn("qa_ambiguity", investigation)

    def test_worker_report_and_stream_survive_inaccessible_sidecar(self):
        msg = dict(init("local"), uuid=self.session, cwd=str(Path.cwd()), qwen_code_version="0.32.0")
        worker = self.worker([self.line(msg), self.line(completion(usage=dict(output_tokens=10)))])
        batch, exc, _ = self.run_batch(worker, self.batch_args(investigate=False))
        self.assertIsNone(exc)
        self.assertEqual(batch.state["summary"], "done")
        self.assertTrue(batch.state["native"]["unavailable"])
        totals = accounting.totals([batch.state])
        self.assertEqual(totals["usage"]["output"], 10)
        self.assertIsNone(totals["generation_tps"])
        self.assertIsNotNone(totals["effective_tps"])

    def test_concentration_ranks_ordinary_successes_independently_of_thoughts_and_timing(self):
        for output in (7, 1, 7, 0, 2, 5, 3):
            event = self.response(
                output_token_count=output,
                total_token_count=30 + output,
                thoughts_token_count=output if output == 7 else 0,
                generation_ms=None,
            )
            self.events.append(event.copy())
        self.response(output_token_count=10, total_token_count=40, thoughts_token_count=None)
        self.response(output_token_count=90, total_token_count=120, timing_excluded=True)
        self.write()
        observed = self.measure()
        self.assertEqual(observed["largest_outputs"], [10, 7, 7, 5, 3])
        result = accounting.totals([dict(self.state, native=observed)])
        self.assertEqual((result["equal_thoughts"], result["positive_pairs"]), (2, 6))
        self.assertEqual(result["usage"]["reasoning_source"], "native-reported")
        self.assertEqual(result["usage"]["matched_output"], 25)
        self.assertEqual(result["generation_coverage"]["tokens"], 10)
        ranks = result["concentration"]
        self.assertEqual((ranks["requests"], ranks["tokens"], ranks["partial"]), (8, 35, False))
        self.assertAlmostEqual(ranks["pct"], 100 * 32 / 35)

        # A smaller complete stream contradicts this response population.
        self.state["usage"] = dict(output=1, partial=[])
        disputed = self.measure()
        self.assertNotIn("largest_outputs", disputed)
        self.assertNotIn("equal_thoughts", disputed)

    def test_concentration_preserves_measured_zero_and_omits_auxiliary_only(self):
        self.response(timing_excluded=True)
        self.write()
        self.assertNotIn("concentration", accounting.totals([dict(self.state, native=self.measure())]))
        self.response(output_token_count=0, total_token_count=30, thoughts_token_count=0)
        self.write()
        result = accounting.totals([dict(self.state, native=self.measure(False))])
        self.assertEqual(
            result["concentration"], dict(largest=[0], requests=1, tokens=0, pct=None, partial=True)
        )
        self.assertNotIn("positive_pairs", result)

    def test_usage_coverage_and_union_do_not_change_generation(self):
        self.response()
        self.response(timing_excluded=True)
        self.response(output_token_count=0, total_token_count=30, thoughts_token_count=0)
        for start, end in ((101000, 104000), (102000, 105000), (106000, 107000)):
            self.lifecycle(start, end, model="local", promptId=self.prompt)
            self.events.extend(self.events[-2:])
        self.lifecycle(106000, 108000, "error", model="local", promptId=self.prompt)
        self.lifecycle(108000, 109000, "interrupted", model="local", promptId=self.prompt)
        self.write()
        result = self.measure()
        self.assertEqual(result["request_successes"], 6)
        self.assertEqual(result["measured_requests"], 3)
        self.assertEqual(result["auxiliary_measurements"], 1)
        self.assertEqual(result["missing_usage"], 3)
        self.assertEqual(result["missing_ms"], 5000)
        self.assertEqual(result["failed_ms"], 2000)
        self.assertEqual(result["request_interruptions"], 1)
        self.assertEqual(result["generation_tokens"], 20)
        self.assertNotIn("compactions", result)
        row = dict(self.state, native=result)
        summary = accounting.totals([row, dict(row, qwen_started=110)])
        self.assertEqual(summary["missing_usage_s"], 10)
        self.assertEqual(summary["missing_usage_pct"], 50)
        self.assertEqual(summary["measured_requests"], 6)
        self.assertEqual(summary["auxiliary_measurements"], 2)
        self.assertEqual(summary["auxiliary_tokens"], 40)
        self.assertEqual(summary["concentration"]["largest"], [20, 20, 0, 0])
        self.assertTrue(summary["concentration"]["partial"])
        self.assertTrue(summary["coverage_partial"])
        self.assertNotIn("missing_usage_s", accounting.totals([row, row]))
        legacy = dict(row, native=dict(result), qwen_started=110)
        del legacy["native"]["measured_requests"]
        self.assertTrue(accounting.totals([row, legacy])["coverage_partial"])

    def probe(self, since=100, skew=0):
        with (
            patch("native.time.monotonic", return_value=110),
            patch("native.time.time", return_value=110 + skew),
        ):
            return self.evidence.activity(self.state, 0, since, 110, 120, 100)

    def test_live_credit_requires_new_matched_completion(self):
        self.response()
        self.write()
        self.assertEqual(self.probe(skew=2), (100, "unavailable"))
        self.assertEqual(self.probe(102)[0], 102)
        self.assertEqual(self.probe(), (102, "measured output"))
        self.assertEqual(self.probe()[0], 100)
        self.lifecycle(103000, 104000, model="local", promptId=self.prompt)
        self.lifecycle(104000, None, model="local", promptId=self.prompt)
        self.write()
        self.assertEqual(self.probe(102), (104, "success without usage"))
        self.assertEqual(self.probe(102)[0], 102)
        self.events[-1]["startedAt"] = 120000
        self.write()
        self.assertEqual(self.probe()[1], "unavailable")

    def test_live_rejects_empty_ambiguous_failed_and_unstable_evidence(self):
        for fields in (
            dict(output_token_count=0, total_token_count=30, thoughts_token_count=0),
            dict(output_token_count=0, input_token_count=0, total_token_count=0),
            dict(total_token_count=2),
            dict(status_code=400),
            dict(prompt_id="other"),
            dict(model="different"),
            dict(output_token_count=True),
        ):
            self.events.clear()
            self.response(**fields)
            self.write()
            self.assertEqual(self.probe()[0], 100, fields)
        self.events.clear()
        for outcome in ("error", "cancelled", "interrupted"):
            self.lifecycle(102000, 103000, outcome, model="local", promptId=self.prompt)
        self.write()
        self.assertEqual(self.probe()[0], 100)
        self.events.clear()
        event = self.response()
        self.events.insert(1, {"event.name": "qwen-code.api_error", "execution_id": event["execution_id"]})
        self.write()
        self.assertEqual(self.probe()[0], 100)
        self.events.pop(1)
        self.events[1]["durationMs"] = 1
        self.write()
        self.assertEqual(self.probe()[0], 100)
        self.events[1]["durationMs"] = 1000
        self.events.append(dict(event, output_token_count=0))
        self.write()
        self.assertEqual(self.probe()[0], 100)
        self.events.pop()
        path = self.write()
        with path.open("ab") as stream:
            stream.write(b'{"unfinished"')
        self.assertEqual(self.probe()[0], 100)
        path = self.write()
        original = native.config._parse

        def change(data, label):
            with path.open("ab") as stream:
                stream.write(b"{}\n")
            return original(data, label)

        with patch("native.config._parse", side_effect=change):
            self.assertEqual(self.probe()[0], 100)
        self.write()
        self.assertEqual(self.probe()[0], 102)

    def checkpoint(self, trigger="token_limit", **changes):
        info = dict(
            triggerReason=trigger,
            originalTokenCount=197542,
            newTokenCount=29586,
            originalTokenCountIsEstimated=True,
            newTokenCountIsEstimated=True,
            compressionStatus=1,
            warning="NEVER-RETAIN",
        )
        info.update(changes)
        return dict(
            type="system",
            subtype="chat_compression",
            provenance="system",
            sessionId=self.session,
            uuid=str(uuid.uuid4()),
            cwd=str(self.root),
            timestamp="1970-01-01T00:01:46.000Z",
            version=native.VERSION,
            systemPayload=dict(
                info=info, promptIds=[None, self.prompt], compressedHistory=[{"text": "NEVER-RETAIN"}]
            ),
        )

    def history(self, *rows):
        path = self.write().with_name(self.session + ".jsonl")
        path.write_bytes(
            b'{"type":"assistant","message":"DO-NOT-DECODE"}\n'
            + b"".join(json.dumps(row).encode() + b"\n" for row in rows)
        )
        path.chmod(0o644)
        (self.base / "projects").chmod(0o700)
        return path

    def test_checkpoint_privacy_provenance_and_weighted_totals(self):
        self.response()
        row = self.checkpoint()
        manual = self.checkpoint(
            "manual",
            originalTokenCount=100,
            newTokenCount=10,
            originalTokenCountIsEstimated=False,
            newTokenCountIsEstimated=False,
        )
        self.history(row, row, manual)
        original = native.config._parse

        def parse(line, label):
            self.assertNotIn(b"DO-NOT-DECODE", line)
            return original(line, label)

        with patch("native.config._parse", side_effect=parse):
            result = self.measure(False)
        self.assertNotIn("NEVER-RETAIN", json.dumps(result))
        self.assertNotIn("NEVER-RETAIN", str(vars(self.evidence)))
        c = result["compactions"]
        self.assertEqual((c["successes"], c["manual"], c["automatic"]), (2, 1, 1))
        self.assertEqual(c["checkpoints"][0]["timestamp_ms"], 106000)
        self.assertTrue(c["checkpoints"][0]["before_estimated"])
        self.assertFalse(c["checkpoints"][1]["after_estimated"])
        self.assertEqual(c["checkpoints"][0]["trigger"], "token_limit")
        total = accounting.totals([dict(self.state, native=result)])["compactions"]
        self.assertEqual(total["reduction"], 168046)
        self.assertEqual(total["reduction_pct"], 100 * 168046 / 197642)
        self.assertTrue(total["estimated"] and total["partial"])
        self.assertEqual(self.probe()[0], 102)

    def test_checkpoint_independent_of_sidecar_and_notice_overlap(self):
        row = self.checkpoint("stalled_tool_calls")
        self.history(row, self.checkpoint())
        self.write().chmod(0o644)
        message = dict(
            retry(), session_id=self.session, subtype="chat_compressed", data=row["systemPayload"]["info"]
        )
        self.evidence.observe_notice(message)
        self.evidence.observe_notice(message)
        result = self.measure()
        self.assertNotIn("request_successes", result)
        self.assertEqual(result["compactions"]["successes"], 2)
        self.history(self.checkpoint())
        self.assertEqual(self.measure()["compactions"]["successes"], 1)
        self.history(dict(row, subtype="rewind"))
        self.assertEqual(self.measure()["compactions"]["successes"], 1)

    def test_ambiguous_or_incomplete_checkpoints_leave_other_metrics_intact(self):
        self.response()
        row = self.checkpoint()
        for change in (
            dict(subtype="rewind"),
            dict(subtype="branch_checkpoint"),
            dict(sessionId="other"),
            dict(cwd="other"),
            dict(version="future"),
            dict(timestamp="1970-01-01T00:00:01Z"),
            dict(agentId="other"),
            dict(provenance="assistant"),
            dict(systemPayload=self.checkpoint(newTokenCount=99)["systemPayload"]),
            dict(systemPayload=dict(row["systemPayload"], promptIds=["wrong"])),
        ):
            self.history(row, dict(row, **change))
            observed = self.measure()
            self.assertNotIn("compactions", observed, change)
            self.assertEqual(observed["generation_tokens"], 20)
        for bad in (
            self.checkpoint("unknown"),
            self.checkpoint(compressionStatus=True),
            self.checkpoint(compressionStatus=2),
            self.checkpoint(newTokenCount=False),
            self.checkpoint(newTokenCountIsEstimated="yes"),
            dict(row, backgroundTurn=1),
        ):
            self.history(bad)
            self.assertNotIn("compactions", self.measure())
        p = self.history(row)
        with p.open("ab") as stream:
            stream.write(b'{"subtype":"chat_compression","private":"NEVER-RETAIN"')
        self.assertNotIn("compactions", self.measure())

    def test_private_boundary_links_replacement_and_concurrent_append(self):
        row = self.checkpoint()
        path = self.history(row)
        for directory in [self.base / "projects", path.parent.parent, path.parent, self.base]:
            directory.chmod(0o755)
        self.assertNotIn("compactions", self.measure())
        path.chmod(0o600)
        self.assertIn("compactions", self.measure())
        (self.base / "projects").chmod(0o700)
        path.chmod(0o664)
        self.assertNotIn("compactions", self.measure())
        path.chmod(0o644)
        other = path.with_suffix(".other")
        os.link(path, other)
        self.assertNotIn("compactions", self.measure())
        path.unlink()
        path.symlink_to(other)
        self.assertNotIn("compactions", self.measure())
        path.unlink()
        original = native.config._parse
        for replace in (True, False):
            self.history(row)

            def change(line, label, swap=replace):
                if swap:
                    other.replace(path)
                else:
                    with path.open("ab") as stream:
                        stream.write(b"{}\n")
                return original(line, label)

            with patch("native.config._parse", side_effect=change):
                self.assertNotIn("compactions", self.measure())

    def test_checkpoint_diagnostics_never_expose_payload_or_parser_details(self):
        path = self.history(self.checkpoint())
        console = io.StringIO()
        with redirect_stdout(console), redirect_stderr(console):
            result = self.measure()
            entry = result["compactions"]["checkpoints"][0]
            entry["extra"] = "NEVER-RETAIN"
            summary = accounting.totals([dict(self.state, native=result)])
            self.assertNotIn("extra", summary["compactions"]["checkpoints"][0])
            data = path.read_bytes().replace(b'"warning":', b'"NEVER-RETAIN":1,"NEVER-RETAIN":2,"warning":')
            path.write_bytes(data)
            rejected = self.measure()
        self.assertNotIn("compactions", rejected)
        self.assertNotIn("NEVER-RETAIN", console.getvalue() + json.dumps([summary, rejected]))
