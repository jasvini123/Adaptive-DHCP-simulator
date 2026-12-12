"""
Pool Manager for IP Address Pool lifecycle, reservations, allocations, and quarantines.
"""

from __future__ import annotations
import ipaddress
import time
from typing import Dict, List, Optional, Tuple, Any
from app.models import IPAddress, IPStatus, PoolConfig


class PoolManager:
    """
    Manages the usable IPv4 address space, static reservations,
    allocations, quarantine states, and pool utilization calculation.
    """

    def __init__(self, config: Optional[PoolConfig] = None):
        self.config = config or PoolConfig()
        self.addresses: Dict[str, IPAddress] = {}
        self._initialize_pool(self.config.subnet, self.config.start_ip, self.config.end_ip)

    def _initialize_pool(self, subnet_str: str, start_ip_str: str, end_ip_str: str) -> None:
        """
        Validates subnet and bounds, then initializes IPAddress models for the range.
        """
        network = ipaddress.IPv4Network(subnet_str, strict=False)
        start_addr = ipaddress.IPv4Address(start_ip_str)
        end_addr = ipaddress.IPv4Address(end_ip_str)

        if start_addr not in network:
            raise ValueError(f"Start IP {start_ip_str} does not belong to subnet {subnet_str}")
        if end_addr not in network:
            raise ValueError(f"End IP {end_ip_str} does not belong to subnet {subnet_str}")
        if int(start_addr) > int(end_addr):
            raise ValueError(f"Start IP {start_ip_str} is greater than End IP {end_ip_str}")

        new_addresses: Dict[str, IPAddress] = {}
        curr = int(start_addr)
        end = int(end_addr)

        while curr <= end:
            ip_str = str(ipaddress.IPv4Address(curr))
            # Preserve existing entry state if reconfiguring overlap
            if ip_str in self.addresses:
                new_addresses[ip_str] = self.addresses[ip_str]
            else:
                new_addresses[ip_str] = IPAddress(
                    ip=ip_str,
                    status=IPStatus.FREE.value,
                    device_id=None,
                    lease_id=None,
                    quarantine_reason=None,
                    reserved_device_id=None,
                    updated_at=time.time(),
                )
            curr += 1

        self.addresses = new_addresses
        self.config.subnet = subnet_str
        self.config.start_ip = start_ip_str
        self.config.end_ip = end_ip_str

    def configure(
        self,
        subnet: str,
        start_ip: str,
        end_ip: str,
        base_lease: Optional[float] = None,
        min_lease: Optional[float] = None,
        max_lease: Optional[float] = None,
        mode: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Reconfigures pool boundaries and lease parameters.
        """
        self._initialize_pool(subnet, start_ip, end_ip)
        if base_lease is not None:
            self.config.base_lease = float(base_lease)
        if min_lease is not None:
            self.config.min_lease = float(min_lease)
        if max_lease is not None:
            self.config.max_lease = float(max_lease)
        if mode is not None:
            self.config.mode = mode.upper()
        return self.get_status()

    def get_address(self, ip_str: str) -> Optional[IPAddress]:
        return self.addresses.get(ip_str)

    def get_all_addresses(self) -> List[IPAddress]:
        # Return sorted by integer IP address
        return sorted(
            self.addresses.values(),
            key=lambda x: int(ipaddress.IPv4Address(x.ip)),
        )

    def allocate(
        self,
        device_id: str,
        preferred_ip: Optional[str] = None,
        lease_id: Optional[str] = None,
    ) -> Optional[IPAddress]:
        """
        Selects and marks an IP address as LEASED for device_id.
        Priority:
        1. Address statically reserved for this device_id.
        2. Preferred IP if specified and FREE.
        3. First available FREE IP in the pool range.
        Returns IPAddress object or None if exhausted.
        """
        target_entry: Optional[IPAddress] = None

        # 1. Check if device has a static reservation
        for entry in self.addresses.values():
            if entry.reserved_device_id == device_id and entry.status != IPStatus.QUARANTINED.value:
                target_entry = entry
                break

        # 2. Check preferred IP if free
        if not target_entry and preferred_ip:
            cand = self.addresses.get(preferred_ip)
            if cand and cand.status == IPStatus.FREE.value:
                target_entry = cand

        # 3. First available FREE IP
        if not target_entry:
            sorted_entries = sorted(
                self.addresses.values(),
                key=lambda x: int(ipaddress.IPv4Address(x.ip)),
            )
            for entry in sorted_entries:
                if entry.status == IPStatus.FREE.value:
                    target_entry = entry
                    break

        if not target_entry:
            return None  # Pool exhausted

        target_entry.status = IPStatus.LEASED.value
        target_entry.device_id = device_id
        target_entry.lease_id = lease_id
        target_entry.updated_at = time.time()
        return target_entry

    def reserve(self, device_id: str, ip_str: str) -> IPAddress:
        """
        Creates a static reservation binding an IP to a specific device_id.
        """
        entry = self.addresses.get(ip_str)
        if not entry:
            raise ValueError(f"IP address {ip_str} is not within the managed pool.")
        if entry.status == IPStatus.QUARANTINED.value:
            raise ValueError(f"Cannot reserve quarantined IP {ip_str}. Unquarantine first.")

        entry.reserved_device_id = device_id
        # If not currently leased by someone else, mark as RESERVED
        if entry.status != IPStatus.LEASED.value or entry.device_id == device_id:
            entry.status = IPStatus.RESERVED.value
            entry.device_id = device_id

        entry.updated_at = time.time()
        return entry

    def quarantine(self, ip_str: str, reason: str) -> IPAddress:
        """
        Quarantines an IP address due to conflict (e.g. ARP collision),
        preventing any lease allocation until manually resolved.
        """
        entry = self.addresses.get(ip_str)
        if not entry:
            raise ValueError(f"IP address {ip_str} is not within the managed pool.")

        entry.status = IPStatus.QUARANTINED.value
        entry.quarantine_reason = reason
        entry.device_id = None
        entry.lease_id = None
        entry.updated_at = time.time()
        return entry

    def unquarantine(self, ip_str: str) -> IPAddress:
        """
        Clears quarantine status on an IP address, restoring it to FREE or RESERVED.
        """
        entry = self.addresses.get(ip_str)
        if not entry:
            raise ValueError(f"IP address {ip_str} is not within the managed pool.")

        entry.quarantine_reason = None
        if entry.reserved_device_id:
            entry.status = IPStatus.RESERVED.value
            entry.device_id = entry.reserved_device_id
        else:
            entry.status = IPStatus.FREE.value
            entry.device_id = None
            entry.lease_id = None

        entry.updated_at = time.time()
        return entry

    def reclaim(self, ip_str: str) -> IPAddress:
        """
        Reclaims an expired or released IP address back to FREE or RESERVED.
        """
        entry = self.addresses.get(ip_str)
        if not entry:
            raise ValueError(f"IP address {ip_str} is not within the managed pool.")

        # If quarantined, stay quarantined
        if entry.status == IPStatus.QUARANTINED.value:
            entry.lease_id = None
            return entry

        entry.lease_id = None
        if entry.reserved_device_id:
            entry.status = IPStatus.RESERVED.value
            entry.device_id = entry.reserved_device_id
        else:
            entry.status = IPStatus.FREE.value
            entry.device_id = None

        entry.updated_at = time.time()
        return entry

    def calculate_utilization(self) -> float:
        """
        Calculates utilization percentage: (Allocated / Usable) * 100.
        Usable = Total IPs in pool - Quarantined IPs.
        Allocated = LEASED IPs (active leases).
        """
        total = len(self.addresses)
        quarantined = sum(1 for a in self.addresses.values() if a.status == IPStatus.QUARANTINED.value)
        usable = max(0, total - quarantined)
        allocated = sum(1 for a in self.addresses.values() if a.status == IPStatus.LEASED.value)

        if usable == 0:
            return 100.0 if total > 0 else 0.0
        return round((allocated / usable) * 100.0, 2)

    def get_status(self) -> Dict[str, Any]:
        """
        Returns comprehensive pool status and breakdown metrics.
        """
        total = len(self.addresses)
        free_count = sum(1 for a in self.addresses.values() if a.status == IPStatus.FREE.value)
        leased_count = sum(1 for a in self.addresses.values() if a.status == IPStatus.LEASED.value)
        reserved_count = sum(1 for a in self.addresses.values() if a.status == IPStatus.RESERVED.value)
        quarantined_count = sum(1 for a in self.addresses.values() if a.status == IPStatus.QUARANTINED.value)
        usable = max(0, total - quarantined_count)
        utilization_pct = self.calculate_utilization()

        return {
            "config": self.config.to_dict(),
            "total_ips": total,
            "usable_ips": usable,
            "allocated_ips": leased_count,
            "free_ips": free_count,
            "leased_ips": leased_count,
            "reserved_ips": reserved_count,
            "quarantined_ips": quarantined_count,
            "utilization_pct": utilization_pct,
        }
