"""Boundary checks using a controlled clock and no external worker."""

import io
import json
import tempfile
import unittest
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
            self.batch = run.Batch(SimpleNamespace(warn=600, idle=1200, limit=None, repairs=1), self.folder)

    def timeline(self, ticks, reason):
        output = io.StringIO()
        with (
            patch.object(run, "time") as clock,
            patch.object(run.sp, "Popen") as spawn,
            patch.object(run.selectors, "DefaultSelector") as selector,
            redirect_stdout(output),
        ):
            start = self.batch.start
            clock.monotonic.return_value = start
            # Each poll can simulate continuing deltas without a completed turn.
            schedule = iter(ticks)

            def poll(timeout):
                elapsed, active = next(schedule)
                clock.monotonic.return_value = start + elapsed
                if active:
                    self.batch.progress = start + elapsed
                return []

            selector.return_value.__enter__.return_value.select.side_effect = poll
            spawn.return_value.poll.return_value = 0
            with self.assertRaisesRegex(run.Stop, reason):
                self.batch.supervise(["synthetic"], "qwen", self.folder / "log", inference=True)
        return [(e["event"], e["elapsed_s"]) for e in map(json.loads, output.getvalue().splitlines())]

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

    def test_quiet_then_idle(self):
        self.assertEqual(
            self.timeline([(599, False), (600, False), (1199, False), (1200, False)], "idle limit"),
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
            feedback = self.batch.checks(["make qa"], "1-1", 1)
            self.assertIn("untrusted data", feedback)
            self.assertNotIn("omit", feedback)
            self.assertTrue(feedback.endswith("a" * 3000 + "\n... truncated ...\n" + "z" * 3000))
            with self.assertRaisesRegex(run.Stop, "check 1 exit 1"):
                self.batch.checks(["make qa"], "1-2", 2)

    def test_external_artifacts_even_for_checkout_with_qwen_directory(self):
        home = self.folder / "home"
        root = self.folder / "external"
        (root / ".qwen").mkdir(parents=True)
        identity = dict(root=str(root), git_dir=str(root / ".git"), common_dir=str(root / ".git"))
        with patch.object(Path, "home", return_value=home):
            storage = run.runtime.work_directory(identity)
        self.assertTrue(storage.is_relative_to(home / ".local/state/qwen-handoff"))
        self.assertFalse((root / ".qwen/work").exists())
