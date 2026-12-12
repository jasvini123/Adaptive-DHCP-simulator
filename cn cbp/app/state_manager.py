"""
Thread-safe in-memory singleton State Manager for IPAM and DHCP simulation.
"""

from __future__ import annotations
import threading
from typing import Dict, Any, Optional, List
from app.models import PoolConfig, SystemMode, DeviceClass
from app.pool_manager import PoolManager
from app.adaptive_engine import AdaptiveLeaseEngine
from app.dhcp_engine import DHCPEngine


class StateManager:
    """
    Singleton thread-safe orchestrator holding current simulation state.
    Provides atomic mutations and consistent reads.
    """

    _instance: Optional[StateManager] = None
    _lock: threading.RLock = threading.RLock()

    def __new__(cls, *args, **kwargs):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(StateManager, cls).__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self, config: Optional[PoolConfig] = None):
        with self._lock:
            if getattr(self, "_initialized", False):
                return
            self._init_state(config)
            self._initialized = True

    def _init_state(self, config: Optional[PoolConfig] = None) -> None:
        """
        Initializes or resets the internal engine components.
        """
        self.config = config or PoolConfig()
        self.pool_manager = PoolManager(self.config)
        self.adaptive_engine = AdaptiveLeaseEngine()
        self.dhcp_engine = DHCPEngine(
            pool_manager=self.pool_manager,
            adaptive_engine=self.adaptive_engine,
            config=self.config,
        )

    def reset(self, config: Optional[PoolConfig] = None) -> Dict[str, Any]:
        """
        Resets the entire simulation state to pristine conditions.
        """
        with self._lock:
            target_cfg = config or PoolConfig()
            self._init_state(target_cfg)
            self.dhcp_engine.log_event(
                event_type="SYSTEM_RESET",
                message="Simulation environment reset to initial default state.",
            )
            return self.get_pool_status()

    def configure_pool(
        self,
        subnet: Optional[str] = None,
        start_ip: Optional[str] = None,
        end_ip: Optional[str] = None,
        base_lease: Optional[float] = None,
        min_lease: Optional[float] = None,
        max_lease: Optional[float] = None,
        mode: Optional[str] = None,
        stability_dwell_threshold: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Updates pool configuration parameters and re-initializes boundaries if necessary.
        """
        with self._lock:
            cur_subnet = subnet or self.config.subnet
            cur_start = start_ip or self.config.start_ip
            cur_end = end_ip or self.config.end_ip

            self.pool_manager.configure(
                subnet=cur_subnet,
                start_ip=cur_start,
                end_ip=cur_end,
                base_lease=base_lease,
                min_lease=min_lease,
                max_lease=max_lease,
                mode=mode,
            )

            if stability_dwell_threshold is not None:
                self.config.stability_dwell_threshold = float(stability_dwell_threshold)

            self.dhcp_engine.log_event(
                event_type="POOL_CONFIGURED",
                message=f"Pool reconfigured: subnet={cur_subnet}, range={cur_start}-{cur_end}, mode={self.config.mode}",
                details=self.config.to_dict(),
            )

            return self.get_pool_status()

    def get_pool_status(self) -> Dict[str, Any]:
        """
        Retrieves complete pool statistics, breakdown counts, and current clock.
        """
        with self._lock:
            status = self.pool_manager.get_status()
            status["sim_time"] = self.dhcp_engine.sim_time
            status["active_leases_count"] = len(self.dhcp_engine.active_leases_by_device)
            status["registered_devices_count"] = len(self.dhcp_engine.devices)
            return status

    def get_all_addresses(self) -> List[Dict[str, Any]]:
        """
        Retrieves all address records in the pool with current statuses.
        """
        with self._lock:
            return [a.to_dict() for a in self.pool_manager.get_all_addresses()]

    def get_leases(self, status: str = "all", device_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._lock:
            return self.dhcp_engine.get_leases(status=status, device_id=device_id)

    def get_devices(self) -> List[Dict[str, Any]]:
        with self._lock:
            return self.dhcp_engine.get_devices()

    def get_events(self, limit: int = 50, event_type: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._lock:
            return self.dhcp_engine.get_events(limit=limit, event_type=event_type)

    def dora(self, device_id: str, device_class: str = DeviceClass.GUEST.value) -> Dict[str, Any]:
        with self._lock:
            return self.dhcp_engine.dora(device_id, device_class)

    def renew(self, device_id: str) -> Dict[str, Any]:
        with self._lock:
            return self.dhcp_engine.renew(device_id)

    def release(self, device_id: str) -> Dict[str, Any]:
        with self._lock:
            return self.dhcp_engine.release(device_id)

    def silent_leave(self, device_id: str) -> Dict[str, Any]:
        with self._lock:
            return self.dhcp_engine.silent_leave(device_id)

    def reserve(self, device_id: str, ip_address: str) -> Dict[str, Any]:
        with self._lock:
            entry = self.pool_manager.reserve(device_id, ip_address)
            self.dhcp_engine.log_event(
                event_type="IP_RESERVED",
                message=f"Static reservation created: {ip_address} reserved for {device_id}",
                device_id=device_id,
                ip_address=ip_address,
            )
            return {
                "success": True,
                "reserved_entry": entry.to_dict(),
                "pool_status": self.pool_manager.get_status(),
            }

    def quarantine(self, ip_address: str, reason: str) -> Dict[str, Any]:
        with self._lock:
            # Check if this IP is currently active in dhcp_engine
            active_lid = self.dhcp_engine.active_leases_by_ip.get(ip_address)
            affected_device = None
            if active_lid and active_lid in self.dhcp_engine.leases:
                lease = self.dhcp_engine.leases[active_lid]
                lease.is_active = False
                affected_device = lease.device_id
                self.dhcp_engine.active_leases_by_device.pop(lease.device_id, None)
                self.dhcp_engine.active_leases_by_ip.pop(ip_address, None)

            entry = self.pool_manager.quarantine(ip_address, reason)
            self.dhcp_engine.log_event(
                event_type="IP_QUARANTINED",
                message=f"IP {ip_address} quarantined: {reason}",
                device_id=affected_device,
                ip_address=ip_address,
                details={"reason": reason, "revoked_active_lease": active_lid},
            )
            return {
                "success": True,
                "quarantined_entry": entry.to_dict(),
                "revoked_lease_id": active_lid,
                "affected_device": affected_device,
                "pool_status": self.pool_manager.get_status(),
            }

    def unquarantine(self, ip_address: str) -> Dict[str, Any]:
        with self._lock:
            entry = self.pool_manager.unquarantine(ip_address)
            self.dhcp_engine.log_event(
                event_type="IP_UNQUARANTINED",
                message=f"IP {ip_address} restored from quarantine",
                ip_address=ip_address,
            )
            return {
                "success": True,
                "entry": entry.to_dict(),
                "pool_status": self.pool_manager.get_status(),
            }

    def advance_time(self, mins: float) -> Dict[str, Any]:
        with self._lock:
            return self.dhcp_engine.advance_time(mins)


def get_state_manager() -> StateManager:
    """Helper to get the singleton StateManager instance."""
    return StateManager()
