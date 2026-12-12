"""
Tests for AdaptiveLeaseEngine in app/adaptive_engine.py.
"""

import unittest
from app.models import DeviceProfile, DeviceClass, PoolConfig, SystemMode
from app.adaptive_engine import AdaptiveLeaseEngine


class TestAdaptiveEngine(unittest.TestCase):

    def setUp(self):
        self.engine = AdaptiveLeaseEngine()
        self.config = PoolConfig(
            base_lease=120.0,
            min_lease=15.0,
            max_lease=480.0,
            mode=SystemMode.ADAPTIVE.value,
        )

    def test_utilization_factors(self):
        self.assertEqual(self.engine.get_utilization_factor(10.0), 1.5)
        self.assertEqual(self.engine.get_utilization_factor(49.9), 1.5)
        self.assertEqual(self.engine.get_utilization_factor(50.0), 1.0)
        self.assertEqual(self.engine.get_utilization_factor(75.0), 1.0)
        self.assertEqual(self.engine.get_utilization_factor(80.0), 1.0)
        self.assertEqual(self.engine.get_utilization_factor(80.1), 0.5)
        self.assertEqual(self.engine.get_utilization_factor(95.0), 0.5)

    def test_class_factors(self):
        self.assertEqual(self.engine.get_class_factor("Guest"), 0.5)
        self.assertEqual(self.engine.get_class_factor("Employee"), 1.0)
        self.assertEqual(self.engine.get_class_factor("Server"), 2.0)
        self.assertEqual(self.engine.get_class_factor("Printer/IoT"), 2.0)

    def test_stability_factors(self):
        self.assertEqual(self.engine.get_stability_factor(True), 1.5)
        self.assertEqual(self.engine.get_stability_factor(False), 1.0)

    def test_adaptive_calculation_low_utilization_stable_server(self):
        # Server (2.0), Low util 30% (1.5), Stable (1.5)
        # Raw = 120 * 1.5 * 2.0 * 1.5 = 540.0
        # Clamped to max_lease 480.0
        profile = DeviceProfile(device_id="srv-01", device_class=DeviceClass.SERVER.value, is_stable=True)
        final_lease, audit = self.engine.compute_lease(profile, 30.0, self.config)
        self.assertEqual(audit.raw_lease, 540.0)
        self.assertEqual(final_lease, 480.0)
        self.assertIn("Max Lease", audit.clamping_reason)

    def test_adaptive_calculation_high_utilization_new_guest(self):
        # Guest (0.5), High util 85% (0.5), Unstable (1.0)
        # Raw = 120 * 0.5 * 0.5 * 1.0 = 30.0
        profile = DeviceProfile(device_id="gst-01", device_class=DeviceClass.GUEST.value, is_stable=False)
        final_lease, audit = self.engine.compute_lease(profile, 85.0, self.config)
        self.assertEqual(audit.raw_lease, 30.0)
        self.assertEqual(final_lease, 30.0)
        self.assertIn("Bounded naturally", audit.clamping_reason)

    def test_clamping_to_min_lease(self):
        # Suppose base_lease is 20.0, Guest (0.5), High util (0.5) -> Raw = 5.0
        # Min lease = 15.0 -> Clamped to 15.0
        cfg = PoolConfig(base_lease=20.0, min_lease=15.0, max_lease=300.0, mode=SystemMode.ADAPTIVE.value)
        profile = DeviceProfile(device_id="gst-02", device_class=DeviceClass.GUEST.value, is_stable=False)
        final_lease, audit = self.engine.compute_lease(profile, 90.0, cfg)
        self.assertEqual(audit.raw_lease, 5.0)
        self.assertEqual(final_lease, 15.0)
        self.assertIn("Min Lease", audit.clamping_reason)

    def test_fixed_mode_bypass(self):
        cfg = PoolConfig(base_lease=120.0, min_lease=15.0, max_lease=480.0, mode=SystemMode.FIXED.value)
        profile = DeviceProfile(device_id="gst-03", device_class=DeviceClass.GUEST.value, is_stable=False)
        final_lease, audit = self.engine.compute_lease(profile, 90.0, cfg)
        self.assertEqual(final_lease, 120.0)
        self.assertEqual(audit.mode, "FIXED")


if __name__ == "__main__":
    unittest.main()
