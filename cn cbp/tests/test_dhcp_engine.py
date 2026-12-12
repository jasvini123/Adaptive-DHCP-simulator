"""
Tests for DHCPEngine in app/dhcp_engine.py.
"""

import unittest
from app.models import PoolConfig, DeviceClass, SystemMode, IPStatus
from app.pool_manager import PoolManager
from app.adaptive_engine import AdaptiveLeaseEngine
from app.dhcp_engine import DHCPEngine


class TestDHCPEngine(unittest.TestCase):

    def setUp(self):
        self.config = PoolConfig(
            subnet="192.168.1.0/24",
            start_ip="192.168.1.10",
            end_ip="192.168.1.19",  # 10 IPs
            base_lease=120.0,
            min_lease=15.0,
            max_lease=480.0,
            mode=SystemMode.ADAPTIVE.value,
            stability_dwell_threshold=60.0,
        )
        self.pool = PoolManager(self.config)
        self.engine = DHCPEngine(self.pool, AdaptiveLeaseEngine(), self.config)

    def test_dora_flow(self):
        res = self.engine.dora("client-01", DeviceClass.EMPLOYEE.value)
        self.assertTrue(res["success"])
        self.assertEqual(res["ip_address"], "192.168.1.10")
        self.assertIn("lease", res)

        lease = res["lease"]
        self.assertEqual(lease["device_id"], "client-01")
        self.assertEqual(lease["ip_address"], "192.168.1.10")
        self.assertTrue(lease["is_active"])

        # Check IP state in pool
        entry = self.pool.get_address("192.168.1.10")
        self.assertEqual(entry.status, IPStatus.LEASED.value)

        # Check chronological events logged
        types = [e.event_type for e in self.engine.events]
        self.assertIn("DISCOVER", types)
        self.assertIn("OFFER", types)
        self.assertIn("REQUEST", types)
        self.assertIn("ACK", types)

    def test_renew(self):
        self.engine.dora("client-renew", DeviceClass.EMPLOYEE.value)
        self.engine.advance_time(30.0)

        renew_res = self.engine.renew("client-renew")
        self.assertTrue(renew_res["success"])
        lease = renew_res["renewed_lease"]
        # Expiry time extended
        self.assertGreater(lease["expiry_time"], 30.0)

    def test_explicit_release(self):
        self.engine.dora("client-rel", DeviceClass.GUEST.value)
        self.engine.advance_time(25.0)

        rel_res = self.engine.release("client-rel")
        self.assertTrue(rel_res["success"])
        self.assertEqual(rel_res["dwell_mins"], 25.0)

        # Address reclaimed
        entry = self.pool.get_address("192.168.1.10")
        self.assertEqual(entry.status, IPStatus.FREE.value)

        # Device profile updated
        dev = self.engine.devices["client-rel"]
        self.assertEqual(dev.completed_sessions, 1)
        self.assertEqual(dev.avg_dwell_mins, 25.0)

    def test_silent_leave_and_clock_advance(self):
        # Client takes lease (duration is e.g. 90 mins for employee in empty pool)
        dora_res = self.engine.dora("silent-dev", DeviceClass.EMPLOYEE.value)
        lease_duration = dora_res["lease"]["duration_mins"]

        # Client leaves silently at t=10
        self.engine.advance_time(10.0)
        sl_res = self.engine.silent_leave("silent-dev")
        self.assertTrue(sl_res["success"])

        # IP MUST REMAIN LEASED!
        entry = self.pool.get_address(dora_res["ip_address"])
        self.assertEqual(entry.status, IPStatus.LEASED.value)
        self.assertIn("silent-dev", self.engine.active_leases_by_device)

        # Advance time by another 20 mins (t=30) -> still before expiry
        self.engine.advance_time(20.0)
        self.assertEqual(entry.status, IPStatus.LEASED.value)

        # Advance time past lease_duration -> should expire and reclaim!
        self.engine.advance_time(lease_duration + 5.0)
        self.assertEqual(entry.status, IPStatus.FREE.value)
        self.assertNotIn("silent-dev", self.engine.active_leases_by_device)


if __name__ == "__main__":
    unittest.main()
