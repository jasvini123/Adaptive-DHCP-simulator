"""
Tests for domain models in app/models.py.
"""

import unittest
from app.models import (
    IPAddress,
    IPStatus,
    Lease,
    DeviceProfile,
    DeviceClass,
    SystemMode,
    PoolConfig,
    AuditTrail,
    LogEvent,
)


class TestModels(unittest.TestCase):

    def test_ip_address_creation_and_dict(self):
        ip = IPAddress(ip="192.168.1.10", status=IPStatus.FREE.value)
        self.assertEqual(ip.ip, "192.168.1.10")
        self.assertEqual(ip.status, "FREE")
        self.assertIsNone(ip.device_id)

        d = ip.to_dict()
        self.assertEqual(d["ip"], "192.168.1.10")
        self.assertEqual(d["status"], "FREE")

    def test_lease_timing_and_thresholds(self):
        lease = Lease.create(
            ip_address="192.168.1.15",
            device_id="dev-01",
            start_time=100.0,
            duration_mins=120.0,
        )
        self.assertEqual(lease.start_time, 100.0)
        self.assertEqual(lease.duration_mins, 120.0)
        self.assertEqual(lease.expiry_time, 220.0)
        # T1 renewal is 50%
        self.assertEqual(lease.t1_renewal, 160.0)
        # T2 rebind is 87.5% (100 + 0.875 * 120 = 100 + 105 = 205.0)
        self.assertEqual(lease.t2_rebind, 205.0)
        self.assertTrue(lease.is_active)

    def test_device_profile_stability_rule(self):
        dev = DeviceProfile(
            device_id="laptop-emp-01",
            device_class=DeviceClass.EMPLOYEE.value,
            stability_threshold_mins=60.0,
        )
        self.assertFalse(dev.is_stable)

        # Session 1: 90 mins dwell
        dev.record_completed_session(90.0)
        self.assertEqual(dev.completed_sessions, 1)
        self.assertEqual(dev.avg_dwell_mins, 90.0)
        self.assertFalse(dev.is_stable)  # sessions < 3

        # Session 2: 70 mins dwell
        dev.record_completed_session(70.0)
        self.assertEqual(dev.completed_sessions, 2)
        self.assertEqual(dev.avg_dwell_mins, 80.0)
        self.assertFalse(dev.is_stable)  # sessions < 3

        # Session 3: 80 mins dwell
        dev.record_completed_session(80.0)
        self.assertEqual(dev.completed_sessions, 3)
        self.assertEqual(dev.avg_dwell_mins, 80.0)
        # Meets >= 3 completed sessions AND avg_dwell >= 60.0
        self.assertTrue(dev.is_stable)

        # Another session with very low dwell drops average below 60
        dev.record_completed_session(0.0)  # avg becomes (240 + 0)/4 = 60.0 -> still stable
        self.assertTrue(dev.is_stable)
        dev.record_completed_session(10.0)  # avg becomes 250 / 5 = 50.0 < 60.0
        self.assertFalse(dev.is_stable)


if __name__ == "__main__":
    unittest.main()
