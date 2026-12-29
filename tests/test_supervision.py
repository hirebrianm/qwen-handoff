"""Boundary checks using a controlled clock and no external worker."""

import io
import json
import shlex
import tempfile
import unittest
import uuid
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import run


class SupervisionTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()
        with (
            patch.object(run, "identity", return_value=("head", "main")),
            patch.object(run.time, "monotonic", return_value=1000.0),
        ):
            self.batch = run.Batch(
                SimpleNamespace(warn=600, idle=1200, deadline=1000.0 + run.DEFAULT_LIMIT, repairs=1),
                self.folder,
            )

    def timeline(self, ticks, reason):
        output = io.StringIO()
        with (
            patch.object(run, "time") as clock,
            patch.object(run.native, "time", clock),
            patch.object(run.sp, "Popen") as spawn,
            patch.object(run.selectors, "DefaultSelector") as selector,
            patch.object(run.os, "read") as read,
            redirect_stdout(output),
        ):
            start = self.batch.start
            clock.monotonic.return_value = start
            clock.time.side_effect = lambda: clock.monotonic.return_value
            # Each poll can simulate continuing deltas without a completed turn.
            schedule = iter(ticks)

            def poll(timeout):
                elapsed, active = next(schedule)
                clock.monotonic.return_value = start + elapsed
                if isinstance(active, bytes):
                    read.return_value = active
                    return [(SimpleNamespace(fd=42), run.selectors.EVENT_READ)]
                if active:
                    self.batch.progress = start + elapsed
                return []

            selector.return_value.__enter__.return_value.select.side_effect = poll
            spawn.return_value.poll.return_value = 0
            with self.assertRaisesRegex(run.Stop, reason):
                self.batch.supervise(["synthetic"], "qwen", self.folder / "log", inference=True)
        events = map(json.loads, output.getvalue().splitlines())
        return [(e["event"], e.get("elapsed_s")) for e in events]

    def test_audit_time_is_charged_before_native_launch(self):
        batch = self.batch
        batch.args.limit = 60
        batch.deadline = batch.start + 60
        with (
            patch.object(run, "time") as clock,
            patch.object(batch, "audit") as audit,
            patch.object(run.sp, "Popen", side_effect=OSError("captured")) as spawn,
        ):
            clock.monotonic.return_value = batch.start

            def scan():
                clock.monotonic.return_value += 25

            audit.side_effect = scan
            with self.assertRaisesRegex(OSError, "captured"):
                batch.supervise(["fixture"], "qwen", self.folder / "log", inference=True, prompt=io.BytesIO())
            argv = spawn.call_args.args[0]
            self.assertEqual(argv[argv.index("--max-wall-time") + 1], "35")

    def test_expiry_before_retry_and_stop_precedence(self):
        self.batch.deadline = self.batch.start + 20
        self.batch.args.inspect_first = False
        self.batch.args.kind = "initial"
        self.batch.state.update(parts=1, part=1)
        with (
            patch.object(run, "time") as clock,
            patch.object(self.batch, "develop") as launch,
            patch.object(self.batch, "checks") as checks,
        ):
            clock.monotonic.return_value = self.batch.start

            def expire(*args):
                clock.monotonic.return_value += 21
                return "failure"

            checks.side_effect = expire
            with self.assertRaisesRegex(run.Stop, "deadline"):
                self.batch.part("test", ["check"])
            launch.assert_called_once()
            (self.folder / "STOP").touch()
            with self.assertRaisesRegex(run.Stop, "stop requested"):
                self.batch.remaining()

    def test_stop_before_or_between_checks_keeps_observed_successes(self):
        batch = self.batch
        batch.start = run.time.monotonic()
        batch.deadline = batch.start + 60
        batch.args.kind = "initial"
        batch.args.inspect_first = False
        batch.args.check_timeout = 10
        batch.state.update(part=1, parts=1)
        marker = self.folder / "observed"
        stop = self.folder / "STOP"
        for completed in (0, 1):
            batch.state.pop("checks_passed", None)
            stop.unlink(missing_ok=True)
            marker.write_text("")

            def boundary(*args, limit=completed):
                if batch.state.get("checks_passed") == limit:
                    stop.touch()
                return run.Batch.remaining(batch)

            with (
                patch.object(batch, "develop"),
                patch.object(batch, "remaining", side_effect=boundary),
                patch.object(run, "identity", return_value=batch.baseline),
                self.assertRaisesRegex(run.Stop, "stop requested"),
            ):
                batch.part(
                    "brief",
                    [
                        shlex.join(["/bin/sh", "-c", f"echo {i} >> {shlex.quote(str(marker))}"])
                        for i in range(2)
                    ],
                )
            record = json.loads((self.folder / "pass-1-1.json").read_text())
            self.assertEqual(marker.read_text(), "0\n" * completed)
            self.assertEqual(record["outcome"], "interrupted")
            self.assertEqual(record["checks_passed"], completed)
            self.assertEqual(record["checks_started"], completed)
            self.assertNotIn("check_exit", record)

    def test_private_status_refreshes_do_not_repeat_item_progress(self):
        self.batch.state.update(item=2, attempt=1, requested_reasoning_effort="low")
        self.batch.deadline = self.batch.start + 960
        ticks = [(t, True) for t in (120, 240, 600, 900, 960)]
        self.assertEqual(self.timeline(ticks, "deadline"), [("progress", None)])
        status = json.loads((self.folder / "status.json").read_text())
        self.assertEqual(status["elapsed_s"], 900)
        self.assertIn("requested effort low", status["progress_line"])

    def test_quiet_then_idle(self):
        self.assertEqual(
            self.timeline([(599, False), (600, False), (1199, False), (1200, False)], "idle limit"),
            [("quiet", 600)],
        )

    def test_progress_metadata_and_retry_notices_do_not_extend_idle(self):
        # The default adapter filters prompt_progress. Even a forwarded
        # counter would need a trustworthy progress contract before use.
        progress = b'{"type":"stream_event","event":{"type":"prompt_progress","processed":10}}\n'
        retry = b'{"type":"system","subtype":"retry","data":{"reason":"retry"}}\n'
        self.assertEqual(
            self.timeline([(590, progress), (600, retry), (1199, progress), (1200, False)], "idle limit"),
            [("quiet", 600)],
        )

    def test_streaming_warnings_and_deadline(self):
        self.batch.deadline = self.batch.start + 7300
        ticks = [(t, True) for t in (1799, 1800, 7199, 7200, 7201, 7300)]
        self.assertEqual(self.timeline(ticks, "deadline"), [("long_turn", 1800), ("long_batch", 7200)])

    def test_repair_excerpt_and_budget(self):
        def fail(cmd, phase, log):
            log.write_bytes(b"a" * 3000 + b"omit" + b"z" * 3000)
            return 1, None

        with patch.object(self.batch, "supervise", side_effect=fail):
            feedback = self.batch.checks(["probe"], "1-1", 1)
            self.assertIn("untrusted data", feedback)
            self.assertNotIn("omit", feedback)
            self.assertTrue(feedback.endswith("a" * 3000 + "\n... truncated ...\n" + "z" * 3000))
            with self.assertRaisesRegex(run.Stop, "check 1 exit 1"):
                self.batch.checks(["probe"], "1-2", 2)

    def test_external_artifacts_even_for_checkout_with_qwen_directory(self):
        home = self.folder / "home"
        root = self.folder / "external"
        (root / ".qwen").mkdir(parents=True)
        identity = dict(root=str(root), git_dir=str(root / ".git"), common_dir=str(root / ".git"))
        with patch.object(Path, "home", return_value=home):
            storage = run.runtime.work_directory(identity)
        self.assertTrue(storage.is_relative_to(home / ".local/state/qwen-handoff"))
        self.assertFalse((root / ".qwen/work").exists())

    def native_timeline(self, completions, ticks, reason="idle limit"):
        batch = self.batch
        session = str(uuid.uuid4())
        batch.state.update(session=session, model="local", qwen_started=batch.start)
        batch.evidence = run.native.Evidence(self.folder)
        prompt = session + "########0"
        observations = []
        events = []
        for done, output in completions:
            key = str(uuid.uuid4())
            start = int((batch.start + done - 1) * 1000)
            base = {
                "event.name": "request_lifecycle",
                "v": 1,
                "kind": "request",
                "executionId": key,
                "model": "local",
                "promptId": prompt,
                "startedAt": start,
                "sessionId": session,
            }
            events.append((done, dict(base, phase="started")))
            events.append(
                (done, dict(base, phase="ended", endedAt=start + 1000, outcome="success", durationMs=1000))
            )
            if output is not None:
                events.append(
                    (
                        done,
                        {
                            "event.name": "qwen-code.api_response",
                            "execution_id": key,
                            "model": "local",
                            "prompt_id": prompt,
                            "status_code": 200,
                            "input_token_count": 5,
                            "output_token_count": output,
                            "total_token_count": output + 5,
                        },
                    )
                )

        def snapshot(root, sid, start, end, deadline):
            self.assertEqual(sid, session)
            elapsed = end / 1000 - batch.start
            observations.append(elapsed)
            return (e for t, e in events if t <= elapsed)

        with patch("native._events", side_effect=snapshot), patch("native._checkpoints") as read:
            self.timeline(ticks, reason)
            read.assert_not_called()
        return observations

    def test_m15_visible_output_resumes_before_second_assessment(self):
        self.batch.args.idle = 1800
        self.batch.deadline = self.batch.start + 1500
        delta = b'{"type":"stream_event","event":{"type":"content_block_delta"}}\n'
        ticks = [(600, False), (1138, delta), (1200, False), (1500, False)]
        self.assertEqual(self.native_timeline([(673, None), (1095, None)], ticks, "deadline"), [600])

    def test_idle_boundaries_and_m15_completion_anchoring(self):
        self.assertEqual(run.workspace.DEFAULT_IDLE, 1800)
        self.batch.args.idle = 1800
        ticks = [(t, False) for t in (599, 600, 1199, 1200, 1800, 2894, 2895)]
        # Two completions, no output delivered to Handoff. The latest observed
        # completion earns one extension. Later missing usage cannot renew it.
        probes = self.native_timeline([(673, None), (1095, None), (1700, None)], ticks)
        self.assertEqual(probes, [600, 1200, 2895])
        self.assertEqual(self.batch.progress, self.batch.start + 1095)

    def test_final_probe_and_positive_activity_after_missing_usage(self):
        self.batch.args.warn = 20
        self.batch.args.idle = 80
        ticks = [(t, False) for t in (19, 20, 49, 50, 80, 110, 149, 150, 199, 200)]
        probes = self.native_timeline([(30, None), (70, 2), (120, 1), (170, None)], ticks)
        self.assertEqual(probes, [20, 50, 110, 150, 200])
        self.assertEqual(self.batch.progress, self.batch.start + 120)

    def test_new_headless_activity_restores_single_missing_usage_allowance(self):
        delta = b'{"type":"stream_event","event":{"type":"content_block_delta"}}\n'
        ticks = [(600, False), (650, delta), (1250, False), (1550, False), (2400, False)]
        self.assertEqual(self.native_timeline([(500, None), (1200, None)], ticks), [600, 1250, 1550, 2400])

    def test_empty_successes_and_true_silence_stop_at_overridden_idle(self):
        self.assertEqual(
            self.native_timeline([(300, 0), (1180, 0)], [(600, False), (900, False), (1200, False)]),
            [600, 900, 1200],
        )
        self.assertEqual(self.batch.progress, self.batch.start)

    def test_assessments_never_supersede_owner_deadline_or_stop(self):
        self.batch.deadline = self.batch.start + 1200
        self.assertEqual(
            self.native_timeline([(590, 1)], [(600, False), (900, False), (1200, False)], "deadline"),
            [600, 900],
        )

        def stop(*args):
            (self.folder / "STOP").touch()
            return 1500, "measured output"

        with patch.object(self.batch.evidence, "activity", side_effect=stop):
            self.timeline([(600, False)], "stop requested")
