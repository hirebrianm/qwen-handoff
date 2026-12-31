"""Host deadlines, independent of actual timezone or passage of time."""

import unittest
from datetime import datetime
from unittest.mock import patch

import budget


class BudgetTest(unittest.TestCase):
    def test_midnight_retry_expiry_and_explicit_resumption(self):
        zone = "America/Chicago"
        now = budget.resolve(datetime(2026, 12, 22, 23, 58), zone)
        stop = budget.resolve(datetime(2026, 12, 23, 0, 3), zone)
        with patch.object(budget, "time") as clock:
            clock.time.return_value = now.timestamp()
            clock.monotonic.return_value = 100
            plan = budget.Budget.start(stop)
            self.assertEqual(plan.limit(reserve=60, minimum=30, cap=90), 90)
            clock.time.return_value -= 600
            clock.monotonic.return_value += 180
            # Another interpreter on the same clock must retain the original cutoff.
            plan = budget.Budget(plan.deadline)
            self.assertEqual(plan.limit(reserve=60, minimum=30), 60)
            clock.monotonic.return_value += 31
            with self.assertRaises(TimeoutError):
                plan.limit(reserve=60, minimum=30)
            clock.monotonic.return_value += 100
            with self.assertRaises(TimeoutError):
                plan.limit(reserve=0, minimum=1)
            with self.assertRaises(PermissionError):
                plan.resume(authorized=False, cutoff=None)
            fresh = plan.resume(authorized=True, cutoff=None)
            self.assertIsNone(fresh.limit(reserve=0, minimum=1))
            self.assertEqual(fresh.limit(reserve=0, minimum=1, cap=30), 30)

    def test_launch_minimum_gates_the_remaining_window_without_slicing_it(self):
        plan = budget.Budget(deadline=3600)
        with patch.object(budget.time, "monotonic", return_value=120) as now:
            # 58 minutes left, with ten for remaining session obligations.
            self.assertEqual(plan.limit(reserve=600, minimum=300), 2880)
            # Finishing early leaves the unused allowance for the next batch.
            now.return_value += 240
            self.assertEqual(plan.limit(reserve=600, minimum=900), 2640)
            now.return_value = 1500
            self.assertEqual(plan.limit(reserve=600, minimum=300), 1500)
            self.assertEqual(plan.limit(reserve=600, minimum=300, cap=480), 480)
            with self.assertRaises(TimeoutError):
                plan.limit(reserve=600, minimum=300, cap=299)
            now.return_value = 2700
            self.assertEqual(plan.limit(reserve=600, minimum=300), 300)
            now.return_value += 0.1
            with self.assertRaises(TimeoutError):
                plan.limit(reserve=600, minimum=300)

    def test_daylight_changes(self):
        zone = "America/Chicago"
        with self.assertRaisesRegex(ValueError, "nonexistent"):
            budget.resolve(datetime(2026, 3, 8, 2, 30), zone)
        repeated = datetime(2026, 11, 1, 1, 30)
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            budget.resolve(repeated, zone)
        times = [budget.resolve(repeated, zone, i).timestamp() for i in (0, 1)]
        self.assertEqual(times[1] - times[0], 3600)
