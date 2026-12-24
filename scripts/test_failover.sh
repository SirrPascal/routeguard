#!/usr/bin/env bash
# Only for the three-router RouteGuard Containerlab topology.
set -euo pipefail
cd "$(dirname "$0")/.."

container=clab-routeguard-r1
interface=eth2
report=reports/network-health.json

restore_link() {
    echo "Restoring R1 eth2..."
    sudo -n docker exec -u 0 "$container" ip link set dev "$interface" up
}

check_connectivity() {
    sudo -n docker exec "$container" ping -c 4 -W 2 -I 10.255.0.1 10.255.0.3
}

# An exit code of 1 alone could also mean a collection error.
save_snapshot() {
    local phase=$1
    python - "$phase" "$report" <<'PY'
import json
import sys
from pathlib import Path

from src.network_assurance import route_is_forwarding

phase = sys.argv[1]
report = json.loads(Path(sys.argv[2]).read_text())
expected = {"R1": [], "R2": [], "R3": []}
cost, via = 10, "10.0.13.2"
if phase == "degraded":
    expected["R1"] = ["Missing Full OSPF adjacency: 10.255.0.3"]
    expected["R3"] = ["Missing Full OSPF adjacency: 10.255.0.1"]
    cost, via = 20, "10.0.12.2"

if set(report) != set(expected):
    sys.exit("Unexpected router inventory")
for name, issues in expected.items():
    row = report[name]
    status = "FAIL" if issues else "PASS"
    if row["state"] is None or row["status"] != status or row["issues"] != issues:
        sys.exit(f"Unexpected {phase} result for {name}: {row['issues']}")

routes = report["R1"]["state"]["routes"]["10.255.0.3/32"]
if not any(
    route_is_forwarding(route) and route["metric"] == cost
    and any(hop.get("ip") == via and hop.get("active") and hop.get("fib")
            for hop in route["nexthops"])
    for route in routes
):
    sys.exit(f"Expected R1 to reach R3 via {via} at cost {cost}")
print(f"{phase}: R1 reaches R3 via {via} at cost {cost}")
PY
    cp "$report" "reports/network-health-$phase.json"
}

# The read-only sudo -n check below verifies Docker access before any changes.
mkdir -p reports
exec 9>reports/failover.lock
flock -n 9 || { echo "Failover test already running" >&2; exit 1; }
lab=$(sudo -n docker inspect -f '{{index .Config.Labels "containerlab"}} {{.HostConfig.NetworkMode}}' "$container")
if [[ "$lab" != "routeguard routeguard-mgmt" ]] ||
    ! sudo -n docker exec "$container" ip -o -4 addr show dev "$interface" | grep -Fq 'inet 10.0.13.1/30 '; then
    echo "Refusing to change an unrecognized lab interface" >&2
    exit 1
fi

echo "===== BASELINE VALIDATION ====="
python -m src.network_assurance
save_snapshot baseline
check_connectivity

trap restore_link EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

echo "===== INJECTING LINK FAILURE ====="
sudo -n docker exec -u 0 "$container" ip link set dev "$interface" down
echo "Waiting 45 seconds for OSPF convergence..."
sleep 45

echo "===== DEGRADED NETWORK VALIDATION ====="
result=0
python -m src.network_assurance || result=$?
echo "Degraded exit code: $result"
if [[ "$result" -ne 1 ]]; then
    echo "Expected assurance to return 1 during failure" >&2
    exit 1
fi
save_snapshot degraded

echo "===== ALTERNATE ROUTE ====="
sudo -n docker exec "$container" vtysh -c "show ip route 10.255.0.3/32"
echo "===== CONNECTIVITY DURING FAILURE ====="
check_connectivity

echo "===== RECOVERING NETWORK ====="
start=$EPOCHREALTIME
restore_link
trap - EXIT
for attempt in {1..12}; do
    echo "Recovery check: $attempt"
    if python -m src.network_assurance; then
        end=$EPOCHREALTIME
        save_snapshot recovered
        awk -v start="$start" -v end="$end" 'BEGIN {printf "Recovery observed after %.3f seconds\n", end-start}'
        check_connectivity
        echo "===== RECOVERY VALIDATED ====="
        exit 0
    fi
    sleep 5
done

echo "ERROR: Network did not recover." >&2
exit 1
