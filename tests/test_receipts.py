"""Offline regressions for the signed validation receipt helpers."""
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest

import receipts


class ReceiptTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.path = self.root / "receipts.jsonl"
        self.plan = receipts.bind({"args": ["make", "qa"], "infra": "a" * 64},
                                  "attempt-1")

    def patch(self, name, value):
        original = getattr(receipts, name)
        self.addCleanup(setattr, receipts, name, original)
        setattr(receipts, name, value)

    def test_bind_returns_fresh_keyed_copy(self):
        plan = {"args": ["make", "qa"], "nested": {"keep": 1}}
        first = receipts.bind(plan, "attempt-1")
        second = receipts.bind(plan, "attempt-1")
        self.assertEqual(plan, {"args": ["make", "qa"], "nested": {"keep": 1}})
        self.assertNotIn("receipt_key", plan)
        self.assertNotIn("attempt", plan)
        self.assertEqual(first["attempt"], "attempt-1")
        self.assertEqual(first["args"], ["make", "qa"])
        self.assertRegex(first["receipt_key"], r"^[0-9a-f]{64}$")
        self.assertNotEqual(first["receipt_key"], second["receipt_key"])
        first["nested"]["keep"] = 2
        self.assertEqual(plan["nested"]["keep"], 1)
        with self.assertRaises(ValueError):
            receipts.bind(["not", "json"], "attempt-1")
        with self.assertRaises(ValueError):
            receipts.bind({}, "")

    def test_append_writes_private_line_without_plan_or_key(self):
        receipts.append(self.path, self.plan, True, 10.0, 1.5, "b" * 64)
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        text = self.path.read_text()
        stored = json.loads(text)
        self.assertEqual(text.count("\n"), 1)
        self.assertEqual(set(stored), {"event", "passed", "started", "elapsed_s",
                                       "tree", "index", "prev", "sig"})
        self.assertEqual(stored["event"], "developer_qa")
        self.assertEqual(stored["index"], 0)
        self.assertIsNone(stored["prev"])
        self.assertNotIn(self.plan["receipt_key"], text)
        self.assertNotIn("make", text)
        self.assertEqual(receipts.read(self.path, self.plan), [stored])

    def test_read_missing_file_is_empty(self):
        self.assertEqual(receipts.read(self.path, self.plan), [])
        self.assertEqual(receipts.read(self.root / "absent" / "x.jsonl", self.plan), [])

    def test_failed_event_is_valid_and_null_tree_refused_when_passed(self):
        receipts.append(self.path, self.plan, False, 5.0, 2.0, None)
        events = receipts.read(self.path, self.plan)
        self.assertFalse(events[0]["passed"])
        self.assertIsNone(events[0]["tree"])
        with self.assertRaisesRegex(ValueError, "tree"):
            receipts.append(self.path, self.plan, True, 6.0, 1.0, None)
        for bad in ("c" * 63, "C" * 64, "z" * 64, 64):
            with self.assertRaisesRegex(ValueError, "tree"):
                receipts.append(self.path, self.plan, True, 6.0, 1.0, bad)
        self.assertEqual(len(receipts.read(self.path, self.plan)), 1)

    def test_bad_field_types_and_values_refused(self):
        cases = [dict(passed=1), dict(passed="true"),
                 dict(started=-1.0), dict(started=float("inf")),
                 dict(started=float("nan")), dict(started=True),
                 dict(started="10.0"), dict(elapsed_s=-0.5),
                 dict(elapsed_s=float("inf"))]
        for case in cases:
            fields = dict(passed=True, started=10.0, elapsed_s=1.5, tree="b" * 64)
            fields.update(case)
            with self.assertRaises(ValueError):
                receipts.append(self.path, self.plan, **fields)
        self.assertFalse(self.path.exists())

    def test_chain_grows_and_rejects_reorder_duplicate_and_replay(self):
        for i in range(3):
            receipts.append(self.path, self.plan, True, float(i), 0.5, "b" * 64)
        events = receipts.read(self.path, self.plan)
        self.assertEqual([e["index"] for e in events], [0, 1, 2])
        self.assertIsNone(events[0]["prev"])
        self.assertEqual(events[1]["prev"], events[0]["sig"])
        self.assertEqual(events[2]["prev"], events[1]["sig"])
        lines = self.path.read_text().splitlines(keepends=True)
        self.path.write_text("".join([lines[1], lines[0], lines[2]]))
        with self.assertRaises(ValueError):
            receipts.read(self.path, self.plan)
        self.path.write_text("".join(lines) + lines[0])
        with self.assertRaises(ValueError):
            receipts.read(self.path, self.plan)

    def test_tampered_records_fail_closed(self):
        receipts.append(self.path, self.plan, True, 10.0, 1.5, "b" * 64)
        line = self.path.read_text()
        good = json.loads(line)
        for bad in [line.rstrip(), '{"passed":false,' + line[1:]]:
            self.path.write_text(bad)
            with self.assertRaises(ValueError):
                receipts.read(self.path, self.plan)
        for field, value in (("passed", False), ("tree", "c" * 64),
                             ("started", 11.0), ("sig", "c" * 64),
                             ("event", "other"), ("index", 1)):
            self.path.write_text(json.dumps(dict(good, **{field: value}), sort_keys=True, separators=(",", ":")) + "\n")
            with self.assertRaises(ValueError):
                receipts.read(self.path, self.plan)
        self.path.write_text(json.dumps(dict(good, attempt="attempt-1")) + "\n")
        with self.assertRaisesRegex(ValueError, "keys"):
            receipts.read(self.path, self.plan)
        self.path.write_text(json.dumps(good)[:-2] + "\n")
        with self.assertRaisesRegex(ValueError, "malformed"):
            receipts.read(self.path, self.plan)
        self.path.write_text(line + "\n")
        with self.assertRaisesRegex(ValueError, "blank"):
            receipts.read(self.path, self.plan)
        self.path.write_text(json.dumps(dict(good, started=float("nan"))) + "\n")
        with self.assertRaisesRegex(ValueError, "finite"):
            receipts.read(self.path, self.plan)

    def test_wrong_plan_key_and_attempt_refuse(self):
        receipts.append(self.path, self.plan, True, 10.0, 1.5, "b" * 64)
        same_attempt = receipts.bind({"args": ["make", "qa"], "infra": "a" * 64},
                                     "attempt-1")
        other_attempt = receipts.bind({"args": ["make", "qa"], "infra": "a" * 64},
                                      "attempt-2")
        wrong_plan = receipts.bind({"args": ["make", "test"]}, "attempt-1")
        for plan in (same_attempt, other_attempt, wrong_plan, dict(self.plan, attempt="new"),
                     dict(self.plan, args=["make", "test"])):
            with self.assertRaises(ValueError):
                receipts.read(self.path, plan)
        with self.assertRaisesRegex(ValueError, "not bound"):
            receipts.read(self.path, {"attempt": "attempt-1"})
        with self.assertRaises(ValueError):
            receipts.append(self.path, {"attempt": "attempt-1"},
                            True, 10.0, 1.5, "b" * 64)
        self.assertEqual(len(self.path.read_text().splitlines()), 1)

    def test_event_and_byte_limits_fail_closed(self):
        for i in range(receipts.MAX_EVENTS):
            receipts.append(self.path, self.plan, True, float(i), 0.25, "b" * 64)
        self.assertEqual(len(receipts.read(self.path, self.plan)),
                         receipts.MAX_EVENTS)
        with self.assertRaisesRegex(ValueError, "events"):
            receipts.append(self.path, self.plan, True, 9.0, 0.25, "b" * 64)
        self.patch("MAX_EVENTS", 2)
        with self.assertRaisesRegex(ValueError, "events"):
            receipts.read(self.path, self.plan)
        self.patch("MAX_BYTES", 16)
        with self.assertRaisesRegex(ValueError, "bytes"):
            receipts.read(self.path, self.plan)

    def test_append_byte_limit(self):
        receipts.append(self.path, self.plan, True, 10.0, 1.5, "b" * 64)
        self.patch("MAX_BYTES", self.path.stat().st_size)
        with self.assertRaisesRegex(ValueError, "bytes"):
            receipts.append(self.path, self.plan, True, 11.0, 1.5, "b" * 64)
        self.assertEqual(len(receipts.read(self.path, self.plan)), 1)

    def test_append_refuses_tampered_existing_file(self):
        receipts.append(self.path, self.plan, True, 10.0, 1.5, "b" * 64)
        record = json.loads(self.path.read_text())
        record["passed"] = False
        self.path.write_text(json.dumps(record) + "\n")
        with self.assertRaises(ValueError):
            receipts.append(self.path, self.plan, True, 11.0, 1.5, "b" * 64)
        self.assertEqual(len(self.path.read_text().splitlines()), 1)

    def test_unsafe_paths_refused(self):
        receipts.append(self.path, self.plan, True, 10.0, 1.5, "b" * 64)
        link = self.root / "link.jsonl"
        link.symlink_to(self.path)
        with self.assertRaises(ValueError):
            receipts.read(link, self.plan)
        with self.assertRaises(ValueError):
            receipts.append(link, self.plan, True, 11.0, 1.5, "b" * 64)
        fifo = self.root / "pipe"
        os.mkfifo(fifo)
        with self.assertRaisesRegex(ValueError, "regular file"):
            receipts.read(fifo, self.plan)
        with self.assertRaisesRegex(ValueError, "regular file"):
            receipts.append(fifo, self.plan, True, 11.0, 1.5, "b" * 64)
        hard = self.root / "hard.jsonl"
        os.link(self.path, hard)
        with self.assertRaisesRegex(ValueError, "single link"):
            receipts.read(self.path, self.plan)
        os.unlink(hard)
        self.path.chmod(0o644)
        with self.assertRaisesRegex(ValueError, "owner-only"):
            receipts.read(self.path, self.plan)
        with self.assertRaisesRegex(ValueError, "owner-only"):
            receipts.append(self.path, self.plan, True, 11.0, 1.5, "b" * 64)
        self.path.chmod(0o600)
        with self.assertRaisesRegex(ValueError, "regular file"):
            receipts.read(self.root, self.plan)
        self.assertEqual(len(receipts.read(self.path, self.plan)), 1)


if __name__ == "__main__":
    unittest.main()
