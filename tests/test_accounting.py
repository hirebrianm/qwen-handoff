"""One private checkout, independent batches and synthetic native records."""

import json
import re
import tempfile
import unittest
from pathlib import Path

import accounting
from test_stream import StreamFixture, completion, retry


def usage(output, reasoning):
    return dict(output_tokens=output, output_tokens_details=dict(reasoning_tokens=reasoning))


class UsageTest(StreamFixture):
    def test_native_counts_before_review_independent_of_effort(self):
        for effort, raw, output, thoughts, matched in (
            ("low", usage(12, 4), 12, 4, 12),
            (None, usage(12, 4), 12, 4, 12),
            (None, usage(12, 0), 12, 0, 12),
            (None, dict(input_tokens=8, output_tokens=0, total_tokens=8, reasoning_tokens=0), 0, 0, 0),
            (None, dict(output_tokens=7, input_tokens=3, total_tokens=10), 7, None, None),
            (None, dict(reasoning_tokens=2), None, 2, None),
            (None, dict(output_tokens=7, reasoning_tokens=2), 7, 2, None),
            (None, dict(input_tokens=3, output_tokens=7, reasoning_tokens=2, total_tokens=12), 9, 2, 9),
            (None, dict(input_tokens=3, output_tokens=7, reasoning_tokens=2, total_tokens=10), 7, 2, 7),
            (None, usage(10, 11), 10, None, None),
            (None, usage(True, -1), None, None, None),
            (None, dict(input_tokens=0, output_tokens=0), None, None, None),
            (None, None, None, None, None),
        ):
            with self.subTest(raw=raw, effort=effort):
                batch, exc, _ = self.run_batch(
                    self.worker([self.line(completion(usage=raw))]), self.batch_args(reasoning_effort=effort)
                )
                self.assertIsNone(exc)
                row = json.loads((self.home / "pass-1-1.json").read_bytes())
                self.assertEqual(row["usage"], batch.state["usage"])
                self.assertEqual(row.get("requested_reasoning_effort"), effort)
                counts = row["usage"]
                self.assertEqual(
                    (counts.get("output"), counts.get("reasoning"), counts.get("matched_output")),
                    (output, thoughts, matched),
                )

    def test_cumulative_snapshots_replay_and_interruption(self):
        def event(kind, **fields):
            return self.line(dict(type="stream_event", event=dict(type=kind, **fields)))

        msg = dict(type="assistant", message=dict(id="m", content=[], usage=usage(20, 5)))
        lines = [
            event("message_start", message=dict(id="m")),
            event("message_delta", usage=usage(7, 3)),
            event("message_delta", usage=usage(20, 5)),
            self.line(msg),
            self.line(retry()),
            self.line(msg),
            self.line(
                dict(
                    msg,
                    parent_tool_use_id="child",
                    message=dict(id="other", content=[], usage=usage(900, 300)),
                )
            ),
        ]
        final = self.line(completion(usage=usage(50, 7)))
        for tail, wanted, partial in (
            ([], (20, 5), True),
            ([final], (50, 7), False),
            ([final, final], (50, 7), False),
        ):
            with self.subTest(count=len(tail)):
                batch, exc, _ = self.run_batch(self.worker(lines + tail), self.batch_args())
                self.assertEqual(exc is None, len(tail) == 1)
                counts = batch.state["usage"]
                self.assertEqual((counts["output"], counts["reasoning"]), wanted)
                self.assertEqual(bool(counts["partial"]), partial)
        # A session output total cannot be the denominator for a single message's reasoning.
        batch, _, _ = self.run_batch(
            self.worker([*lines, self.line(completion(usage=dict(output_tokens=50)))]), self.batch_args()
        )
        counts = batch.state["usage"]
        self.assertEqual(
            (counts["output"], counts["matched_output"], counts["matched_reasoning"]), (50, 20, 5)
        )
        self.assertIn("reasoning", counts["partial"])
        self.assertNotIn("output", counts["partial"])


class ReportingExamplesTest(unittest.TestCase):
    def test_completed_examples_show_every_acceptance_before_session_totals(self):
        # Check the published counters, independent of timestamps, prose and Markdown styling.
        root = Path(__file__).resolve().parents[1]
        for path, minimum in (("skill/SKILL.md", 1), ("docs/faq.md", 2)):
            with self.subTest(path=path):
                text = (root / path).read_text(encoding="utf-8")
                updates, _ = re.split(r"\bElapsed\b.*?\bQwen\b", text, maxsplit=1)
                headers = re.findall(r"(PREPARING|STARTING|ACCEPTED).*?#(\d+)\s*-\s*(\d+)\s+done", updates)
                self.assertTrue(headers)
                self.assertEqual(headers[0], ("PREPARING", "0", "0"))
                started = [item for state, item, _ in headers if state == "STARTING"]
                self.assertGreaterEqual(len(started), minimum)
                accepted = [(item, int(done)) for state, item, done in headers if state == "ACCEPTED"]
                self.assertEqual(accepted, [(item, n) for n, item in enumerate(started, 1)])


class AccountingTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name).resolve()
        (self.work / "assignments").mkdir(mode=0o700)
        self.name = "development-" + "1" * 32 + ".json"
        self.record = dict(items=[], sessions=[dict(start=10, runs={})])

    def write(self, run, item, start, kind="initial", attempt=1, snapshot=False, **extra):
        session = self.record["sessions"][-1]
        name = "batch-" + run
        session.setdefault("runs", {})[name] = item
        folder = self.work / "assignments" / name
        folder.mkdir(mode=0o700, exist_ok=True)
        row = dict(
            part=1,
            attempt=attempt,
            kind=kind,
            qwen_started=start,
            qwen_s=1.125,
            launched=True,
            tool_requests={"edit": 2},
        )
        row.update(extra)
        for file in ["status.json"] if snapshot else [f"pass-1-{attempt}.json", "status.json"]:
            path = folder / file
            path.write_text(json.dumps(row))
            path.chmod(0o600)
        return folder

    def report(self):
        return accounting.report(self.work, self.record)

    def test_single_item_verification_extends_only_the_session(self):
        preparation = self.report()
        self.assertEqual((preparation["item"], preparation["undertaken"], preparation["done"]), (0, 0, 0))
        session = self.record["sessions"][0]
        self.record["items"].append("pagination")
        self.write("pages", 1, 12, outcome="ready", qwen_s=3)
        self.assertEqual(self.report()["done"], 0)
        session["decisions"] = [[1, "accepted", "first"]]
        reviewed = self.report()
        self.assertEqual((reviewed["item"], reviewed["done"], reviewed["accepted_here"]), (1, 1, 1))
        self.assertIsNone(reviewed["session"]["elapsed_s"])
        session["end"] = 20
        self.assertEqual(self.report()["session"]["qwen_pct"], 30)
        # Additional owner verification before sign-off, with no further worker launch.
        session["end"] = 25
        final = self.report()
        self.assertEqual(final["items"], reviewed["items"])
        timing = final["session"]
        self.assertEqual((timing["elapsed_s"], timing["qwen_s"], timing["outside_s"]), (15, 3, 12))
        self.assertEqual(timing["qwen_pct"], 20)

    def test_resumed_final_item_reacceptance_and_replay(self):
        self.record["items"] = ["pagination", "reconnect"]
        self.record["sessions"][0].update(
            end=20, decisions=[[1, "accepted", "first"], [2, "accepted", "first"]]
        )
        decisions = [[2, "accepted", "first"]]
        self.record["sessions"].append(dict(start=100, end=110, decisions=decisions))
        self.assertEqual(self.report()["accepted_here"], 0)
        decisions.append([2, "unfinished"])
        self.write("fix", 2, 101, "correction")
        self.write("handoff", 2, 104, "recovery")
        pending = self.report()
        self.assertEqual((pending["item"], pending["done"], pending["accepted_here"]), (2, 1, 0))
        decisions.extend([[2, "accepted", "defect"]] * 2)
        result = self.report()
        self.assertEqual(result, self.report())
        self.assertEqual(
            (result["item"], result["done"], result["accepted_here"], result["first"]), (2, 2, 1, 1)
        )
        item = result["items"][2]
        self.assertEqual((item["corrections"], item["recoveries"], item["tool_requests"]), (1, 1, 4))

    def test_verified_resumption_and_new_batch_in_same_checkout(self):
        self.write("research", 0, 11, investigate=True)
        before = self.report()
        self.assertEqual((before["item"], before["done"], before["preparation"]["launches"]), (0, 0, 1))
        self.record["sessions"].append(dict(start=20))
        self.record["items"].extend(["design", "implement", "document"])
        self.write("design", 1, 21)
        self.write("implement", 2, 23)
        self.write("docs", 3, 25, snapshot=True, qwen_s=None, usage={"output": 17, "partial": ["output"]})
        self.record["sessions"][-1]["decisions"] = [[1, "accepted", "first"], [2, "accepted", "defect"]]
        raw = accounting.save(self.work, self.name, self.record, None)
        self.record, read = accounting.load(self.work, self.name)
        self.assertEqual(raw, read)
        for _ in range(2):
            resumed = self.report()
            self.assertEqual((resumed["item"], resumed["done"]), (3, 2))
            self.assertEqual(resumed["items"][3]["state"], "unfinished")
            self.assertIsNone(resumed["batch"]["correction_pct"])
        now = dict(start=900, end=910, decisions=[[3, "accepted", "unchanged"]] * 2)
        self.record["sessions"].append(now)
        self.write("recover", 3, 901, "recovery")
        self.record["items"].append("follow-up")
        self.write("follow", 4, 903)
        now["decisions"].append([4, "accepted", "first"])
        accounting.save(self.work, self.name, self.record, read)
        with self.assertRaisesRegex(ValueError, "changed"):
            accounting.save(self.work, self.name, self.record, read)
        result = self.report()
        self.assertEqual(result, self.report())
        self.assertEqual(
            (result["item"], result["done"], result["accepted_here"], result["first_pct"]), (4, 4, 2, 75)
        )
        self.assertEqual(
            (result["session"]["elapsed_s"], result["session"]["qwen_pct"], result["session"]["outside_s"]),
            (10, 22.5, 7.75),
        )
        self.assertEqual((result["batch"]["qwen_s"], result["batch"]["recoveries"]), (5.625, 1))
        self.assertIsNone(result["batch"]["elapsed_s"])
        self.assertEqual(result["batch"]["usage"]["output"], 17)
        self.assertIn("output", result["batch"]["usage"]["partial"])
        self.record["sessions"].append(dict(start=1000, end=1020))
        verification = self.report()
        self.assertEqual(
            (verification["item"], verification["done"], verification["accepted_here"]), (4, 4, 0)
        )
        self.record = dict(items=[], sessions=[dict(start=1100)])
        self.assertEqual(self.report()["done"], 0)
        self.assertEqual(self.report()["item"], 0)

    def test_weighted_attempts_and_reopening(self):
        self.record["items"].append("fix")
        for run, kind, attempt, start, out, thought in (
            ("a", "initial", 1, 11, 100, 0),
            ("a", "correction", 2, 13, 80, 10),
            ("b", "recovery", 1, 15, 20, 20),
        ):
            self.write(
                run,
                1,
                start,
                kind,
                attempt,
                usage=dict(output=out, reasoning=thought, matched_output=out, matched_reasoning=thought),
            )
        decisions = [[1, "accepted", "first"], [1, "unfinished"]]
        self.record["sessions"][0].update(decisions=decisions, end=20)
        self.assertEqual(self.report()["done"], 0)
        decisions.append([1, "accepted", "defect"])
        result = self.report()
        self.assertEqual((result["first_pct"], result["accepted_here"]), (0, 1))
        totals = result["items"][1]
        self.assertEqual(
            (totals["effort"], totals["launches"], totals["corrections"], totals["recoveries"]),
            ("Default", 3, 1, 1),
        )
        self.assertEqual((totals["tool_requests"], totals["usage"]["think_pct"]), (6, 15))
        self.assertAlmostEqual(totals["correction_pct"], 100 / 3)
        self.record["sessions"].append(dict(runs={"batch-a": 1}))
        with self.assertRaisesRegex(ValueError, "already linked"):
            self.report()

    def test_legacy_missing_and_ambiguous_records(self):
        self.record["items"] = ["fix", "failed", "deferred", "uncertain"]
        self.record["sessions"][0]["decisions"] = [
            [1, "accepted", "repair"],
            [2, "failed"],
            [3, "abandoned"],
            [4, "accepted"],
        ]
        self.write("old", 1, None, tokens=9999, launched=None, session="legacy")
        folder = self.write("partial", 2, 13)
        (folder / "pass-1-1.json").write_text("{")
        self.record["sessions"][0]["runs"]["batch-missing"] = 4
        result = self.report()
        self.assertEqual((result["done"], result["item"], result["first"]), (2, 4, 0))
        self.assertIsNone(result["first_pct"])
        self.assertFalse(result["batch"]["timing_complete"])
        self.assertEqual(result["batch"]["qwen_s"], 2.25)
        self.assertNotIn("output", result["batch"]["usage"])
        self.assertEqual(result["batch"]["launches"], 2)
        self.assertTrue(result["batch"]["partial_activity"])
        with self.assertRaises(ValueError):
            accounting.load(self.work, "../unrelated")
        self.record["sessions"][0]["runs"]["../unrelated"] = 1
        with self.assertRaises(ValueError):
            self.report()

    def test_partial_fields_require_a_pair_from_the_same_response(self):
        self.record["items"] = [None, "existing"]
        self.record["sessions"][0]["decisions"] = [[2, "accepted", "first"]]
        folder = self.write("old", 2, 11, session="repeat", usage={"output": 80, "matched_output": 80})
        status = folder / "status.json"
        status.write_text(json.dumps(dict(json.loads(status.read_bytes()), part=2)))
        self.write("other", 2, 13, usage={"reasoning": 10, "matched_reasoning": 10})
        result = self.report()
        self.assertTrue(result["partial"])
        self.assertEqual((result["item"], result["undertaken"], result["done"]), (2, 1, 1))
        self.assertIsNone(result["first_pct"])
        counts = result["batch"]["usage"]
        self.assertNotIn("think_pct", counts)
        self.assertEqual((counts["output"], counts["reasoning"]), (80, 10))
        self.write(
            "matched", 2, 15, usage=dict(output=50, reasoning=5, matched_output=50, matched_reasoning=5)
        )
        counts = self.report()["batch"]["usage"]
        self.assertEqual(counts["think_pct"], 10)
        self.assertIn("matched_output", counts["partial"])

    def test_overlapping_times_and_missing_correction_evidence(self):
        self.record["sessions"][0]["end"] = 20
        self.write("a", 0, 11)
        self.write("b", 0, 11.5)
        result = self.report()["session"]
        self.assertFalse(result["timing_complete"])
        self.assertIsNone(result["qwen_pct"])
        self.assertIsNone(result["outside_s"])
        self.write("c", 0, 14, "correction", qwen_s=None)
        self.assertIsNone(self.report()["session"]["correction_s"])
