import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

from prometheus_client import CollectorRegistry, Gauge, start_http_server

from src.network_assurance import collect_router_state, route_is_forwarding

ROUTER_LOOPBACKS = {
    "R1": "10.255.0.1/32",
    "R2": "10.255.0.2/32",
    "R3": "10.255.0.3/32",
}


def summarize_state(
    neighbor_data: dict,
    route_data: dict,
    expected_loopbacks: set[str],
) -> dict:
    """Convert live FRR state into operational measurements."""

    neighbors = neighbor_data["neighbors"]

    full_neighbors = {
        router_id
        for router_id, entries in neighbors.items()
        if any(entry.get("nbrState", "").split("/")[0] == "Full" for entry in entries)
    }

    installed_prefixes = {
        prefix
        for prefix, entries in route_data.items()
        if any(route_is_forwarding(route) for route in entries)
    }

    expected_neighbors = {prefix.split("/")[0] for prefix in expected_loopbacks}

    healthy = (
        set(neighbors) == expected_neighbors
        and full_neighbors == expected_neighbors
        and expected_loopbacks.issubset(installed_prefixes)
    )

    return {
        "healthy": int(healthy),
        "full_neighbors": len(full_neighbors),
        "installed_prefixes": len(installed_prefixes),
    }


def collect_router(hostname: str) -> dict | None:
    expected_loopbacks = {
        prefix for router, prefix in ROUTER_LOOPBACKS.items() if router != hostname
    }

    try:
        state = collect_router_state(hostname)
        return summarize_state(
            state["neighbors"],
            state["routes"],
            expected_loopbacks,
        )

    except (
        OSError,
        subprocess.SubprocessError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
    ) as error:
        print(f"[ERROR] {hostname}: {error}", flush=True)
        return None


def main():
    registry = CollectorRegistry()

    collection_success = Gauge(
        "routeguard_collection_success",
        "Whether router telemetry collection succeeded",
        ["router"],
        registry=registry,
    )

    router_healthy = Gauge(
        "routeguard_router_healthy",
        "Whether expected OSPF state is healthy",
        ["router"],
        registry=registry,
    )

    full_neighbors = Gauge(
        "routeguard_ospf_full_neighbors",
        "Number of FULL OSPF neighbors",
        ["router"],
        registry=registry,
    )

    installed_prefixes = Gauge(
        "routeguard_ospf_installed_prefixes",
        "Number of installed OSPF forwarding prefixes",
        ["router"],
        registry=registry,
    )

    last_poll = Gauge(
        "routeguard_last_poll_timestamp_seconds",
        "Timestamp of latest completed collection attempt",
        ["router"],
        registry=registry,
    )

    start_http_server(
        9108,
        addr="127.0.0.1",
        registry=registry,
    )

    print(
        "RouteGuard exporter: http://127.0.0.1:9108/metrics",
        flush=True,
    )

    with ThreadPoolExecutor(max_workers=3) as executor:
        while True:
            results = executor.map(
                collect_router,
                ROUTER_LOOPBACKS,
            )

            for router, result in zip(ROUTER_LOOPBACKS, results, strict=True):
                last_poll.labels(router).set(time.time())

                if result is None:
                    collection_success.labels(router).set(0)

                    router_healthy.labels(router).set(float("nan"))
                    full_neighbors.labels(router).set(float("nan"))
                    installed_prefixes.labels(router).set(float("nan"))

                    continue

                collection_success.labels(router).set(1)

                router_healthy.labels(router).set(result["healthy"])

                full_neighbors.labels(router).set(result["full_neighbors"])

                installed_prefixes.labels(router).set(result["installed_prefixes"])

            time.sleep(10)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nExporter stopped.")
