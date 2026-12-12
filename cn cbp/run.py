"""
Command-Line Interface for the Adaptive IPAM & DHCP Simulation Engine.
"""

import sys
import argparse
import unittest
import json


def run_server(host: str, port: int, debug: bool):
    from backend import app
    print("=" * 65)
    print(f" Starting Adaptive IPAM & DHCP Simulation Backend")
    print(f" Dashboard URL: http://{host}:{port}/")
    print(f" REST API Base: http://{host}:{port}/api")
    print("=" * 65)
    app.run(host=host, port=port, debug=debug)


def run_tests():
    print("Running test suite...")
    loader = unittest.TestLoader()
    suite = loader.discover("tests", pattern="test_*.py")
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)


def run_scenario_cli(scenario_name: str):
    from app.scenario_runner import ScenarioRunner
    scenarios = {
        "guest_burst": ScenarioRunner.run_guest_burst,
        "silent_departures": ScenarioRunner.run_silent_departures,
        "pool_exhaustion": ScenarioRunner.run_pool_exhaustion,
        "conflict_quarantine": ScenarioRunner.run_conflict_quarantine,
    }
    func = scenarios.get(scenario_name.lower())
    if not func:
        print(f"Unknown scenario '{scenario_name}'. Valid options: {list(scenarios.keys())}")
        sys.exit(1)

    print(f"Executing scenario: {scenario_name}...")
    res = func()
    print(json.dumps(res, indent=2))


def run_benchmark_cli(total_ips: int, base_lease: float):
    from app.scenario_runner import ScenarioRunner
    print(f"Running comparative benchmark (Pool size: {total_ips}, Base lease: {base_lease}m)...")
    res = ScenarioRunner.run_comparative_benchmark(total_ips=total_ips, base_lease=base_lease)
    print(json.dumps(res, indent=2))


def main():
    parser = argparse.ArgumentParser(description="Adaptive IPAM & DHCP Pool Optimization CLI")
    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")

    # server
    server_parser = subparsers.add_parser("server", help="Launch the Flask REST API server")
    server_parser.add_argument("--host", default="127.0.0.1", help="Host to bind")
    server_parser.add_argument("--port", type=int, default=5000, help="Port to bind")
    server_parser.add_argument("--no-debug", action="store_true", help="Disable debug mode")

    # test
    subparsers.add_parser("test", help="Execute the complete automated test suite")

    # scenario
    scen_parser = subparsers.add_parser("scenario", help="Run a predefined test scenario")
    scen_parser.add_argument("name", choices=["guest_burst", "silent_departures", "pool_exhaustion", "conflict_quarantine"])

    # benchmark
    bm_parser = subparsers.add_parser("benchmark", help="Execute the Fixed vs Adaptive comparative benchmark")
    bm_parser.add_argument("--ips", type=int, default=30, help="Total pool size")
    bm_parser.add_argument("--base-lease", type=float, default=120.0, help="Base lease duration in minutes")

    args = parser.parse_args()

    if args.command == "server":
        run_server(args.host, args.port, not args.no_debug)
    elif args.command == "test":
        run_tests()
    elif args.command == "scenario":
        run_scenario_cli(args.name)
    elif args.command == "benchmark":
        run_benchmark_cli(args.ips, args.base_lease)
    else:
        # Default: run server
        run_server("127.0.0.1", 5000, True)


if __name__ == "__main__":
    main()
