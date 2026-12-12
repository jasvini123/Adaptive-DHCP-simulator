"""
Tests for ScenarioRunner in app/scenario_runner.py.
"""

import unittest
from app.scenario_runner import ScenarioRunner


class TestScenarioRunner(unittest.TestCase):

    def test_guest_burst_scenario(self):
        res = ScenarioRunner.run_guest_burst()
        self.assertEqual(res["total_requests"], 25)
        self.assertEqual(res["successful_allocations"], 20)
        self.assertEqual(res["denied_requests"], 5)
        self.assertIn("time_advance_result", res)

    def test_silent_departures_scenario(self):
        res = ScenarioRunner.run_silent_departures()
        self.assertEqual(res["total_devices"], 15)
        # Verify utilization retained immediately after silent departure
        self.assertGreater(res["util_immediately_after_silent_leave"], 0.0)
        # After advancing 60m and 120m, leases should clear out
        self.assertEqual(res["util_final"], 0.0)

    def test_pool_exhaustion_scenario(self):
        res = ScenarioRunner.run_pool_exhaustion()
        self.assertEqual(res["pool_size"], 10)
        self.assertEqual(res["successful_count"], 10)
        self.assertEqual(res["exhausted_rejections"], 5)
        self.assertEqual(res["final_utilization"], 0.0)

    def test_conflict_quarantine_scenario(self):
        res = ScenarioRunner.run_conflict_quarantine()
        self.assertTrue(res["conflict_avoided"])
        self.assertNotEqual(res["conflicted_ip"], res["device_reallocated_ip"])
        self.assertNotEqual(res["conflicted_ip"], res["subsequent_device_ip"])

    def test_comparative_benchmark(self):
        res = ScenarioRunner.run_comparative_benchmark(total_ips=25, base_lease=120.0)
        self.assertIn("fixed_mode", res)
        self.assertIn("adaptive_mode", res)
        self.assertIn("comparison", res)
        self.assertIn("time_series", res)
        self.assertIn("executive_insights", res)

        # Adaptive mode should have fewer or equal denied requests than fixed mode
        fixed_denied = res["fixed_mode"]["denied_requests"]
        adaptive_denied = res["adaptive_mode"]["denied_requests"]
        self.assertLessEqual(adaptive_denied, fixed_denied)


if __name__ == "__main__":
    unittest.main()
