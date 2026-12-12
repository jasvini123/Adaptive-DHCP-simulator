"""
Tests for PoolManager in app/pool_manager.py.
"""

import unittest
from app.models import PoolConfig, IPStatus
from app.pool_manager import PoolManager


class TestPoolManager(unittest.TestCase):

    def setUp(self):
        self.config = PoolConfig(
            subnet="192.168.1.0/24",
            start_ip="192.168.1.10",
            end_ip="192.168.1.19",  # 10 IPs: .10 to .19
            base_lease=120.0,
        )
        self.pool = PoolManager(self.config)

    def test_initialization(self):
        self.assertEqual(len(self.pool.addresses), 10)
        self.assertEqual(self.pool.calculate_utilization(), 0.0)
        status = self.pool.get_status()
        self.assertEqual(status["total_ips"], 10)
        self.assertEqual(status["usable_ips"], 10)
        self.assertEqual(status["free_ips"], 10)
        self.assertEqual(status["allocated_ips"], 0)

    def test_invalid_range_raises_error(self):
        with self.assertRaises(ValueError):
            PoolManager(PoolConfig(subnet="192.168.1.0/24", start_ip="192.168.1.50", end_ip="192.168.1.20"))

        with self.assertRaises(ValueError):
            PoolManager(PoolConfig(subnet="192.168.1.0/24", start_ip="10.0.0.1", end_ip="10.0.0.10"))

    def test_allocation_and_utilization(self):
        addr1 = self.pool.allocate(device_id="dev-01", lease_id="l-01")
        self.assertIsNotNone(addr1)
        self.assertEqual(addr1.ip, "192.168.1.10")
        self.assertEqual(addr1.status, IPStatus.LEASED.value)

        # 1 allocated out of 10 usable = 10%
        self.assertEqual(self.pool.calculate_utilization(), 10.0)

        addr2 = self.pool.allocate(device_id="dev-02", lease_id="l-02")
        self.assertEqual(addr2.ip, "192.168.1.11")
        self.assertEqual(self.pool.calculate_utilization(), 20.0)

    def test_pool_exhaustion(self):
        for i in range(10):
            alloc = self.pool.allocate(device_id=f"dev-{i}")
            self.assertIsNotNone(alloc)
        self.assertEqual(self.pool.calculate_utilization(), 100.0)

        # 11th allocation should return None
        overflow = self.pool.allocate(device_id="dev-overflow")
        self.assertIsNone(overflow)

    def test_static_reservation(self):
        # Reserve .15 for printer-01
        res = self.pool.reserve(device_id="printer-01", ip_str="192.168.1.15")
        self.assertEqual(res.status, IPStatus.RESERVED.value)
        self.assertEqual(res.reserved_device_id, "printer-01")

        # When printer-01 requests allocation, it must receive 192.168.1.15
        alloc = self.pool.allocate(device_id="printer-01", lease_id="l-prn")
        self.assertEqual(alloc.ip, "192.168.1.15")
        self.assertEqual(alloc.status, IPStatus.LEASED.value)

        # Reclaim restores to RESERVED for printer-01
        reclaimed = self.pool.reclaim("192.168.1.15")
        self.assertEqual(reclaimed.status, IPStatus.RESERVED.value)
        self.assertEqual(reclaimed.reserved_device_id, "printer-01")

    def test_conflict_quarantine(self):
        # Quarantine .12
        q = self.pool.quarantine("192.168.1.12", "Duplicate IP ARP Collision")
        self.assertEqual(q.status, IPStatus.QUARANTINED.value)
        self.assertEqual(q.quarantine_reason, "Duplicate IP ARP Collision")

        # Usable count drops from 10 to 9
        status = self.pool.get_status()
        self.assertEqual(status["usable_ips"], 9)
        self.assertEqual(status["quarantined_ips"], 1)

        # Unquarantine restores it
        unq = self.pool.unquarantine("192.168.1.12")
        self.assertEqual(unq.status, IPStatus.FREE.value)
        self.assertIsNone(unq.quarantine_reason)
        self.assertEqual(self.pool.get_status()["usable_ips"], 10)


if __name__ == "__main__":
    unittest.main()
