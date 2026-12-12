"""
Domain models and dataclasses for Adaptive IP Address Management and DHCP Pool Optimization.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Dict, Any, List
import uuid
import time
from datetime import datetime, timezone


class IPStatus(str, Enum):
    FREE = "FREE"
    LEASED = "LEASED"
    RESERVED = "RESERVED"
    QUARANTINED = "QUARANTINED"


class DeviceClass(str, Enum):
    GUEST = "Guest"
    EMPLOYEE = "Employee"
    SERVER = "Server"
    PRINTER_IOT = "Printer/IoT"


class SystemMode(str, Enum):
    FIXED = "FIXED"
    ADAPTIVE = "ADAPTIVE"


class DHCPMessageType(str, Enum):
    DISCOVER = "DISCOVER"
    OFFER = "OFFER"
    REQUEST = "REQUEST"
    ACK = "ACK"
    NAK = "NAK"
    RELEASE = "RELEASE"
    RENEW = "RENEW"
    REBIND = "REBIND"
    SILENT_LEAVE = "SILENT_LEAVE"


@dataclass
class IPAddress:
    """
    Represents an IP address entry in the IPAM pool.
    """
    ip: str
    status: str = IPStatus.FREE.value  # 'FREE', 'LEASED', 'RESERVED', 'QUARANTINED'
    device_id: Optional[str] = None
    lease_id: Optional[str] = None
    quarantine_reason: Optional[str] = None
    reserved_device_id: Optional[str] = None
    updated_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ip": self.ip,
            "status": self.status,
            "device_id": self.device_id,
            "lease_id": self.lease_id,
            "quarantine_reason": self.quarantine_reason,
            "reserved_device_id": self.reserved_device_id,
            "updated_at": self.updated_at,
        }


@dataclass
class AuditTrail:
    """
    Audit trail capturing the calculation steps of the adaptive lease engine.
    """
    mode: str
    base_lease: float
    pool_utilization_pct: float
    utilization_factor: float
    device_class: str
    class_factor: float
    is_stable: bool
    stability_factor: float
    raw_lease: float
    min_lease: float
    max_lease: float
    final_lease: float
    clamping_reason: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "mode": self.mode,
            "base_lease": round(self.base_lease, 2),
            "pool_utilization_pct": round(self.pool_utilization_pct, 2),
            "utilization_factor": round(self.utilization_factor, 2),
            "device_class": self.device_class,
            "class_factor": round(self.class_factor, 2),
            "is_stable": self.is_stable,
            "stability_factor": round(self.stability_factor, 2),
            "raw_lease": round(self.raw_lease, 2),
            "min_lease": round(self.min_lease, 2),
            "max_lease": round(self.max_lease, 2),
            "final_lease": round(self.final_lease, 2),
            "clamping_reason": self.clamping_reason,
        }


@dataclass
class Lease:
    """
    Represents a DHCP lease issued to a device.
    """
    lease_id: str
    ip_address: str
    device_id: str
    start_time: float  # Logical simulation clock in minutes
    duration_mins: float
    expiry_time: float
    t1_renewal: float  # 50% of duration
    t2_rebind: float   # 87.5% of duration
    is_active: bool = True
    audit_trail: Optional[AuditTrail] = None
    created_at_sim_time: float = 0.0

    @classmethod
    def create(
        cls,
        ip_address: str,
        device_id: str,
        start_time: float,
        duration_mins: float,
        lease_id: Optional[str] = None,
        audit_trail: Optional[AuditTrail] = None,
    ) -> Lease:
        lid = lease_id or f"lease-{uuid.uuid4().hex[:8]}"
        duration = float(duration_mins)
        start = float(start_time)
        expiry = start + duration
        t1 = start + (0.50 * duration)
        t2 = start + (0.875 * duration)
        return cls(
            lease_id=lid,
            ip_address=ip_address,
            device_id=device_id,
            start_time=start,
            duration_mins=duration,
            expiry_time=expiry,
            t1_renewal=t1,
            t2_rebind=t2,
            is_active=True,
            audit_trail=audit_trail,
            created_at_sim_time=start,
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "lease_id": self.lease_id,
            "ip_address": self.ip_address,
            "device_id": self.device_id,
            "start_time": round(self.start_time, 2),
            "duration_mins": round(self.duration_mins, 2),
            "expiry_time": round(self.expiry_time, 2),
            "t1_renewal": round(self.t1_renewal, 2),
            "t2_rebind": round(self.t2_rebind, 2),
            "is_active": self.is_active,
            "audit_trail": self.audit_trail.to_dict() if self.audit_trail else None,
            "created_at_sim_time": round(self.created_at_sim_time, 2),
        }


@dataclass
class DeviceProfile:
    """
    Profile tracking device behavior and stability metrics across sessions.
    Stability rule: >= 3 completed sessions AND avg_dwell >= configured threshold.
    """
    device_id: str
    device_class: str = DeviceClass.GUEST.value  # 'Guest', 'Employee', 'Server', 'Printer/IoT'
    completed_sessions: int = 0
    total_dwell_mins: float = 0.0
    avg_dwell_mins: float = 0.0
    is_stable: bool = False
    stability_threshold_mins: float = 60.0
    current_active_lease_id: Optional[str] = None
    session_start_sim_time: Optional[float] = None
    silently_left_sim_time: Optional[float] = None

    def record_completed_session(self, dwell_mins: float) -> None:
        """
        Record a completed network session, update dwell time metrics and stability status.
        """
        dwell = max(0.0, float(dwell_mins))
        self.completed_sessions += 1
        self.total_dwell_mins += dwell
        self.avg_dwell_mins = self.total_dwell_mins / self.completed_sessions
        self.recompute_stability()
        self.current_active_lease_id = None
        self.session_start_sim_time = None
        self.silently_left_sim_time = None

    def recompute_stability(self) -> bool:
        """
        Stability rule: >= 3 completed sessions AND avg_dwell >= configured threshold.
        Special case: Server and Printer/IoT can also be pre-configured as stable if requested,
        but adherence to the formal stability rule governs the dynamic stability flag.
        """
        self.is_stable = bool(
            self.completed_sessions >= 3
            and self.avg_dwell_mins >= self.stability_threshold_mins
        )
        return self.is_stable

    def to_dict(self) -> Dict[str, Any]:
        return {
            "device_id": self.device_id,
            "device_class": self.device_class,
            "completed_sessions": self.completed_sessions,
            "total_dwell_mins": round(self.total_dwell_mins, 2),
            "avg_dwell_mins": round(self.avg_dwell_mins, 2),
            "is_stable": self.is_stable,
            "stability_threshold_mins": self.stability_threshold_mins,
            "current_active_lease_id": self.current_active_lease_id,
            "silently_left": self.silently_left_sim_time is not None,
        }


@dataclass
class PoolConfig:
    """
    Configuration parameters for the IP address pool and lease timing bounds.
    """
    subnet: str = "192.168.1.0/24"
    start_ip: str = "192.168.1.10"
    end_ip: str = "192.168.1.50"
    base_lease: float = 120.0     # minutes
    min_lease: float = 15.0       # minutes
    max_lease: float = 480.0      # minutes
    mode: str = SystemMode.ADAPTIVE.value  # 'ADAPTIVE' or 'FIXED'
    stability_dwell_threshold: float = 60.0  # minutes

    def to_dict(self) -> Dict[str, Any]:
        return {
            "subnet": self.subnet,
            "start_ip": self.start_ip,
            "end_ip": self.end_ip,
            "base_lease": self.base_lease,
            "min_lease": self.min_lease,
            "max_lease": self.max_lease,
            "mode": self.mode,
            "stability_dwell_threshold": self.stability_dwell_threshold,
        }


@dataclass
class LogEvent:
    """
    Chronological event record for simulation activities.
    """
    event_id: str
    sim_time: float
    real_time: str
    event_type: str
    device_id: Optional[str] = None
    ip_address: Optional[str] = None
    message: str = ""
    details: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def create(
        cls,
        sim_time: float,
        event_type: str,
        message: str,
        device_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> LogEvent:
        return cls(
            event_id=f"evt-{uuid.uuid4().hex[:8]}",
            sim_time=round(float(sim_time), 2),
            real_time=datetime.now(timezone.utc).isoformat(),
            event_type=event_type,
            device_id=device_id,
            ip_address=ip_address,
            message=message,
            details=details or {},
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": self.event_id,
            "sim_time": self.sim_time,
            "real_time": self.real_time,
            "event_type": self.event_type,
            "device_id": self.device_id,
            "ip_address": self.ip_address,
            "message": self.message,
            "details": self.details,
        }
