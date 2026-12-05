import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.check_cycle_budget import would_exceed


class BudgetGuardTests(unittest.TestCase):
    def test_budget_guard_allows_a_cycle_that_lands_exactly_on_the_cap(self):
        self.assertFalse(would_exceed(0.5, 1.0, 3.0, 10.0))

    def test_budget_guard_rejects_any_cycle_that_would_cross_the_cap(self):
        self.assertTrue(would_exceed(0.5001, 1.0, 3.0, 10.0))
        self.assertTrue(would_exceed(1.0, 1.0, 0.1, 1.0))

    def test_zero_cap_disables_compute_limit_but_invalid_values_fail_closed(self):
        self.assertFalse(would_exceed(100, 0, 1, 10))
        with self.assertRaises(ValueError):
            would_exceed(0, 1, float("nan"), 10)
