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
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import run


class WorkerTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        home = patch.object(Path, "home", return_value=self.home)
        home.start()
        self.addCleanup(home.stop)
        self.session = str(uuid.uuid4())
        self.state = dict(session=self.session, model="local")
        self.guard = run.RepetitionGuard(self.state)
        env = patch.dict(os.environ, HOME=str(self.home))
        env.start()
        self.addCleanup(env.stop)

    def args(self, deadline):
        return SimpleNamespace(
            deadline=deadline,
            warn=600,
            idle=1200,
            limit=None,
            launcher="qwen-project",
            final_check=["probe"],
            check=[],
            model="local",
            inspect_first=False,
            repairs=2,
            unit="one",
            kind="initial",
        )

    def test_checks_and_metrics_are_per_attempt(self):
        args = self.args(time.monotonic() + 60)
        with patch.object(run, "identity", return_value=("head", "branch")):
            batch = run.Batch(args, self.home)

        def check(cmd, phase, log, **kwargs):
            if phase == "qwen":
                if batch.state["attempt"] == 1:
                    batch.state.update(client_mode="plan")
                return 0, dict(
                    subtype="success",
                    num_turns=4 if batch.state["attempt"] == 1 else None,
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
        self.assertEqual((a["client_mode"], a["turns"]), ("plan", 4))
        self.assertNotIn("client_mode", b)
        self.assertIsNone(b["turns"])
        self.assertEqual(batch.state["qa_evidence"], "checks_only")

    def test_cancel_racing_guard_keeps_user_stop(self):
        # Simulate STOP arriving during the repetition check.
        with patch.object(run, "identity", return_value=("head", "branch")):
            args = SimpleNamespace(deadline=time.monotonic() + 60, warn=600, idle=1200)
            batch = run.Batch(args, self.home)

        def race(msg):
            (self.home / "STOP").touch()
            return True

        cmd = [sys.executable, "-B", "-c", "import time; print('{}', flush=True); time.sleep(5)"]
        with (
            patch.object(run.RepetitionGuard, "observe", side_effect=race),
            self.assertRaisesRegex(run.Stop, "stop requested"),
        ):
            batch.supervise(cmd, "qwen", self.home / "stderr", inference=True)

    def test_deadline_during_stream_preserves_edits_and_bypasses_qa_repair(self):
        def emit(msg):
            return json.dumps(dict(msg, session_id=self.session))

        delta = dict(type="thinking_delta", thinking="work")
        event = dict(type="content_block_delta", index=0, delta=delta)
        worker = self.home / "fake.py"
        worker.write_text(f"""
from pathlib import Path
import time
base = Path(__file__).parent
(base / "edited").write_text("partial")
print({emit(dict(type="system", subtype="init", tools=["structured_output"], model="local"))!r})
for _ in range(500):
    print({emit(dict(type="stream_event", event=event))!r},flush=True)
    time.sleep(.01)
(base / "finished").touch()
""")
        args = self.args(deadline=time.monotonic() + 2)
        popen = subprocess.Popen

        def fake(cmd, **kwargs):
            self.assertEqual(cmd[0], "qwen-project")
            return popen([sys.executable, "-B", str(worker)], **kwargs)

        with (
            patch.object(run, "identity", return_value=("head", "branch")),
            patch.object(run.sp, "Popen", side_effect=fake) as spawn,
        ):
            with self.assertRaisesRegex(run.Stop, "batch deadline"):
                run.Batch(args, self.home).run(["one change"])
        self.assertEqual(spawn.call_count, 1)
        self.assertEqual((self.home / "edited").read_text(), "partial")
        self.assertFalse((self.home / "finished").exists())
        detail = json.loads((self.home / "pass-1-1.json").read_text())
        self.assertEqual(detail["outcome"], "interrupted")
        self.assertEqual(detail["checks_s"], 0)
        self.assertEqual(detail["repairs"], 0)
        self.assertEqual(detail["checks_started"], 0)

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
            dict(type="system", subtype="retry"),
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
        delta = dict(type="thinking_delta", thinking=run_text)
        for fields in (dict(content_block=delta), dict(content_block={}, delta=delta)):
            event = dict(type="content_block_delta", index=0, **fields)
            self.assertFalse(self.delta(run_text, event=event))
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
        args = self.args(time.monotonic() + 60)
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
