import argparse
import json
import subprocess


def get_interface_cost(
    config: str,
    interface: str,
) -> int | None:
    """Find the explicitly configured OSPF interface cost."""

    found = False
    costs = []

    for line in config.splitlines():
        if line == f"interface {interface}":
            found = True
            continue

        if not found:
            continue

        if line and not line[0].isspace():
            break

        if line.strip().startswith("ip ospf cost "):
            costs.append(int(line.split()[-1]))

    if not found:
        raise ValueError(f"Interface not found: {interface}")

    if len(costs) > 1:
        raise ValueError("Multiple OSPF costs found")

    return costs[0] if costs else None


def route_matches(
    routes: dict,
    prefix: str,
    metric: int,
    next_hop: str,
) -> bool:
    """Verify an installed OSPF route and its forwarding path."""

    if not isinstance(routes, dict) or not isinstance(routes.get(prefix, []), list):
        raise TypeError("Invalid routing table")

    for route in routes.get(prefix, []):
        if not isinstance(route, dict):
            raise TypeError("Invalid route")
        if (
            route.get("protocol") != "ospf"
            or route.get("selected") is not True
            or route.get("installed") is not True
            or route.get("metric") != metric
        ):
            continue

        active_hops = {
            hop.get("ip")
            for hop in route.get("nexthops", [])
            if hop.get("active") is True and hop.get("fib") is True
        }

        if active_hops == {next_hop}:
            return True

    return False


def run_frr_command(container: str, command: str) -> str:
    result = subprocess.run(
        [
            "sudo",
            "-n",
            "docker",
            "exec",
            container,
            "vtysh",
            "-c",
            command,
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=15,
    )

    return result.stdout


def main() -> int:
    parser = argparse.ArgumentParser()

    parser.add_argument("container")
    parser.add_argument("interface")
    parser.add_argument("prefix")
    parser.add_argument("cost")
    parser.add_argument("metric", type=int)
    parser.add_argument("next_hop")

    args = parser.parse_args()

    try:
        expected_cost = None if args.cost == "default" else int(args.cost)

        config = run_frr_command(
            args.container,
            "show running-config",
        )

        routes = json.loads(
            run_frr_command(
                args.container,
                "show ip route ospf json",
            )
        )

        actual_cost = get_interface_cost(
            config,
            args.interface,
        )

        if actual_cost != expected_cost:
            print(f"[FAIL] Unexpected OSPF cost: {actual_cost}")
            return 1

        if not route_matches(
            routes,
            args.prefix,
            args.metric,
            args.next_hop,
        ):
            print("[FAIL] Unexpected forwarding path")
            return 1

    except (
        OSError,
        subprocess.SubprocessError,
        ValueError,
        TypeError,
        AttributeError,
    ) as error:
        print(f"[ERROR] {error}")
        return 2

    print(
        f"[PASS] {args.interface} cost {args.cost}, {args.prefix} metric {args.metric} via {args.next_hop}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
