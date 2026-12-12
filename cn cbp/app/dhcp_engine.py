"""
DHCP Engine orchestrating the DORA handshake, lease lifecycle, renewal,
silent departures, and simulation clock progression.
"""

from __future__ import annotations
import time
from typing import Dict, List, Optional, Any, Tuple
from app.models import (
    Lease,
    IPAddress,
    DeviceProfile,
    DeviceClass,
    SystemMode,
    PoolConfig,
    AuditTrail,
    LogEvent,
    DHCPMessageType,
    IPStatus,
)
from app.pool_manager import PoolManager
from app.adaptive_engine import AdaptiveLeaseEngine


class DHCPEngine:
    """
    Manages DHCP protocol transactions, logical simulation clock,
    lease records, device behavioral history, and chronological event logging.
    """

    def __init__(
        self,
        pool_manager: PoolManager,
        adaptive_engine: Optional[AdaptiveLeaseEngine] = None,
        config: Optional[PoolConfig] = None,
    ):
        self.pool_manager = pool_manager
        self.config = config or self.pool_manager.config
        self.adaptive_engine = adaptive_engine or AdaptiveLeaseEngine()

        # Logical simulation clock in minutes
        self.sim_time: float = 0.0

        # State storage
        self.leases: Dict[str, Lease] = {}
        self.active_leases_by_device: Dict[str, str] = {}  # device_id -> lease_id
        self.active_leases_by_ip: Dict[str, str] = {}      # ip_address -> lease_id
        self.devices: Dict[str, DeviceProfile] = {}         # device_id -> DeviceProfile
        self.events: List[LogEvent] = []

    def log_event(
        self,
        event_type: str,
        message: str,
        device_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> LogEvent:
        """
        Appends an event to the chronological simulation event journal.
        """
        evt = LogEvent.create(
            sim_time=self.sim_time,
            event_type=event_type,
            message=message,
            device_id=device_id,
            ip_address=ip_address,
            details=details,
        )
        self.events.append(evt)
        return evt

    def get_or_create_device(
        self,
        device_id: str,
        device_class: Optional[str] = None,
    ) -> DeviceProfile:
        """
        Retrieves or registers a device profile, preserving historical dwell and stability data.
        """
        if device_id not in self.devices:
            cls_name = device_class or DeviceClass.GUEST.value
            self.devices[device_id] = DeviceProfile(
                device_id=device_id,
                device_class=cls_name,
                completed_sessions=0,
                total_dwell_mins=0.0,
                avg_dwell_mins=0.0,
                is_stable=False,
                stability_threshold_mins=self.config.stability_dwell_threshold,
            )
        elif device_class:
            self.devices[device_id].device_class = device_class

        # Ensure stability threshold is synchronized
        self.devices[device_id].stability_threshold_mins = self.config.stability_dwell_threshold
        self.devices[device_id].recompute_stability()
        return self.devices[device_id]

    # --------------------------------------------------------------------------
    # DORA Protocol Flow
    # --------------------------------------------------------------------------

    def discover(
        self,
        device_id: str,
        device_class: str = DeviceClass.GUEST.value,
    ) -> Dict[str, Any]:
        """
        Step 1 & 2: DHCP DISCOVER -> DHCP OFFER.
        Client broadcasts DISCOVER; server identifies candidate IP and calculates lease duration.
        """
        dev = self.get_or_create_device(device_id, device_class)

        # Check if already has active lease
        existing_lid = self.active_leases_by_device.get(device_id)
        preferred_ip = None
        if existing_lid and existing_lid in self.leases:
            existing_lease = self.leases[existing_lid]
            if existing_lease.is_active:
                preferred_ip = existing_lease.ip_address

        self.log_event(
            event_type=DHCPMessageType.DISCOVER.value,
            message=f"DHCPDISCOVER from {device_id} (class: {dev.device_class})",
            device_id=device_id,
            details={"device_class": dev.device_class, "is_stable": dev.is_stable},
        )

        # Check pool utilization
        util_pct = self.pool_manager.calculate_utilization()

        # Find candidate IP
        candidate_entry: Optional[IPAddress] = None
        # Check static reservation
        for entry in self.pool_manager.addresses.values():
            if entry.reserved_device_id == device_id and entry.status != IPStatus.QUARANTINED.value:
                candidate_entry = entry
                break

        if not candidate_entry and preferred_ip:
            entry = self.pool_manager.addresses.get(preferred_ip)
            if entry and entry.status in (IPStatus.FREE.value, IPStatus.LEASED.value):
                candidate_entry = entry

        if not candidate_entry:
            for entry in self.pool_manager.get_all_addresses():
                if entry.status == IPStatus.FREE.value:
                    candidate_entry = entry
                    break

        if not candidate_entry:
            self.log_event(
                event_type="POOL_EXHAUSTED",
                message=f"Pool exhausted: Cannot satisfy DISCOVER for {device_id}",
                device_id=device_id,
                details={"utilization_pct": util_pct},
            )
            return {
                "success": False,
                "step": DHCPMessageType.NAK.value,
                "error": "POOL_EXHAUSTED",
                "message": "Pool has no free addresses available.",
                "utilization_pct": util_pct,
            }

        # Calculate adaptive lease duration
        duration, audit = self.adaptive_engine.compute_lease(dev, util_pct, self.config)

        self.log_event(
            event_type=DHCPMessageType.OFFER.value,
            message=f"DHCPOFFER to {device_id}: candidate IP {candidate_entry.ip}, duration {duration} mins",
            device_id=device_id,
            ip_address=candidate_entry.ip,
            details={"duration_mins": duration, "audit_trail": audit.to_dict()},
        )

        return {
            "success": True,
            "step": DHCPMessageType.OFFER.value,
            "device_id": device_id,
            "offered_ip": candidate_entry.ip,
            "duration_mins": duration,
            "audit_trail": audit.to_dict(),
        }

    def request(
        self,
        device_id: str,
        offered_ip: str,
    ) -> Dict[str, Any]:
        """
        Step 3: DHCP REQUEST.
        Client requests the offered IP address.
        """
        self.log_event(
            event_type=DHCPMessageType.REQUEST.value,
            message=f"DHCPREQUEST from {device_id} requesting {offered_ip}",
            device_id=device_id,
            ip_address=offered_ip,
        )
        return {
            "success": True,
            "step": DHCPMessageType.REQUEST.value,
            "device_id": device_id,
            "requested_ip": offered_ip,
        }

    def ack(
        self,
        device_id: str,
        ip_address: str,
        duration_mins: float,
        audit_trail: Optional[AuditTrail] = None,
    ) -> Dict[str, Any]:
        """
        Step 4: DHCP ACK.
        Server commits the lease, marks address as LEASED, and returns lease terms.
        """
        dev = self.get_or_create_device(device_id)

        # Allocate address in pool
        allocated_addr = self.pool_manager.allocate(device_id, preferred_ip=ip_address)
        if not allocated_addr or allocated_addr.ip != ip_address:
            # Address was snatched or is unavailable
            self.log_event(
                event_type=DHCPMessageType.NAK.value,
                message=f"DHCPNAK to {device_id}: Requested IP {ip_address} unavailable",
                device_id=device_id,
                ip_address=ip_address,
            )
            return {
                "success": False,
                "step": DHCPMessageType.NAK.value,
                "error": "IP_UNAVAILABLE",
                "message": f"IP {ip_address} could not be allocated.",
            }

        # Create lease object
        lease = Lease.create(
            ip_address=ip_address,
            device_id=device_id,
            start_time=self.sim_time,
            duration_mins=duration_mins,
            audit_trail=audit_trail,
        )

        # Update pool manager IP entry
        allocated_addr.lease_id = lease.lease_id

        # Update internal indices
        self.leases[lease.lease_id] = lease
        self.active_leases_by_device[device_id] = lease.lease_id
        self.active_leases_by_ip[ip_address] = lease.lease_id

        # Update device profile
        dev.current_active_lease_id = lease.lease_id
        dev.session_start_sim_time = self.sim_time
        dev.silently_left_sim_time = None

        self.log_event(
            event_type=DHCPMessageType.ACK.value,
            message=f"DHCPACK to {device_id}: Assigned {ip_address} for {duration_mins} mins (Expiry: t={lease.expiry_time})",
            device_id=device_id,
            ip_address=ip_address,
            details=lease.to_dict(),
        )

        return {
            "success": True,
            "step": DHCPMessageType.ACK.value,
            "lease": lease.to_dict(),
            "device": dev.to_dict(),
        }

    def dora(
        self,
        device_id: str,
        device_class: str = DeviceClass.GUEST.value,
    ) -> Dict[str, Any]:
        """
        Executes the complete 4-step DORA handshake atomically and logs all transactions.
        """
        # 1 & 2. DISCOVER & OFFER
        offer_res = self.discover(device_id, device_class)
        if not offer_res.get("success"):
            return offer_res

        offered_ip = offer_res["offered_ip"]
        duration = offer_res["duration_mins"]
        audit_dict = offer_res["audit_trail"]
        audit_obj = AuditTrail(**audit_dict) if audit_dict else None

        # 3. REQUEST
        self.request(device_id, offered_ip)

        # 4. ACK
        ack_res = self.ack(device_id, offered_ip, duration, audit_obj)
        if not ack_res.get("success"):
            return ack_res

        return {
            "success": True,
            "device_id": device_id,
            "device_class": device_class,
            "ip_address": offered_ip,
            "lease": ack_res["lease"],
            "audit_trail": audit_dict,
            "events_logged": 4,
        }

    # --------------------------------------------------------------------------
    # Lease Renewal & Rebind
    # --------------------------------------------------------------------------

    def renew(self, device_id: str) -> Dict[str, Any]:
        """
        DHCP RENEW: Client requests lease extension (typically at T1).
        In ADAPTIVE mode, computes new lease duration based on CURRENT pool utilization
        and updated device stability.
        Policy guardrail: Never alters existing valid active leases retroactively;
        adaptation occurs at the moment of renewal.
        """
        lid = self.active_leases_by_device.get(device_id)
        if not lid or lid not in self.leases:
            return {
                "success": False,
                "error": "NO_ACTIVE_LEASE",
                "message": f"No active lease found for device {device_id}.",
            }

        lease = self.leases[lid]
        if not lease.is_active:
            return {
                "success": False,
                "error": "LEASE_EXPIRED",
                "message": f"Lease for device {device_id} has expired.",
            }

        dev = self.get_or_create_device(device_id)
        util_pct = self.pool_manager.calculate_utilization()

        # Compute fresh lease duration
        new_duration, audit = self.adaptive_engine.compute_lease(dev, util_pct, self.config)

        # Update lease
        lease.duration_mins = new_duration
        lease.start_time = self.sim_time
        lease.expiry_time = self.sim_time + new_duration
        lease.t1_renewal = self.sim_time + (0.50 * new_duration)
        lease.t2_rebind = self.sim_time + (0.875 * new_duration)
        lease.audit_trail = audit

        self.log_event(
            event_type=DHCPMessageType.RENEW.value,
            message=f"DHCPRENEW from {device_id}: Extended IP {lease.ip_address} for {new_duration} mins (New Expiry: t={lease.expiry_time})",
            device_id=device_id,
            ip_address=lease.ip_address,
            details=lease.to_dict(),
        )

        return {
            "success": True,
            "device_id": device_id,
            "ip_address": lease.ip_address,
            "renewed_lease": lease.to_dict(),
            "audit_trail": audit.to_dict(),
        }

    def rebind(self, device_id: str) -> Dict[str, Any]:
        """
        DHCP REBIND: Broadcast rebind when renewal was missed past T2.
        """
        self.log_event(
            event_type=DHCPMessageType.REBIND.value,
            message=f"DHCPREBIND broadcast from {device_id}",
            device_id=device_id,
        )
        return self.renew(device_id)

    # --------------------------------------------------------------------------
    # Lease Release & Silent Departures
    # --------------------------------------------------------------------------

    def release(self, device_id: str) -> Dict[str, Any]:
        """
        DHCP RELEASE: Explicit notification that device is relinquishing IP.
        Marks lease inactive, computes session dwell time, updates stability,
        and immediately reclaims address back to FREE.
        """
        lid = self.active_leases_by_device.get(device_id)
        if not lid or lid not in self.leases:
            return {
                "success": False,
                "error": "NO_ACTIVE_LEASE",
                "message": f"No active lease found for device {device_id}.",
            }

        lease = self.leases[lid]
        if not lease.is_active:
            return {
                "success": False,
                "error": "LEASE_NOT_ACTIVE",
                "message": f"Lease {lid} is already inactive.",
            }

        dev = self.get_or_create_device(device_id)

        # Compute session dwell time
        session_start = dev.session_start_sim_time if dev.session_start_sim_time is not None else lease.start_time
        dwell_mins = max(0.0, self.sim_time - session_start)

        # Update device profile metrics
        dev.record_completed_session(dwell_mins)

        # Terminate lease
        lease.is_active = False
        self.active_leases_by_device.pop(device_id, None)
        self.active_leases_by_ip.pop(lease.ip_address, None)

        # Reclaim IP back to pool
        reclaimed_entry = self.pool_manager.reclaim(lease.ip_address)

        self.log_event(
            event_type=DHCPMessageType.RELEASE.value,
            message=f"DHCPRELEASE from {device_id}: Relinquished {lease.ip_address} (Dwell: {dwell_mins:.1f} mins)",
            device_id=device_id,
            ip_address=lease.ip_address,
            details={"dwell_mins": dwell_mins, "is_stable": dev.is_stable},
        )

        self.log_event(
            event_type="IP_RECLAIMED",
            message=f"IP {lease.ip_address} reclaimed to status {reclaimed_entry.status}",
            device_id=device_id,
            ip_address=lease.ip_address,
        )

        return {
            "success": True,
            "device_id": device_id,
            "released_ip": lease.ip_address,
            "dwell_mins": round(dwell_mins, 2),
            "device_profile": dev.to_dict(),
        }

    def silent_leave(self, device_id: str) -> Dict[str, Any]:
        """
        Silent Departure: Device walks away or disconnects without sending DHCPRELEASE.
        CRITICAL RULE: The IP and lease remain ACTIVE until natural expiry_time.
        """
        lid = self.active_leases_by_device.get(device_id)
        if not lid or lid not in self.leases:
            return {
                "success": False,
                "error": "NO_ACTIVE_LEASE",
                "message": f"No active lease found for device {device_id}.",
            }

        lease = self.leases[lid]
        if not lease.is_active:
            return {
                "success": False,
                "error": "LEASE_NOT_ACTIVE",
                "message": f"Lease {lid} is already inactive.",
            }

        dev = self.get_or_create_device(device_id)
        dev.silently_left_sim_time = self.sim_time

        self.log_event(
            event_type="SILENT_DEPARTURE",
            message=(
                f"Silent departure: Device {device_id} disconnected without DHCPRELEASE. "
                f"IP {lease.ip_address} remains locked until expiry at t={lease.expiry_time}."
            ),
            device_id=device_id,
            ip_address=lease.ip_address,
            details={
                "departed_at_sim_time": self.sim_time,
                "lease_expiry_sim_time": lease.expiry_time,
                "remaining_lock_mins": max(0.0, lease.expiry_time - self.sim_time),
            },
        )

        return {
            "success": True,
            "device_id": device_id,
            "ip_address": lease.ip_address,
            "expiry_time": lease.expiry_time,
            "remaining_lock_mins": round(max(0.0, lease.expiry_time - self.sim_time), 2),
            "message": "Device departed silently. IP remains allocated until lease expiration.",
        }

    # --------------------------------------------------------------------------
    # Logical Simulation Clock & Expiration Sweep
    # --------------------------------------------------------------------------

    def advance_time(self, mins: float) -> Dict[str, Any]:
        """
        Advances the logical simulation clock by `mins` minutes.
        Automatically checks expirations, marks expired leases inactive,
        credits session dwell time, and reclaims addresses back to FREE.
        """
        if mins < 0:
            raise ValueError("Simulation time cannot move backward.")

        previous_time = self.sim_time
        self.sim_time = round(self.sim_time + float(mins), 2)

        expired_records: List[Dict[str, Any]] = []

        # Find all active leases that have reached or passed their expiration time
        active_lids = list(self.active_leases_by_device.values())
        for lid in active_lids:
            lease = self.leases.get(lid)
            if not lease or not lease.is_active:
                continue

            if self.sim_time >= lease.expiry_time:
                # Mark lease inactive
                lease.is_active = False

                dev = self.devices.get(lease.device_id)
                dwell_mins = lease.duration_mins
                if dev:
                    # If device left silently, dwell is up to silent departure; else full duration
                    session_start = dev.session_start_sim_time if dev.session_start_sim_time is not None else lease.start_time
                    if dev.silently_left_sim_time is not None:
                        dwell_mins = max(0.0, dev.silently_left_sim_time - session_start)
                    else:
                        dwell_mins = max(0.0, lease.expiry_time - session_start)
                    dev.record_completed_session(dwell_mins)

                # Clean lookup tables
                self.active_leases_by_device.pop(lease.device_id, None)
                self.active_leases_by_ip.pop(lease.ip_address, None)

                # Reclaim address
                reclaimed_entry = self.pool_manager.reclaim(lease.ip_address)

                self.log_event(
                    event_type="LEASE_EXPIRED",
                    message=f"Lease {lease.lease_id} for {lease.device_id} on {lease.ip_address} expired at t={lease.expiry_time}",
                    device_id=lease.device_id,
                    ip_address=lease.ip_address,
                    details={"duration_mins": lease.duration_mins, "dwell_mins": dwell_mins},
                )

                self.log_event(
                    event_type="IP_RECLAIMED",
                    message=f"IP {lease.ip_address} reclaimed to pool status {reclaimed_entry.status}",
                    device_id=lease.device_id,
                    ip_address=lease.ip_address,
                )

                expired_records.append({
                    "lease_id": lease.lease_id,
                    "device_id": lease.device_id,
                    "ip_address": lease.ip_address,
                    "expired_at": lease.expiry_time,
                    "dwell_mins": round(dwell_mins, 2),
                })

        self.log_event(
            event_type="TIME_ADVANCED",
            message=f"Clock advanced by {mins} mins: t={previous_time} -> t={self.sim_time}. {len(expired_records)} leases expired.",
            details={
                "from_t": previous_time,
                "to_t": self.sim_time,
                "delta_mins": mins,
                "expired_count": len(expired_records),
            },
        )

        return {
            "previous_sim_time": previous_time,
            "current_sim_time": self.sim_time,
            "advanced_by_mins": mins,
            "expired_leases_count": len(expired_records),
            "expired_leases": expired_records,
            "pool_utilization_pct": self.pool_manager.calculate_utilization(),
        }

    # --------------------------------------------------------------------------
    # Query Helpers
    # --------------------------------------------------------------------------

    def get_leases(self, status: str = "all", device_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Retrieves leases filtered by active/expired status and device_id.
        """
        results: List[Dict[str, Any]] = []
        for lease in self.leases.values():
            if status == "active" and not lease.is_active:
                continue
            if status == "expired" and lease.is_active:
                continue
            if device_id and lease.device_id != device_id:
                continue
            results.append(lease.to_dict())

        # Sort newest start_time first
        results.sort(key=lambda x: x["start_time"], reverse=True)
        return results

    def get_devices(self) -> List[Dict[str, Any]]:
        """
        Retrieves all registered device profiles with stability metrics.
        """
        return [dev.to_dict() for dev in self.devices.values()]

    def get_events(
        self,
        limit: int = 50,
        event_type: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Returns recent chronological log events.
        """
        filtered = self.events
        if event_type:
            filtered = [e for e in filtered if e.event_type.lower() == event_type.lower()]
        # Return recent last `limit` events in chronological or reverse-chronological order
        recent = filtered[-limit:]
        return [e.to_dict() for e in reversed(recent)]
