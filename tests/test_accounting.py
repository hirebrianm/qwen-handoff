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
    def test_primary_skill_links_to_retrievable_procedures(self):
        skill = Path(__file__).resolve().parents[1] / "skill"
        primary = (skill / "SKILL.md").read_bytes()
        _, metadata, body = primary.split(b"---\n", 2)
        self.assertIn(b"name: qwen-handoff", metadata)
        self.assertLess(len(body), 24000)
        instructions = body.decode()
        self.assertLess(len(primary.splitlines()), 500)
        reference = "references/codex-waiting.md"
        procedures = (skill / reference).read_bytes()
        self.assertLess(len(procedures), 46080)
        self.assertLess(len(procedures.splitlines()), 800)
        # Link checks validate targets. Check that the operating skill actually routes to them.
        for section in (
            "supervisor-usage",
            "resolve-and-preserve-the-deadline",
            "assignment-checkpoint",
            "development-batch-accounting",
            "wait-for-the-runner",
            "assess-worker-health",
            "investigation-findings",
            "assignment-results",
            "session-report",
            "session-performance",
            "optional-attempt-evidence",
        ):
            self.assertIn(f"({reference}#{section})", instructions)
        for marker in ("STOP", "--kind correction", "--kind recovery", "structured_output"):
            self.assertIn(marker, instructions)
        self.assertIn(b"Codex usage unavailable", procedures)
        self.assertIn("`RESEARCH`", instructions)
        self.assertIn(b"run.read_findings(folder, reviewed)", procedures)

    def test_research_headers_keep_identity_and_omit_effort_for_host_only_review(self):
        root = Path(__file__).resolve().parents[1]
        text = (root / "skill/references/codex-waiting.md").read_text()
        research = text.split("## Investigation findings", 1)[1].split("## Assignment results", 1)[0]
        headers = [line for line in research.splitlines() if line.startswith(("🟢", "🟡", "✅"))]
        self.assertEqual(len(headers), 4)
        for line, state, worker in zip(
            headers, ("STARTING", "PROGRESS", "PROGRESS", "ACCEPTED"), (True, True, False, True), strict=True
        ):
            padded = state.ljust(11, "\xa0")
            effort = " `high\xa0`" if worker else ""
            self.assertRegex(line, rf"^\S+ `{padded}` `\d\d:\d\d [AP]M` `RESEARCH`{effort} `main`$")
        self.assertNotIn("#0", research)
        self.assertIn(
            "--investigate --unit inspect --item 1 --total 2", (root / "docs/tutorial.md").read_text()
        )

    def test_completed_examples_show_every_acceptance_before_session_totals(self):
        # The plan denominator stays independent of acceptance counts.
        root = Path(__file__).resolve().parents[1]
        for path, minimum in (("skill/references/codex-waiting.md", 1), ("docs/faq.md", 2)):
            with self.subTest(path=path):
                text = (root / path).read_text(encoding="utf-8")
                updates, _ = re.split(r"\bElapsed\b.*?\bQwen\b", text, maxsplit=1)
                self.assertRegex(updates, r"(?:Edit | / )\d\d:\d\d†")
                self.assertEqual(updates.count("\n† "), 1)
                headers = re.findall(r"`([A-Z]+\xa0*)` `\d\d:\d\d [AP]M` `#(\d+)/(\d+)`", updates)
                self.assertEqual(headers[0][1:], ("0", str(minimum)))
                for state, item, total in headers:
                    self.assertEqual(len(state), 11)
                    self.assertEqual(item == "0", state.strip() == "PREPARING")
                    self.assertLessEqual(int(item), int(total))
                    self.assertEqual(int(total), minimum)
                started = [item for state, item, _ in headers if state.strip() == "STARTING"]
                self.assertEqual(len(started), minimum)
                self.assertEqual([item for state, item, _ in headers if state.strip() == "ACCEPTED"], started)

    def test_compact_throughput_and_required_multi_item_table(self):
        root = Path(__file__).resolve().parents[1]
        faq = (root / "docs/faq.md").read_text()
        self.assertIn("| Attempt | Time / Edit | Tokens / Think | Result |", faq)
        self.assertIn("| Item | Effort | Time | Tokens / Think | Result |", faq)
        self.assertIn("10.0 generation TPS · 5.0 effective TPS", faq)
        routine, diagnostics = faq.split("## Reading the example", 1)
        ordinary = routine.split("✅", 1)[1].split("🟢", 1)[0]
        self.assertIn("Peak context 24,000\\", ordinary)
        self.assertNotIn("compaction", ordinary.lower())
        self.assertIn("12 succeeded · 0 failed (0.0%)", ordinary)
        self.assertIn("19 succeeded · 1 failed (5.0%)", routine)
        self.assertIn("2 successes missing usage · 00:24 combined", routine)
        self.assertNotIn("missing usage", ordinary)
        self.assertIn("00:30 / 06:40 Qwen (7.5%) · Partial", routine)
        self.assertIn("500 / Unavailable", routine)
        self.assertIn("900 thoughts / 1,500 matched tokens", routine)
        self.assertIn("Partial generation 1,500 tokens / 150 s", routine)
        updates, table = routine.split("| Measure | Result |", 1)
        launches = re.findall(r"`(?:STARTING|CORRECTING|RECOVERING)\xa0*`", updates)
        self.assertIn(f"| Launches | {len(launches)} |", table)
        for block in (updates, table):
            event = next(line for line in block.splitlines() if "automatic compaction" in line.lower())
            self.assertIn("1 confirmed", event)
            self.assertIn("partial", event.lower())
            self.assertRegex(block, r"Estimated .*80,000 → 20,000.*60,000 \(75\.0%\)")
        self.assertRegex(table, r"\d\d:\d\d†")
        self.assertEqual(table.count("\n† "), 1)
        for metric in ("Generation TPS", "Effective TPS", "Inference requests", "Outside Qwen"):
            self.assertIn("| " + metric + " |", table)
        for metric in ("Peak context", "Automatic compactions", "Estimated reduction"):
            self.assertIn("| " + metric + " |", table)
        self.assertNotIn("Unavailable", table)
        self.assertIn("31 succeeded · 1 failed (3.1%)", table)
        self.assertIn("29 measured · 2 missing · 00:24 combined", table)
        self.assertIn("00:30 / 10:00 Qwen (5.0%) · Partial", table)
        self.assertIn("| Failed compactions | Unavailable", diagnostics)
        self.assertIn("| Compaction time and share | Unavailable", diagnostics)
        self.assertIn("Partial 2,700 tokens / 300 s", table)
        self.assertIn("1,200 thoughts / 2,700 matched tokens", table)
        self.assertIn("1 failed compaction", faq)
        self.assertIn("0 compactions", faq)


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

    def test_expenditure_partitions_reconciled_launches_across_resume(self):
        self.record["items"] = ["one"]
        self.write("a", 1, 11, requested_reasoning_effort="deep", usage=dict(output=100), qwen_s=4)
        for run in ("b", "copy"):
            self.write(
                run,
                1,
                16,
                "correction",
                requested_reasoning_effort="deep",
                session="same",
                usage=dict(output=10),
                qwen_s=2,
            )
        self.record["sessions"].append(dict(start=30, end=50, decisions=[[1, "accepted", "defect"]]))
        self.write(
            "c",
            1,
            31,
            "correction",
            requested_reasoning_effort="light",
            outcome="interrupted",
            qwen_s=7,
            usage=dict(output=4, partial=["output"]),
            native=dict(usage=dict(output=12, partial=[]), partial=True),
        )
        self.write("d", 1, 40, "recovery", requested_reasoning_effort="light", qwen_s=1, usage=dict(output=0))
        result = self.report()
        for total in (result["items"][1], result["batch"]):
            self.assertEqual(total["usage"]["output"], 122)
            self.assertEqual(
                total["by_kind"]["correction"],
                dict(launches=2, output=22, qwen_s=9, time_partial=False, output_partial=True),
            )
            self.assertEqual(total["by_kind"]["recovery"]["output"], 0)
            self.assertEqual(total["by_effort"]["deep"]["output"], 110)
            self.assertEqual(total["by_effort"]["light"]["qwen_s"], 8)
            self.assertTrue(total["partial_activity"])
        current = result["session"]
        self.assertNotIn("by_effort", current)
        self.assertEqual(current["by_kind"]["correction"]["output"], 12)
        self.assertNotIn("initial", current["by_kind"])
        self.assertNotIn("concentration", current)
        self.write("late", 1, 42, "recovery", qwen_s=None)
        unknown = self.report()["session"]["by_effort"]["Default"]
        self.assertIsNone(unknown["qwen_s"])
        self.assertIsNone(unknown["output"])
        self.assertTrue(unknown["time_partial"] and unknown["output_partial"])

    def test_pooled_concentration_uses_only_attempts_with_valid_ranks(self):
        def row(outputs, total):
            return dict(
                native=dict(
                    inference_requests=6,
                    request_successes=6,
                    request_failures=0,
                    request_interruptions=0,
                    measured_requests=6,
                    missing_usage=0,
                    auxiliary_measurements=0,
                    largest_outputs=outputs,
                    usage=dict(output=total, partial=[]),
                )
            )

        one = row([9, 8, 7, 6, 5], 36)
        two = row([12, 8, 4, 2, 1], 28)
        shared = accounting.totals([one, two])["concentration"]
        self.assertEqual(shared["largest"], [12, 9, 8, 8, 7])
        self.assertEqual((shared["requests"], shared["tokens"]), (12, 64))
        self.assertEqual(shared["pct"], 100 * 44 / 64)
        self.assertFalse(shared["partial"])
        missing = dict(
            two,
            native=dict(
                two["native"],
                inference_requests=7,
                request_successes=7,
                missing_usage=1,
                coverage_partial=True,
            ),
        )
        mixed = accounting.totals(
            [
                dict(one, launched=True, kind="initial"),
                dict(missing, launched=True, kind="correction"),
            ]
        )
        self.assertTrue(mixed["by_kind"]["correction"]["output_partial"])
        self.assertFalse(mixed["by_kind"]["initial"]["output_partial"])
        self.assertTrue(mixed["concentration"]["partial"])
        for invalid in (None, [], [False] * 5, [9] * 5, [1] * 5, [1] * 6):
            mixed = accounting.totals([one, row(invalid, 30)])
            self.assertEqual(mixed["usage"]["output"], 66)
            self.assertEqual(mixed["concentration"]["tokens"], 36)
            self.assertTrue(mixed["concentration"]["partial"])

    def test_qa_populations_and_effort_across_followups(self):
        self.record["items"].append("behavior")
        ready = dict(summary_source="qwen", worker_status="ready")
        direct = dict(executed=2, passed=1, failed=1, interrupted=0, ambiguous=0)
        candidate = dict(candidate_s=0.82, target="README.md", order_clear=False)
        self.write(
            "a",
            1,
            11,
            requested_reasoning_effort="high",
            native=dict(qa=direct, edit=candidate),
            **ready,
            summary="QA: 1 passed, 1 failed, 0 interrupted. Fixed on rerun.",
        )
        self.write(
            "b",
            1,
            13,
            "correction",
            requested_reasoning_effort="low",
            **ready,
            summary="QA: 1 passed, 0 failed, 0 interrupted.",
            native=dict(qa=dict(executed=0, passed=0, failed=0, interrupted=0, ambiguous=1, partial=True)),
        )
        self.write("c", 1, 15, "recovery", requested_reasoning_effort="low", **ready, summary="QA passed.")
        report = self.report()
        attempts = report["attempts"]
        first = attempts["batch-a"]["1-1"]
        self.assertEqual(first["effort"], "high")
        self.assertEqual(first["edit"], candidate)
        self.assertEqual(
            first["reported_qa"], dict(passed=1, failed=1, interrupted=0, attempts=1, partial=False)
        )
        self.assertEqual(first["developer_qa"], dict(direct, partial=False))
        self.assertEqual(attempts["batch-b"]["1-1"]["effort"], "low")
        self.assertNotIn("reported_qa", attempts["batch-c"]["1-1"])
        for totals in (report["items"][1], report["session"], report["batch"]):
            self.assertEqual(totals["effort"], "Mixed")
            self.assertNotIn("edit", totals)
            self.assertEqual(totals["developer_qa"], dict(direct, ambiguous=1, partial=True))
            self.assertEqual(
                totals["reported_qa"], dict(passed=2, failed=1, interrupted=0, attempts=2, partial=True)
            )

    def test_qa_ambiguity_reconciles_by_attempt_without_reclassifying_legacy_counts(self):
        self.record["items"] = ["one"]
        qa = dict(executed=1, passed=0, failed=0, interrupted=0, ambiguous=2, partial=True)
        first = dict(qa=qa, qa_ambiguity=dict(context=1, conflict=1))
        for run in ("first", "replay"):
            self.write(run, 1, 11, session="same", native=first)
        self.write(
            "retry",
            1,
            13,
            "recovery",
            snapshot=True,
            native=dict(qa=qa, qa_ambiguity=dict(context=1, unclear_result=1)),
        )
        report = self.report()
        self.assertEqual(report["attempts"]["batch-first"]["1-1"]["qa_ambiguity"], first["qa_ambiguity"])
        for total in (report["items"][1], report["session"], report["batch"]):
            self.assertEqual(total["qa_ambiguity"], dict(context=2, conflict=1, unclear_result=1))
            self.assertEqual(total["developer_qa"], dict(qa, executed=2, ambiguous=4))
        self.write("older", 1, 15, native=dict(qa=qa))
        mixed = self.report()
        self.assertNotIn("qa_ambiguity", mixed["batch"])
        self.assertEqual(mixed["batch"]["developer_qa"], dict(qa, executed=3, ambiguous=6))
        self.assertNotIn("qa_ambiguity", mixed["attempts"]["batch-older"]["1-1"])
        self.assertEqual(mixed["attempts"]["batch-first"], report["attempts"]["batch-first"])

    def test_qa_ambiguity_rejects_untrusted_or_inconsistent_detail(self):
        qa = dict(executed=0, passed=0, failed=0, interrupted=0, ambiguous=1)
        legacy = accounting.totals([dict(native=dict(qa=qa))])
        for detail in (
            {"secret-path": 1},
            {"command": "secret"},
            {"command": True},
            {"command": 2},
            {"command": -1, "context": 2},
            ["secret"],
        ):
            with self.subTest(detail=detail):
                self.assertEqual(accounting.totals([dict(native=dict(qa=qa, qa_ambiguity=detail))]), legacy)
        # Invalid totals in separate attempts cannot compensate for one another.
        rows = [dict(native=dict(qa=dict(qa, ambiguous=2), qa_ambiguity=dict(command=n))) for n in (3, 1)]
        self.assertNotIn("qa_ambiguity", accounting.totals(rows))

    def test_same_attempt_qa_differences_survive_offsetting_claims(self):
        self.record["items"].append("feature")
        for name, start, claimed, actual in (("a", 11, 80, 1), ("b", 13, 1, 80), ("c", 15, 1, 1)):
            self.write(
                name,
                1,
                start,
                summary_source="qwen",
                worker_status="ready",
                summary=f"QA: {claimed} passed, 0 failed, 0 interrupted.",
                native=dict(qa=dict(executed=actual, passed=actual, failed=0, interrupted=0, ambiguous=0)),
            )
        report = self.report()
        for total in (report["batch"], report["session"], report["items"][1]):
            self.assertEqual(total["reported_qa"]["passed"], total["developer_qa"]["passed"])
            self.assertEqual(total["qa_count_differences"], 2)
        self.assertEqual(report["attempts"]["batch-a"]["1-1"]["qa_count_differences"], 1)
        self.assertNotIn("qa_count_differences", report["attempts"]["batch-c"]["1-1"])

    def test_only_comparable_qa_counts_can_disagree(self):
        claim = dict(
            summary_source="qwen", worker_status="blocked", summary="QA: 1 passed, 0 failed, 0 interrupted."
        )
        observed = dict(executed=1, passed=0, failed=1, interrupted=0, ambiguous=0)

        def compare(**changes):
            return accounting.totals([dict(claim, native=dict(qa=observed | changes))])

        self.assertEqual(compare()["qa_count_differences"], 1)
        self.assertEqual(compare(failed=0, interrupted=1)["qa_count_differences"], 1)
        snapshot = accounting.totals([dict(claim, snapshot=True, native=dict(qa=observed))])
        self.assertTrue(snapshot["reported_qa"]["partial"])
        for row in (compare(partial=True), compare(ambiguous=1), compare(executed=2), snapshot):
            self.assertNotIn("qa_count_differences", row)
            self.assertTrue(row["developer_qa"]["partial"])
            self.assertEqual(row["developer_qa"]["failed"], 1)
        for row in (
            compare(executed=0, failed=0),
            compare(passed=False),
            accounting.totals([claim]),
            accounting.totals([dict(native=dict(qa=observed))]),
        ):
            self.assertNotIn("qa_count_differences", row)

    def test_combined_followup_cost_keeps_independent_denominators(self):
        rows = [
            dict(launched=True, kind=kind, qwen_s=seconds, qwen_started=start, usage=dict(output=output))
            for kind, start, seconds, output in (
                ("initial", 10, 4, 10),
                ("correction", 14, 2, 6),
                ("recovery", 17, 1, 4),
            )
        ]

        def cost(**change):
            return accounting.totals([*rows[:2], rows[2] | change])["followup"]

        combined = accounting.totals([*rows, dict(launched=False, qwen_started=19, qwen_s=1)])
        self.assertEqual(combined["correction_pct"], 25)
        self.assertEqual(
            combined["followup"],
            dict(qwen_s=3, time_pct=37.5, output=10, output_pct=50, output_partial=False),
        )
        for change in (dict(qwen_started=15), dict(snapshot=True), dict(qwen_s=None)):
            self.assertIsNone(cost(**change)["time_pct"])
            self.assertIsNone(cost(**change)["qwen_s"])
        self.assertEqual(cost(qwen_s=None)["output_pct"], 50)
        partial = cost(usage={})
        self.assertTrue(partial["output_partial"])
        self.assertEqual(partial["output"], 6)
        self.assertEqual(partial["output_pct"], 37.5)
        self.assertTrue(cost(outcome="interrupted")["output_partial"])
        zeros = accounting.totals([r | dict(usage=dict(output=0), qwen_s=0) for r in rows])["followup"]
        self.assertIsNone(zeros["output_pct"])
        self.assertIsNone(zeros["time_pct"])
        self.assertNotIn("followup", accounting.totals(rows[:2]))
        self.assertNotIn("followup", accounting.totals([*rows, {}]))
        self.assertNotIn("followup", accounting.totals([*rows, dict(launched=True, kind="unknown")]))

    def test_qa_claim_needs_a_worker_report_and_explicit_counts(self):
        row = dict(
            summary_source="qwen", worker_status="blocked", summary="QA: 0 passed, 0 failed, 1 interrupted."
        )
        totals = accounting.totals([row])
        self.assertNotIn("developer_qa", totals)
        self.assertEqual(totals["reported_qa"]["interrupted"], 1)
        claim = row["summary"].removesuffix(".")
        reported = accounting.totals([row | dict(summary=claim + " (cancelled by user)")])
        self.assertEqual(reported, totals)
        for change in (
            dict(summary=claim),
            dict(summary=claim + " tests"),
            dict(summary=claim + ", maybe more"),
            dict(summary_source="check"),
            dict(worker_status=None),
            dict(investigate=True),
            dict(summary="Example " + row["summary"]),
            dict(summary="QA: N passed, N failed, N interrupted."),
            dict(summary="QA: -1 passed, 0 failed, 1 interrupted."),
            dict(summary="QA: 1 passed, [truncated]"),
            dict(summary=None),
        ):
            self.assertNotIn("reported_qa", accounting.totals([row | change]))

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

    def test_status_alone_preserves_subtotal_without_final_timing_shares(self):
        self.record["items"] = ["one"]
        self.record["sessions"][0]["end"] = 20
        self.write("a", 1, 11, qwen_s=2)
        self.write("b", 1, 14, "correction", snapshot=True, qwen_s=3)
        session = self.report()["session"]
        self.assertEqual((session["qwen_s"], session["correction_s"]), (5, 3))
        self.assertFalse(session["timing_complete"])
        for key in ("correction_pct", "qwen_pct", "outside_s"):
            self.assertIsNone(session[key])

    def test_missing_usage_share_weights_all_workers_and_resumed_assignments(self):
        self.record["items"] = ["one"]
        native = dict(
            inference_requests=4,
            request_successes=4,
            request_failures=0,
            request_interruptions=0,
            measured_requests=3,
            auxiliary_measurements=1,
            missing_usage=1,
            missing_ms=1500,
            coverage_partial=True,
        )
        self.write("a", 1, 11, native=native, qwen_s=2)
        self.record["sessions"].append(dict(start=20, end=40))
        clean = dict(native, measured_requests=4, missing_usage=0, missing_ms=0, coverage_partial=False)
        self.write("b", 1, 21, "correction", native=clean, qwen_s=8)
        report = self.report()
        self.assertEqual(report["attempts"]["batch-a"]["1-1"]["missing_usage_pct"], 75)
        self.assertNotIn("missing_usage_pct", report["session"])
        for totals in (report["batch"], report["items"][1]):
            self.assertEqual(totals["missing_usage_s"], 1.5)
            self.assertEqual(totals["missing_usage_pct"], 15)
            self.assertTrue(totals["coverage_partial"])

        first = dict(qwen_started=11, qwen_s=2, native=native)
        second = dict(qwen_started=21, qwen_s=8, native=clean)
        # An unsuccessful launch still contributes setup time to qwen_s.
        setup = dict(launched=False, qwen_started=15, qwen_s=2)
        mixed = accounting.totals([first, setup, second])
        self.assertEqual((mixed["qwen_s"], mixed["missing_usage_pct"]), (12, 12.5))
        for bad in (
            dict(setup, qwen_started=None),
            dict(setup, qwen_s=None),
            dict(second, snapshot=True),
            dict(second, qwen_started=12),
            dict(second, qwen_s=None),
            dict(second, native={}),
            dict(second, native=dict(clean, outcomes_partial=True)),
            dict(second, native=dict(clean, measured_requests=2)),
            dict(second, native=dict(clean, missing_ms=None)),
            dict(second, native=dict(clean, missing_ms=100)),
            dict(second, native=dict(native, missing_ms=9000)),
        ):
            with self.subTest(bad=bad):
                self.assertNotIn("missing_usage_pct", accounting.totals([first, bad]))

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

    def test_m12_arithmetic_and_weighted_assignment_throughput(self):
        self.record["items"] = ["initial", "follow-up"]
        self.record["sessions"][0].update(start=0, end=4074.926)
        # Synthetic split. Only the sums are diagnostic controls.
        for run, item, kind, start, duration, output, thought, ms, requests, effort in (
            ("a", 1, "initial", 1, 1000, 50000, 30000, 750000, 90, "low"),
            ("b", 1, "correction", 1100, 2079.977, 100000, 70000, 1500000, 100, "high"),
            ("c", 2, "initial", 3200, 648.831, 33260, 23705, 576857, 56, "low"),
        ):
            self.write(
                run,
                item,
                start,
                kind,
                qwen_s=duration,
                requested_reasoning_effort=effort,
                usage=dict(output=output, partial=[]),
                native=dict(
                    usage=dict(
                        output=output,
                        reasoning=thought,
                        matched_output=output,
                        matched_reasoning=thought,
                        partial=[],
                    ),
                    generation_tokens=output,
                    generation_ms=ms,
                    inference_requests=requests,
                ),
            )
        result = self.report()
        session = result["session"]
        self.assertEqual(session["usage"]["reasoning"], 123705)
        self.assertEqual(session["inference_requests"], 246)
        self.assertEqual(session["generation_coverage"]["tokens"], 183260)
        self.assertEqual(session["generation_coverage"]["seconds"], 2826.857)
        self.assertEqual(session["effective_coverage"]["seconds"], 3728.808)
        self.assertEqual(
            [
                f"{v:.1f}"
                for v in (
                    session["usage"]["think_pct"],
                    session["generation_tps"],
                    session["effective_tps"],
                    session["qwen_pct"],
                    session["correction_pct"],
                )
            ],
            ["67.5", "64.8", "49.1", "91.5", "55.8"],
        )
        minutes, seconds = divmod(round(session["outside_s"]), 60)
        self.assertEqual(f"{minutes:02d}:{seconds:02d}", "05:46")
        self.assertEqual(result["items"][1]["effort"], "Mixed")
        self.assertAlmostEqual(result["items"][1]["effective_tps"], 150000 / 3079.977)
        self.assertAlmostEqual(result["attempts"]["batch-c"]["1-1"]["generation_tps"], 33260 / 576.857)
        self.assertEqual(result["batch"]["generation_tps"], session["generation_tps"])

    def test_duration_gaps_and_confirmed_zero(self):
        row = dict(
            launched=True,
            usage={"output": 0, "partial": []},
            qwen_s=12,
            native=dict(generation_tokens=0, generation_ms=1),
        )
        for invalid in (0, -1, None, True, float("inf"), float("nan")):
            effective = accounting.totals(
                [dict(row, native=dict(row["native"], generation_ms=invalid, duration_ms=100))]
            )
            self.assertEqual(effective["effective_tps"], 0)
            self.assertIsNone(effective["generation_tps"])
            generation = accounting.totals([dict(row, qwen_s=invalid)])
            self.assertIsNone(generation["effective_tps"])
            self.assertEqual(generation["generation_tps"], 0)
        legacy = dict(launched=True, usage={"output": 50, "partial": []}, qwen_s=1)
        mixed = accounting.totals([row, legacy, {}])
        self.assertTrue(mixed["generation_coverage"]["partial"])
        self.assertEqual(mixed["generation_coverage"]["attempts"], 1)
        self.assertTrue(mixed["effective_coverage"]["partial"])
        self.assertEqual(mixed["effective_tps"], 50 / 13)
        self.assertIsNone(mixed["inference_requests"])
        self.assertNotIn("think_pct", mixed["usage"])
        self.assertNotIn("developer_qa", mixed)

    def test_weighted_request_failures_latency_and_compactions(self):
        self.record["items"] = ["one", "two"]
        session = self.record["sessions"][0]
        session.update(end=60)
        for name, start, peak, before, after, ms, samples, duration in (
            ("a", 12, 900, 800, 200, 2000, 1, 10),
            ("b", 25, 1200, 1200, 600, 3000, 3, 30),
        ):
            self.write(
                name,
                1,
                start,
                session=name,
                qwen_s=duration,
                native=dict(
                    peak_context=peak,
                    ttft_ms=ms,
                    ttft_responses=samples,
                    inference_requests=samples + 1,
                    request_successes=samples,
                    failed_ms=ms,
                    compactions=dict(successes=1, pairs=1, before=before, after=after),
                    request_failures=1,
                    request_interruptions=0,
                    retry_notices=2,
                    fallback_notices=0,
                ),
            )
        report = self.report()
        self.assertEqual(report["attempts"]["batch-b"]["1-1"]["failure_pct"], 25)
        for row in (report["items"][1], report["session"], report["batch"]):
            self.assertEqual(row["peak_context"], 1200)
            self.assertNotIn("peak_utilization", row)
            self.assertEqual(row["failure_pct"], 200 / 6)
            self.assertEqual(row["ttft"]["mean_ms"], 1250)
            self.assertEqual(row["compactions"]["reduction_pct"], 60)
            self.assertEqual(row["compactions"]["reduction"], 1200)
            self.assertEqual(
                row["failure_time"], dict(failures=2, seconds=5, worker_s=40, pct=12.5, partial=False)
            )
            self.assertEqual(row["qwen_s"], 40)
            self.assertEqual((row["request_failures"], row["retry_notices"]), (2, 4))
        self.assertEqual(report["session"]["outside_s"], 10)
        self.write("c", 2, 56, session="c", native=dict(peak_context=1600, auxiliary_ms=5000))
        partial = self.report()["session"]
        self.assertEqual(partial["peak_context"], 1600)
        self.assertNotIn("auxiliary", partial)
        self.assertTrue(partial["notices_partial"] and partial["outcomes_partial"])
        self.assertEqual(
            partial["failure_time"], dict(failures=2, seconds=5, worker_s=40, pct=12.5, partial=True)
        )

    def test_failure_time_needs_consistent_worker_boundaries_and_matched_coverage(self):
        native = dict(
            inference_requests=4,
            request_successes=3,
            request_failures=1,
            request_interruptions=0,
            failed_ms=800,
        )
        one = dict(qwen_started=10, qwen_s=1, native=native)
        clean = dict(
            qwen_started=11,
            qwen_s=3,
            native=dict(native, request_failures=0, request_successes=4, failed_ms=0),
        )
        self.assertEqual(accounting.totals([clean])["failure_pct"], 0)
        self.assertEqual(accounting.totals([clean])["failure_time"]["pct"], 0)
        both = accounting.totals([one, clean])
        self.assertEqual(
            both["failure_time"], dict(failures=1, seconds=0.8, worker_s=4, pct=20, partial=False)
        )
        self.assertEqual(both["failure_pct"], 12.5)
        overlap = accounting.totals([one, dict(clean, qwen_started=10.9)])
        self.assertNotIn("failure_time", overlap)
        self.assertEqual(overlap["failure_pct"], 12.5)
        for bad in (
            dict(qwen_started=None),
            dict(qwen_s=None),
            dict(qwen_s=float("nan")),
            dict(qwen_s=0),
            dict(qwen_s=0.5),
            dict(snapshot=True),
            dict(native=dict(native, failed_ms=-1)),
            dict(native=dict(native, failed_ms=True)),
            dict(native=dict(native, failed_ms=None)),
        ):
            partial = accounting.totals([dict(one, **bad), clean])
            self.assertNotIn("failure_time", partial)
            self.assertEqual(partial["failure_pct"], 12.5)
        self.assertNotIn(
            "failure_pct", accounting.totals([dict(one, native=dict(native, inference_requests=2))])
        )
        mixed = accounting.totals([one, dict(one, qwen_started=11, native=dict(native, failed_ms=None))])
        self.assertEqual(mixed["request_failures"], 2)
        self.assertEqual(
            mixed["failure_time"], dict(failures=1, seconds=0.8, worker_s=1, pct=80, partial=True)
        )
        self.assertEqual(
            accounting.totals([dict(one, native=dict(native, failed_ms=0))])["failure_time"]["pct"], 0
        )
        legacy = dict(qwen_started=20, qwen_s=4, native=dict(inference_requests=10))
        self.assertNotIn("failure_time", accounting.totals([legacy]))
        partial = accounting.totals([one, legacy])
        self.assertEqual(
            partial["failure_time"], dict(failures=1, seconds=0.8, worker_s=1, pct=80, partial=True)
        )
        self.assertTrue(partial["outcomes_partial"])
        self.assertEqual(partial["failure_pct"], 25)

    def test_interrupted_subsets_overlap_without_adding_or_scaling(self):
        observed = dict(
            usage=dict(output=20, reasoning=5, matched_output=20, matched_reasoning=5, partial=[]),
            partial=True,
        )
        for stream in (16, 20, 23):
            row = dict(usage=dict(output=stream, partial=["output"]), native=observed, qwen_s=2)
            total = accounting.totals([row])
            self.assertEqual(total["effective_coverage"]["tokens"], max(stream, 20))
            self.assertTrue(total["effective_coverage"]["partial"])
            self.assertEqual(total["usage"]["matched_output"], 20)
            self.assertEqual(total["usage"]["think_pct"], 25)

    def test_native_pair_aliases_conflicts_and_replayed_attempt(self):
        raw = dict(output_tokens=12, input_tokens=10, total_tokens=22, thoughtsTokenCount=7)
        self.assertEqual(accounting._counts(raw)["matched_reasoning"], 7)
        self.assertNotIn("reasoning", accounting._counts(dict(raw, thoughts_token_count=4)))
        self.assertNotIn("matched_output", accounting._counts(dict(raw, total_tokens=1000)))
        observed = dict(
            inference_requests=3,
            request_successes=2,
            request_failures=1,
            request_interruptions=0,
            failed_ms=550,
            usage=dict(output=12, reasoning=7, matched_output=12, matched_reasoning=7, partial=[]),
            qa=dict(executed=1, passed=1, failed=0, interrupted=0, ambiguous=0),
        )
        stream = dict(output=12, reasoning=4, matched_output=12, matched_reasoning=4, partial=[])
        self.assertEqual(accounting.reconcile(stream, observed), stream)
        self.record["items"] = ["one"]
        for run in ("one", "duplicate"):
            self.write(run, 1, 11, session="same", native=observed, usage=stream)
        totals = self.report()["batch"]
        self.assertEqual(
            (totals["launches"], totals["inference_requests"], totals["developer_qa"]["passed"]), (1, 3, 1)
        )
        self.assertTrue(totals["partial_activity"])
        self.assertEqual(totals["usage"]["reasoning"], 4)
        self.assertEqual(totals["request_failures"], 1)
        self.assertEqual(totals["failure_time"]["seconds"], 0.55)
        for run in ("later", "repeated"):
            self.write(run, 1, 15, session="same", native=observed, usage=stream)
        disputed = self.report()["batch"]
        self.assertEqual(disputed["launches"], 2)
        self.assertEqual(disputed["usage"]["output"], 24)
        self.assertIsNone(disputed["inference_requests"])
