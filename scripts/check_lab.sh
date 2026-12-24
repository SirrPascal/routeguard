#!/usr/bin/env bash
set -euo pipefail

routers=(r1 r2 r3)
commands=(
    "show version"
    "show interface brief"
    "show ip ospf interface"
    "show ip ospf neighbor"
    "show ip route ospf"
)

for router in "${routers[@]}"; do
    container="clab-routeguard-${router}"
    printf '\n===== ROUTER %s =====\n' "$router"
    for command in "${commands[@]}"; do
        printf '\n----- %s -----\n' "$command"
        sudo docker exec "$container" vtysh -c "$command"
    done
done

echo "Network inspection completed."
