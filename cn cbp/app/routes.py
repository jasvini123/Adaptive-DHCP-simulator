"""
Flask Blueprint defining REST API endpoints for Adaptive IPAM and DHCP Engine.
"""

from __future__ import annotations
from flask import Blueprint, request, jsonify, render_template_string
from typing import Dict, Any
from app.state_manager import get_state_manager
from app.scenario_runner import ScenarioRunner
from app.models import DeviceClass, SystemMode

api_bp = Blueprint("api", __name__, url_prefix="/api")


# --------------------------------------------------------------------------
# 1. POOL MANAGEMENT ENDPOINTS
# --------------------------------------------------------------------------

@api_bp.route("/pool/configure", methods=["POST"])
def configure_pool():
    """
    POST /api/pool/configure
    Body: { subnet, start_ip, end_ip, base_lease, min_lease, max_lease, mode, stability_dwell_threshold }
    """
    data = request.get_json(silent=True) or {}
    state_mgr = get_state_manager()

    try:
        status = state_mgr.configure_pool(
            subnet=data.get("subnet"),
            start_ip=data.get("start_ip"),
            end_ip=data.get("end_ip"),
            base_lease=data.get("base_lease"),
            min_lease=data.get("min_lease"),
            max_lease=data.get("max_lease"),
            mode=data.get("mode"),
            stability_dwell_threshold=data.get("stability_dwell_threshold"),
        )
        return jsonify({
            "success": True,
            "message": "Pool successfully configured.",
            "pool_status": status,
        }), 200
    except ValueError as e:
        return jsonify({"success": False, "error": "INVALID_CONFIG", "message": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "error": "INTERNAL_ERROR", "message": str(e)}), 500


@api_bp.route("/pool/status", methods=["GET"])
def get_pool_status():
    """
    GET /api/pool/status
    Returns comprehensive pool statistics, breakdown counts, and current clock.
    """
    state_mgr = get_state_manager()
    status = state_mgr.get_pool_status()
    return jsonify({
        "success": True,
        "status": status,
    }), 200


@api_bp.route("/pool/addresses", methods=["GET"])
def get_pool_addresses():
    """
    GET /api/pool/addresses
    Returns full address allocation table.
    """
    state_mgr = get_state_manager()
    addresses = state_mgr.get_all_addresses()
    return jsonify({
        "success": True,
        "count": len(addresses),
        "addresses": addresses,
    }), 200


@api_bp.route("/pool/leases", methods=["GET"])
def get_leases():
    """
    GET /api/pool/leases?status=all|active|expired&device_id=...
    """
    status_filter = request.args.get("status", "all")
    device_id = request.args.get("device_id")
    state_mgr = get_state_manager()

    leases = state_mgr.get_leases(status=status_filter, device_id=device_id)
    return jsonify({
        "success": True,
        "count": len(leases),
        "leases": leases,
    }), 200


@api_bp.route("/pool/reserve", methods=["POST"])
def reserve_address():
    """
    POST /api/pool/reserve
    Body: { device_id, ip_address }
    """
    data = request.get_json(silent=True) or {}
    device_id = data.get("device_id")
    ip_address = data.get("ip_address")

    if not device_id or not ip_address:
        return jsonify({
            "success": False,
            "error": "MISSING_FIELDS",
            "message": "Both 'device_id' and 'ip_address' are required.",
        }), 400

    state_mgr = get_state_manager()
    try:
        result = state_mgr.reserve(device_id.strip(), ip_address.strip())
        return jsonify(result), 200
    except ValueError as e:
        return jsonify({"success": False, "error": "RESERVATION_FAILED", "message": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "error": "INTERNAL_ERROR", "message": str(e)}), 500


@api_bp.route("/pool/quarantine", methods=["POST"])
def quarantine_address():
    """
    POST /api/pool/quarantine
    Body: { ip_address, reason }
    """
    data = request.get_json(silent=True) or {}
    ip_address = data.get("ip_address")
    reason = data.get("reason", "IP conflict / ARP anomaly detected")

    if not ip_address:
        return jsonify({
            "success": False,
            "error": "MISSING_FIELDS",
            "message": "'ip_address' is required.",
        }), 400

    state_mgr = get_state_manager()
    try:
        result = state_mgr.quarantine(ip_address.strip(), reason.strip())
        return jsonify(result), 200
    except ValueError as e:
        return jsonify({"success": False, "error": "QUARANTINE_FAILED", "message": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "error": "INTERNAL_ERROR", "message": str(e)}), 500


@api_bp.route("/pool/unquarantine", methods=["POST"])
def unquarantine_address():
    """
    POST /api/pool/unquarantine
    Body: { ip_address }
    """
    data = request.get_json(silent=True) or {}
    ip_address = data.get("ip_address")

    if not ip_address:
        return jsonify({"success": False, "error": "MISSING_FIELDS", "message": "'ip_address' is required."}), 400

    state_mgr = get_state_manager()
    try:
        result = state_mgr.unquarantine(ip_address.strip())
        return jsonify(result), 200
    except ValueError as e:
        return jsonify({"success": False, "error": "UNQUARANTINE_FAILED", "message": str(e)}), 400


# --------------------------------------------------------------------------
# 2. DHCP PROTOCOL ENDPOINTS
# --------------------------------------------------------------------------

@api_bp.route("/dhcp/dora", methods=["POST"])
def handle_dora():
    """
    POST /api/dhcp/dora
    Body: { device_id, device_class }
    Executes full DORA exchange: Discover -> Offer -> Request -> ACK.
    """
    data = request.get_json(silent=True) or {}
    device_id = data.get("device_id")
    device_class = data.get("device_class", DeviceClass.GUEST.value)

    if not device_id:
        return jsonify({
            "success": False,
            "error": "MISSING_DEVICE_ID",
            "message": "'device_id' is required.",
        }), 400

    state_mgr = get_state_manager()
    result = state_mgr.dora(device_id=device_id.strip(), device_class=device_class.strip())

    if not result.get("success"):
        return jsonify(result), 409  # Conflict / Exhaustion

    return jsonify(result), 200


@api_bp.route("/dhcp/renew", methods=["POST"])
def handle_renew():
    """
    POST /api/dhcp/renew
    Body: { device_id }
    """
    data = request.get_json(silent=True) or {}
    device_id = data.get("device_id")

    if not device_id:
        return jsonify({"success": False, "error": "MISSING_DEVICE_ID", "message": "'device_id' is required."}), 400

    state_mgr = get_state_manager()
    result = state_mgr.renew(device_id.strip())

    if not result.get("success"):
        return jsonify(result), 404

    return jsonify(result), 200


@api_bp.route("/dhcp/release", methods=["POST"])
def handle_release():
    """
    POST /api/dhcp/release
    Body: { device_id }
    """
    data = request.get_json(silent=True) or {}
    device_id = data.get("device_id")

    if not device_id:
        return jsonify({"success": False, "error": "MISSING_DEVICE_ID", "message": "'device_id' is required."}), 400

    state_mgr = get_state_manager()
    result = state_mgr.release(device_id.strip())

    if not result.get("success"):
        return jsonify(result), 404

    return jsonify(result), 200


@api_bp.route("/dhcp/silent-leave", methods=["POST"])
def handle_silent_leave():
    """
    POST /api/dhcp/silent-leave
    Body: { device_id }
    Client departs silently; IP remains allocated until expiry.
    """
    data = request.get_json(silent=True) or {}
    device_id = data.get("device_id")

    if not device_id:
        return jsonify({"success": False, "error": "MISSING_DEVICE_ID", "message": "'device_id' is required."}), 400

    state_mgr = get_state_manager()
    result = state_mgr.silent_leave(device_id.strip())

    if not result.get("success"):
        return jsonify(result), 404

    return jsonify(result), 200


# --------------------------------------------------------------------------
# 3. DEVICE REGISTRY ENDPOINT
# --------------------------------------------------------------------------

@api_bp.route("/devices", methods=["GET"])
def get_devices():
    """
    GET /api/devices
    Returns registered profiles, session counts, dwell times, and stability flags.
    """
    state_mgr = get_state_manager()
    devices = state_mgr.get_devices()
    return jsonify({
        "success": True,
        "count": len(devices),
        "devices": devices,
    }), 200


# --------------------------------------------------------------------------
# 4. SIMULATION CLOCK & CONTROL ENDPOINTS
# --------------------------------------------------------------------------

@api_bp.route("/simulation/advance-time", methods=["POST"])
def advance_time():
    """
    POST /api/simulation/advance-time
    Body: { minutes }
    """
    data = request.get_json(silent=True) or {}
    minutes = data.get("minutes", 15.0)

    try:
        mins_val = float(minutes)
        state_mgr = get_state_manager()
        res = state_mgr.advance_time(mins_val)
        return jsonify({
            "success": True,
            "result": res,
        }), 200
    except ValueError as e:
        return jsonify({"success": False, "error": "INVALID_TIME", "message": str(e)}), 400


@api_bp.route("/simulation/reset", methods=["POST"])
def reset_simulation():
    """
    POST /api/simulation/reset
    Resets simulation state.
    """
    state_mgr = get_state_manager()
    status = state_mgr.reset()
    return jsonify({
        "success": True,
        "message": "Simulation state successfully reset to initial default.",
        "pool_status": status,
    }), 200


@api_bp.route("/events", methods=["GET"])
def get_events():
    """
    GET /api/events?limit=50&type=...
    """
    limit = int(request.args.get("limit", 50))
    event_type = request.args.get("type")
    state_mgr = get_state_manager()

    events = state_mgr.get_events(limit=limit, event_type=event_type)
    return jsonify({
        "success": True,
        "count": len(events),
        "events": events,
    }), 200


# --------------------------------------------------------------------------
# 5. SCENARIOS & COMPARATIVE BENCHMARK
# --------------------------------------------------------------------------

@api_bp.route("/scenarios/run", methods=["POST"])
def run_scenario():
    """
    POST /api/scenarios/run
    Body: { scenario_name }
    Options: 'guest_burst', 'silent_departures', 'pool_exhaustion', 'conflict_quarantine'
    """
    data = request.get_json(silent=True) or {}
    name = (data.get("scenario_name") or "guest_burst").strip().lower()

    if name in ("guest_burst", "guest-burst", "burst"):
        res = ScenarioRunner.run_guest_burst()
    elif name in ("silent_departures", "silent-departures", "silent"):
        res = ScenarioRunner.run_silent_departures()
    elif name in ("pool_exhaustion", "pool-exhaustion", "exhaustion"):
        res = ScenarioRunner.run_pool_exhaustion()
    elif name in ("conflict_quarantine", "conflict-quarantine", "quarantine"):
        res = ScenarioRunner.run_conflict_quarantine()
    else:
        return jsonify({
            "success": False,
            "error": "UNKNOWN_SCENARIO",
            "message": f"Unknown scenario '{name}'. Valid scenarios: 'guest_burst', 'silent_departures', 'pool_exhaustion', 'conflict_quarantine'.",
        }), 400

    return jsonify({
        "success": True,
        "scenario_result": res,
    }), 200


@api_bp.route("/benchmark/compare", methods=["POST"])
def run_benchmark():
    """
    POST /api/benchmark/compare
    Body: { total_ips: 30, base_lease: 120.0 }
    Executes identical synthetic workload under FIXED vs ADAPTIVE lease modes.
    """
    data = request.get_json(silent=True) or {}
    total_ips = int(data.get("total_ips", 30))
    base_lease = float(data.get("base_lease", 120.0))

    try:
        report = ScenarioRunner.run_comparative_benchmark(
            total_ips=total_ips,
            base_lease=base_lease,
        )
        return jsonify({
            "success": True,
            "benchmark_report": report,
        }), 200
    except Exception as e:
        return jsonify({
            "success": False,
            "error": "BENCHMARK_FAILED",
            "message": str(e),
        }), 500
