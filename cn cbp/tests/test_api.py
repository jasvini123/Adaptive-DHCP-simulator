"""
Integration tests for the Flask REST API endpoints in backend.py and app/routes.py.
"""

import unittest
import json
from backend import app
from app.state_manager import get_state_manager


class TestAPIEndpoints(unittest.TestCase):

    def setUp(self):
        self.client = app.test_client()
        # Reset state manager before each test
        state_mgr = get_state_manager()
        state_mgr.reset()

    def test_health_and_dashboard(self):
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["status"], "healthy")

        dash_res = self.client.get("/")
        self.assertEqual(dash_res.status_code, 200)
        self.assertIn(b"Adaptive IPAM", dash_res.data)

        js_res = self.client.get("/static/app.js")
        self.assertEqual(js_res.status_code, 200)
        self.assertIn(b"syncDashboardState", js_res.data)

    def test_pool_configure_and_status(self):
        conf_payload = {
            "subnet": "10.10.0.0/24",
            "start_ip": "10.10.0.10",
            "end_ip": "10.10.0.30",
            "base_lease": 90.0,
            "min_lease": 10.0,
            "max_lease": 360.0,
            "mode": "ADAPTIVE",
        }
        res = self.client.post("/api/pool/configure", json=conf_payload)
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["success"])
        self.assertEqual(data["pool_status"]["total_ips"], 21)

        # Query status
        status_res = self.client.get("/api/pool/status")
        self.assertEqual(status_res.status_code, 200)
        s_data = status_res.get_json()
        self.assertEqual(s_data["status"]["config"]["subnet"], "10.10.0.0/24")

    def test_dhcp_lifecycle_endpoints(self):
        # 1. DORA
        dora_res = self.client.post("/api/dhcp/dora", json={
            "device_id": "api-client-01",
            "device_class": "Employee",
        })
        self.assertEqual(dora_res.status_code, 200)
        dora_data = dora_res.get_json()
        self.assertTrue(dora_data["success"])
        self.assertIn("192.168.1.", dora_data["ip_address"])

        # 2. Leases list
        leases_res = self.client.get("/api/pool/leases?status=active")
        self.assertEqual(leases_res.status_code, 200)
        leases_data = leases_res.get_json()
        self.assertEqual(leases_data["count"], 1)

        # 3. Renew
        renew_res = self.client.post("/api/dhcp/renew", json={"device_id": "api-client-01"})
        self.assertEqual(renew_res.status_code, 200)
        renew_data = renew_res.get_json()
        self.assertTrue(renew_data["success"])

        # 4. Release
        rel_res = self.client.post("/api/dhcp/release", json={"device_id": "api-client-01"})
        self.assertEqual(rel_res.status_code, 200)
        rel_data = rel_res.get_json()
        self.assertTrue(rel_data["success"])

    def test_silent_leave_endpoint(self):
        self.client.post("/api/dhcp/dora", json={"device_id": "silent-user-01", "device_class": "Guest"})
        sl_res = self.client.post("/api/dhcp/silent-leave", json={"device_id": "silent-user-01"})
        self.assertEqual(sl_res.status_code, 200)
        data = sl_res.get_json()
        self.assertTrue(data["success"])
        self.assertIn("allocated until lease expiration", data["message"])

    def test_reserve_and_quarantine_endpoints(self):
        # Reserve
        res_res = self.client.post("/api/pool/reserve", json={
            "device_id": "printer-corp",
            "ip_address": "192.168.1.25",
        })
        self.assertEqual(res_res.status_code, 200)

        # Quarantine
        quar_res = self.client.post("/api/pool/quarantine", json={
            "ip_address": "192.168.1.30",
            "reason": "Rogue DHCP Rogue Server Collision",
        })
        self.assertEqual(quar_res.status_code, 200)

        # Check status reflects quarantined
        status = self.client.get("/api/pool/status").get_json()["status"]
        self.assertEqual(status["quarantined_ips"], 1)

    def test_simulation_clock_and_reset(self):
        adv_res = self.client.post("/api/simulation/advance-time", json={"minutes": 45.0})
        self.assertEqual(adv_res.status_code, 200)
        adv_data = adv_res.get_json()
        self.assertEqual(adv_data["result"]["current_sim_time"], 45.0)

        reset_res = self.client.post("/api/simulation/reset", json={})
        self.assertEqual(reset_res.status_code, 200)
        reset_data = reset_res.get_json()
        self.assertEqual(reset_data["pool_status"]["sim_time"], 0.0)

    def test_events_and_devices_endpoints(self):
        self.client.post("/api/dhcp/dora", json={"device_id": "dev-audit", "device_class": "Server"})
        events_res = self.client.get("/api/events?limit=20")
        self.assertEqual(events_res.status_code, 200)
        events_data = events_res.get_json()
        self.assertGreater(events_data["count"], 0)

        dev_res = self.client.get("/api/devices")
        self.assertEqual(dev_res.status_code, 200)
        dev_data = dev_res.get_json()
        self.assertEqual(dev_data["count"], 1)
        self.assertEqual(dev_data["devices"][0]["device_id"], "dev-audit")

    def test_scenarios_and_benchmark_endpoints(self):
        scen_res = self.client.post("/api/scenarios/run", json={"scenario_name": "guest_burst"})
        self.assertEqual(scen_res.status_code, 200)
        scen_data = scen_res.get_json()
        self.assertTrue(scen_data["success"])

        bm_res = self.client.post("/api/benchmark/compare", json={"total_ips": 20, "base_lease": 60.0})
        self.assertEqual(bm_res.status_code, 200)
        bm_data = bm_res.get_json()
        self.assertTrue(bm_data["success"])
        self.assertIn("benchmark_report", bm_data)


if __name__ == "__main__":
    unittest.main()
