import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import calc  # noqa: E402


class RetryDelayTest(unittest.TestCase):
    def test_first_attempt_uses_shortest_delay(self):
        self.assertEqual(calc.retry_delay(0), 5)

    def test_delays_grow_in_order(self):
        delays = [calc.retry_delay(n) for n in range(5)]
        self.assertEqual(delays, [5, 15, 60, 120, 300])

    def test_caps_at_longest_delay(self):
        self.assertEqual(calc.retry_delay(5), 300)
        self.assertEqual(calc.retry_delay(1000), 300)

    def test_negative_attempt_uses_shortest_delay(self):
        self.assertEqual(calc.retry_delay(-3), 5)

    def test_schedule_never_decreases(self):
        delays = [calc.retry_delay(n) for n in range(20)]
        self.assertEqual(delays, sorted(delays))


class ClockIsSetTest(unittest.TestCase):
    def test_unset_clock_year_2000(self):
        self.assertFalse(calc.clock_is_set(2000))

    def test_year_before_threshold(self):
        self.assertFalse(calc.clock_is_set(2023))

    def test_threshold_year(self):
        self.assertTrue(calc.clock_is_set(2024))

    def test_current_year(self):
        self.assertTrue(calc.clock_is_set(2026))


if __name__ == "__main__":
    unittest.main()
