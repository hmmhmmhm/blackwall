import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import run_post_screen_lifecycle as lifecycle


class LifecycleResetObserverTests(unittest.TestCase):
    def test_adds_aligned_reset_observation_at_existing_observer(self):
        source = "    observer=BlackwallExecutionObserver(m['sysbus.cpu'],16384)\n    observer.AddPoint('other',2)\n"
        result = lifecycle.with_main_reset_observer(source, 0x5fbe3f)
        self.assertIn("observer.AddPoint('main-reset',0x5fbe3e)", result)
        self.assertLess(result.index("'main-reset'"), result.index("'other'"))

    def test_rejects_invalid_vector_and_changed_or_ambiguous_anchor(self):
        source = "    observer=BlackwallExecutionObserver(m['sysbus.cpu'],16384)\n"
        for value in (0, 0x5fbe3e):
            with self.assertRaises(ValueError):
                lifecycle.with_main_reset_observer(source, value)
        for invalid in ('', source + source):
            with self.assertRaises(ValueError):
                lifecycle.with_main_reset_observer(invalid, 0x5fbe3f)

    def test_observation_requires_reset_hit_at_expected_address(self):
        points = [{'label': 'main-reset', 'address': 0x5fbe3e, 'hits': 1}]
        self.assertTrue(lifecycle.main_reset_observed(points, 0x5fbe3f))
        self.assertFalse(lifecycle.main_reset_observed(points, 0x5fbe41))
        self.assertFalse(lifecycle.main_reset_observed([dict(points[0], hits=0)], 0x5fbe3f))
        self.assertFalse(lifecycle.main_reset_observed(points + points, 0x5fbe3f))


if __name__ == '__main__':
    unittest.main()
