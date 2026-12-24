"""Compare live FRR neighbor and route data with the full-mesh lab inventory."""

import json
import subprocess
from pathlib import Path

from src.validate_inventory import load_inventory, validate_inventory

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPORT_PATH = PROJECT_ROOT / "reports" / "network-health.json"


class InvalidRouterResponse(ValueError):
    """FRR returned JSON that cannot be used to assess this router."""


def execute_command(container, command):
    result = subprocess.run(
        ["sudo", "-n", "docker", "exec", container, "vtysh", "-c", command],
        capture_output=True,
        text=True,
        check=True,
        timeout=15,
    )
    data = json.loads(result.stdout)
    if not isinstance(data, dict):
        raise InvalidRouterResponse("Unexpected JSON response")
    return data


def collect_router_state(hostname):
    container = f"clab-routeguard-{hostname.lower()}"
    return {
        "neighbors": execute_command(container, "show ip ospf neighbor json"),
        "routes": execute_command(container, "show ip route ospf json"),
    }


def validate_router_state(state, expected_loopbacks):
    neighbors = state["neighbors"].get("neighbors")
    if not isinstance(neighbors, dict):
        raise InvalidRouterResponse("Unexpected OSPF neighbor JSON structure")
    routes = state["routes"]
    if not isinstance(routes, dict):
        raise InvalidRouterResponse("Unexpected OSPF route JSON structure")

    issues = []
    expected_ids = set()
    for loopback in expected_loopbacks:
        router_id = loopback.split("/")[0]
        expected_ids.add(router_id)
        adjacencies = neighbors.get(router_id, [])
        if not isinstance(adjacencies, list) or not all(
            isinstance(adj, dict) and isinstance(adj.get("nbrState"), str)
            for adj in adjacencies
        ):
            raise InvalidRouterResponse("Unexpected adjacency structure")
        if not any(adj["nbrState"].split("/")[0] == "Full" for adj in adjacencies):
            issues.append(f"Missing Full OSPF adjacency: {router_id}")

        entries = routes.get(loopback, [])
        if not isinstance(entries, list) or not all(
            isinstance(entry, dict) for entry in entries
        ):
            raise InvalidRouterResponse(f"Unexpected route structure for {loopback}")
        if not any(entry.get("protocol") == "ospf" for entry in entries):
            issues.append(f"Missing OSPF route: {loopback}")

    for router_id in sorted(set(neighbors) - expected_ids):
        issues.append(f"Unexpected OSPF neighbor: {router_id}")
    return issues


def main():
    devices = load_inventory()["devices"]
    if not devices:
        print("[FAIL] No devices in inventory")
        return 1
    validate_inventory(devices)

    report = {}
    failures = 0
    for device in devices:
        hostname = device["hostname"]
        # Each other router is a direct neighbor in the full-mesh lab.
        expected_loopbacks = [
            other["loopback"] for other in devices if other["hostname"] != hostname
        ]
        try:
            state = collect_router_state(hostname)
            issues = validate_router_state(state, expected_loopbacks)
        except (subprocess.SubprocessError, ValueError, OSError) as error:
            state = None
            issues = [str(error)]

        status = "FAIL" if issues else "PASS"
        if issues:
            failures += 1

        report[hostname] = {"status": status, "issues": issues, "state": state}
        print(f"[{status}] {hostname}")
        for issue in issues:
            print(f"  - {issue}")

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=4) + "\n", encoding="utf-8")

    print(f"\nRouters checked: {len(devices)}")
    print(f"Healthy routers: {len(devices) - failures}")
    print(f"Unhealthy routers: {failures}")
    print(f"Report saved to: {REPORT_PATH}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
