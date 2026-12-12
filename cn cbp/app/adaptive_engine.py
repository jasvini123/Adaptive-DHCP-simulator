"""
Adaptive Lease Engine implementing bounded multi-factor dynamic lease calculation.
"""

from __future__ import annotations
from typing import Tuple, Dict, Any, Optional
from app.models import DeviceProfile, DeviceClass, PoolConfig, AuditTrail, SystemMode


class AdaptiveLeaseEngine:
    """
    Computes lease durations using pool utilization, device behavioral class,
    and historical stability factors, strictly bounded by [min_lease, max_lease].
    """

    DEFAULT_UTILIZATION_FACTORS = [
        {"max_pct": 50.0, "factor": 1.5, "label": "<50% Low Pool Pressure"},
        {"max_pct": 80.0, "factor": 1.0, "label": "50-80% Moderate Pool Pressure"},
        {"max_pct": 100.0, "factor": 0.5, "label": ">80% Critical Pool Pressure"},
    ]

    DEFAULT_CLASS_FACTORS = {
        DeviceClass.GUEST.value: 0.5,
        DeviceClass.EMPLOYEE.value: 1.0,
        DeviceClass.SERVER.value: 2.0,
        DeviceClass.PRINTER_IOT.value: 2.0,
    }

    DEFAULT_STABILITY_FACTORS = {
        True: 1.5,   # Stable device (>=3 sessions AND avg_dwell >= threshold)
        False: 1.0,  # Unstable or newly observed device
    }

    def __init__(
        self,
        class_factors: Optional[Dict[str, float]] = None,
        stability_factors: Optional[Dict[bool, float]] = None,
    ):
        self.class_factors = class_factors or dict(self.DEFAULT_CLASS_FACTORS)
        self.stability_factors = stability_factors or dict(self.DEFAULT_STABILITY_FACTORS)

    def get_utilization_factor(self, utilization_pct: float) -> float:
        """
        Pool Factor:
        < 50%  -> 1.5
        50-80% -> 1.0
        > 80%  -> 0.5
        """
        if utilization_pct < 50.0:
            return 1.5
        elif utilization_pct <= 80.0:
            return 1.0
        else:
            return 0.5

    def get_class_factor(self, device_class: str) -> float:
        """
        Class Factor:
        Guest       -> 0.5
        Employee    -> 1.0
        Server      -> 2.0
        Printer/IoT -> 2.0
        """
        # Normalize class lookup
        normalized = device_class.strip()
        for k, v in self.class_factors.items():
            if k.lower() == normalized.lower():
                return v
        # Alternate string forms
        if "printer" in normalized.lower() or "iot" in normalized.lower():
            return 2.0
        if "server" in normalized.lower():
            return 2.0
        if "employee" in normalized.lower():
            return 1.0
        if "guest" in normalized.lower():
            return 0.5
        return 1.0

    def get_stability_factor(self, is_stable: bool) -> float:
        """
        Stability Factor:
        Stable        -> 1.5
        Unstable/New  -> 1.0
        """
        return self.stability_factors.get(bool(is_stable), 1.0)

    def compute_lease(
        self,
        device_profile: DeviceProfile,
        pool_utilization_pct: float,
        config: PoolConfig,
    ) -> Tuple[float, AuditTrail]:
        """
        Calculates lease duration.
        In FIXED mode: returns config.base_lease unconditionally.
        In ADAPTIVE mode:
          Raw Lease = Base Lease * Utilization Factor * Class Factor * Stability Factor
          Final Lease = max(Min Lease, min(Raw Lease, Max Lease))
        """
        # Guardrail: Check system mode
        if config.mode.upper() == SystemMode.FIXED.value:
            audit = AuditTrail(
                mode=SystemMode.FIXED.value,
                base_lease=config.base_lease,
                pool_utilization_pct=pool_utilization_pct,
                utilization_factor=1.0,
                device_class=device_profile.device_class,
                class_factor=1.0,
                is_stable=device_profile.is_stable,
                stability_factor=1.0,
                raw_lease=config.base_lease,
                min_lease=config.min_lease,
                max_lease=config.max_lease,
                final_lease=config.base_lease,
                clamping_reason="Fixed lease mode active (adaptive modifiers bypassed)",
            )
            return float(config.base_lease), audit

        # ADAPTIVE MODE calculation
        util_factor = self.get_utilization_factor(pool_utilization_pct)
        class_factor = self.get_class_factor(device_profile.device_class)
        stability_factor = self.get_stability_factor(device_profile.is_stable)

        raw_lease = config.base_lease * util_factor * class_factor * stability_factor

        # Bounding / Clamping
        if raw_lease < config.min_lease:
            final_lease = config.min_lease
            clamping_reason = f"Clamped to Min Lease ({config.min_lease} mins)"
        elif raw_lease > config.max_lease:
            final_lease = config.max_lease
            clamping_reason = f"Clamped to Max Lease ({config.max_lease} mins)"
        else:
            final_lease = raw_lease
            clamping_reason = f"Bounded naturally within [{config.min_lease}, {config.max_lease}] mins"

        audit = AuditTrail(
            mode=SystemMode.ADAPTIVE.value,
            base_lease=config.base_lease,
            pool_utilization_pct=pool_utilization_pct,
            utilization_factor=util_factor,
            device_class=device_profile.device_class,
            class_factor=class_factor,
            is_stable=device_profile.is_stable,
            stability_factor=stability_factor,
            raw_lease=raw_lease,
            min_lease=config.min_lease,
            max_lease=config.max_lease,
            final_lease=final_lease,
            clamping_reason=clamping_reason,
        )

        return float(final_lease), audit
