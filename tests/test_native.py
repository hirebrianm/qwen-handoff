"""Synthetic standalone headless telemetry. Never launch a client or use a real native home."""

import json
import os
import re
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import accounting
import native
from test_stream import StreamFixture, completion, init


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

    def tool(self, name, target, when, outcome="success", chars=2):
        key = str(uuid.uuid4())
        args = {"command" if name == "run_shell_command" else "file_path": target}
        self.evidence.observe(dict(id=key, input=args), name)
        self.evidence.observe(dict(tool_use_id=key, is_error=outcome != "success"), None)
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
        self.assertEqual(observed["edit"], dict(candidate_s=2, target="file"))
        self.assertEqual(
            observed["qa"], dict(executed=3, passed=1, failed=1, interrupted=1, ambiguous=3, partial=True)
        )
        self.evidence.results.clear()
        incomplete = self.measure(False)
        self.assertNotIn("edit", incomplete)
        self.assertEqual(incomplete["qa"]["passed"], 0)

    def test_runner_reads_once_after_worker_and_preserves_truncated_summary(self):
        self.root = Path.cwd()
        self.response()
        call = self.tool("run_shell_command", "make qa", 103000)
        path = self.write()
        msg = dict(init("local"), uuid=self.session, cwd=str(self.root), qwen_code_version="0.32.0")
        summary = "QA passed. " + "x" * 2400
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
            self.assertTrue(row["summary"].startswith("QA passed."))
            self.assertTrue(row["summary"].endswith("[truncated]"))
            self.assertIn("Lead the summary with QA", (self.home / "assignment-1-1.md").read_text())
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
        self.response(total_token_count=55, provider_confirmed=True)
        self.write()
        totals = accounting.totals([dict(self.state, native=self.measure())])
        self.assertEqual(totals["usage"]["output"], 25)
        self.assertEqual(totals["usage"]["reasoning_source"], "native-reported")
        self.assertEqual(totals["usage"]["think_pct"], 20)
        self.assertEqual(totals["generation_tps"], 50)
        self.assertEqual(totals["effective_tps"], 2.5)
        self.assertEqual(self.state["usage"]["output"], 20)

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
        self.write()
        observed = self.measure()
        self.assertEqual(observed["qa"]["passed"], 1)
        self.assertTrue(observed["qa"]["partial"])
        self.assertNotIn("edit", observed)
        self.assertNotIn("inference_requests", observed)
        self.state["investigate"] = True
        self.assertNotIn("qa", self.measure())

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
