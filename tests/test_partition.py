"""Shard partitions and manifests, checked with synthetic tests instead of the real suite."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import offline


class Leaf:
    """Stand-in test whose identifier is fixed, so partitions and manifests stay deterministic."""

    def __init__(self, name):
        self._name = name

    def __call__(self, result):
        raise AssertionError("synthetic leaves must never run")

    def id(self):
        return self._name


def leaves(count, prefix):
    return [Leaf(f"{prefix}.{index}") for index in range(count)]


class PartitionTest(unittest.TestCase):
    def test_flatten_descends_in_discovery_order(self):
        expected = leaves(2, "a") + leaves(2, "b") + leaves(4, "c")
        suite = unittest.TestSuite(
            [
                expected[0],
                unittest.TestSuite([expected[1], unittest.TestSuite(expected[2:6])]),
                unittest.TestSuite([]),
                unittest.TestSuite([unittest.TestSuite(expected[6:])]),
            ]
        )
        self.assertEqual(list(offline.flatten(suite)), expected)

    def test_flatten_keeps_real_suites_and_leaves(self):
        def body():
            pass

        cases = [unittest.FunctionTestCase(body) for _ in range(3)]
        suite = unittest.TestSuite([unittest.TestSuite(cases[:2]), unittest.TestSuite([]), cases[2]])
        self.assertEqual(list(offline.flatten(suite)), cases)
        self.assertEqual(list(offline.flatten(unittest.TestSuite([]))), [])

    def test_uneven_partitions_cover_every_test_once(self):
        all_ids = [leaf.id() for leaf in leaves(10, "tests.test_partition.Leaf")]
        shards = [offline.partition(all_ids, index, 3) for index in (1, 2, 3)]
        self.assertEqual([len(ids) for ids in shards], [4, 3, 3])
        pooled = [name for ids in shards for name in ids]
        self.assertEqual(sorted(pooled), sorted(all_ids))
        self.assertEqual(len(pooled), len(set(pooled)))
        self.assertEqual(len(pooled), len(all_ids))

    def test_partition_spreads_a_long_group_and_keeps_order(self):
        all_ids = [f"tests.test_cli.Case.test_{index:02d}" for index in range(12)]
        for count in (4, 8):
            shards = [offline.partition(all_ids, index, count) for index in range(1, count + 1)]
            self.assertEqual(shards, [all_ids[position::count] for position in range(count)])
            for ids in shards:
                self.assertTrue(all("test_cli" in name for name in ids))
                positions = [all_ids.index(name) for name in ids]
                self.assertEqual(positions, sorted(positions))

    def test_partition_boundary_and_empty_selection(self):
        all_ids = ["a", "b", "c"]
        self.assertEqual(offline.partition(all_ids, 1, 1), all_ids)
        self.assertEqual(offline.partition(all_ids, 3, 3), ["c"])
        self.assertEqual(offline.partition(all_ids, 4, 8), [])
        self.assertEqual(offline.partition(all_ids, 8, 8), [])
        self.assertEqual(offline.partition([], 1, 8), [])
        self.assertEqual(offline.partition(all_ids, 1, 8), ["a"])

    def test_clean_counts_report_no_problems(self):
        self.assertEqual(offline.count_problems(["a", "b", "c"], ["b"], 1, ["b"]), [])
        self.assertEqual(offline.count_problems([], [], 0, []), [])

    def test_duplicate_ids_are_rejected(self):
        problems = offline.count_problems(["a", "b", "a", "c"], ["a"], 1, ["a"])
        self.assertEqual(problems, ["duplicate test IDs: a"])
        self.assertEqual(offline.count_problems(["c", "c", "a"], ["c"], 1, ["c"]), ["duplicate test IDs: c"])

    def test_count_mismatches_are_rejected(self):
        self.assertEqual(
            offline.count_problems(["a", "b", "c"], ["a"], 1, ["a", "b", "c"]),
            ["selected 1 tests, expected 3"],
        )
        self.assertEqual(
            offline.count_problems(["a", "b"], ["a", "b"], 1, ["a", "b"]),
            ["ran 1 tests, expected 2"],
        )
        self.assertEqual(
            offline.count_problems(["a", "b", "c"], ["b"], 1, ["a"]),
            ["selected tests are not the round-robin slice of the discovered IDs"],
        )
        problems = offline.count_problems(["a", "a"], ["a"], 0, ["a", "b"])
        self.assertEqual(len(problems), 3)

    def test_manifest_records_ordered_ids_and_the_run_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "manifest.json"
            offline.write_manifest(path, ["c", "a", "b"], ["b"], 1)
            payload = json.loads(path.read_text())
        self.assertEqual(list(payload), ["all", "selected", "ran"])
        self.assertEqual(payload, {"all": ["c", "a", "b"], "selected": ["b"], "ran": 1})

    def test_shard_numbers_accept_only_positive_decimals(self):
        self.assertEqual(offline.shard_number("1"), 1)
        self.assertEqual(offline.shard_number("08"), 8)
        for raw in ("0", "000", "-1", "1.5", "+2", " 2", "2 ", "", "two", "0x2", "1_0", "١"):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    offline.shard_number(raw)

    def test_shard_arguments_are_validated_before_running(self):
        args, shard = offline.parse_args([])
        self.assertIsNone(shard)
        self.assertFalse(args.profile)
        _, shard = offline.parse_args(["--shard", "01", "2"])
        self.assertEqual(shard, (1, 2))
        _, shard = offline.parse_args(["--shard", "1", "8"])
        self.assertEqual(shard, (1, 8))

    def test_unusable_arguments_are_rejected(self):
        cases = [
            (["--manifest", "m.json"], "--manifest is only valid together with --shard"),
            (["--shard", "1", "3", "--integration-go"], "unrecognized arguments: --integration-go"),
            (["--shard", "1", "9"], "--shard COUNT must be at most 8, got 9"),
            (["--shard", "4", "3"], "--shard INDEX must be within 1..3, got 4"),
            (["--shard", "0", "3"], "expected a positive decimal integer, got '0'"),
            (["--shard", "1", "3.0"], "expected a positive decimal integer, got '3.0'"),
            (["--shard", "1", ""], "expected a positive decimal integer, got ''"),
        ]
        for argv, message in cases:
            with self.subTest(argv=argv):
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as caught:
                    offline.parse_args(argv)
                self.assertEqual(caught.exception.code, 2)
                self.assertIn(message, stderr.getvalue())

    def test_manifest_needs_a_file_argument(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as caught:
            offline.parse_args(["--shard", "1", "3", "--manifest"])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("--manifest", stderr.getvalue())

    def test_shard_without_both_numbers_is_rejected(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as caught:
            offline.parse_args(["--shard", "1"])
        self.assertEqual(caught.exception.code, 2)
        self.assertTrue(stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
