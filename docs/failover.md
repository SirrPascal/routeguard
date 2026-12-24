# When four replies hid a missing link

[Project overview](../README.md) · [Lab runbook](runbook.md)

I disabled R1's `eth2` for 90 seconds in a three-router Containerlab network. The question was whether an operator could distinguish a working alternate path from a fully redundant network.

![R1 uses its direct link to R3 at cost 10 before the outage and the route through R2 at cost 20 during it.](assets/ospf-paths.svg)

## What the lab recorded

Times are UTC on 24 December 2026. The table gives observation times. Polling, scraping and rule evaluation each add delay.

| Time | Evidence |
| --- | --- |
| 16:46:46 | R1 had a direct route to R3. All routers had two Full neighbors. I took the R1 end of the R1–R3 link down. |
| About 32 seconds later | R1 and R3 each had one Full neighbor. R2 retained two. Both router alerts were pending. R1 selected R2 as next hop. |
| 16:47:59 | Both alerts were firing. The exporter and collection for all three routers remained available. |
| 16:48:16 | The shell cleanup restored R1 eth2. Assurance still reported missing adjacencies during recovery. |
| 16:49:05 | All three routers passed. R1 used the direct path again and Prometheus showed no active alerts. |

The route lookup on R1 and the loopback ping produced these excerpts during the outage.

```text
Routing entry for 10.255.0.3/32
  Known via "ospf", distance 110, metric 20, best
  Flags: Selected
  Status: Installed
  * 10.0.12.2, via eth1, weight 1

4 packets transmitted, 4 packets received, 0% packet loss
```

I sent those probes from `10.255.0.1` after inspecting the alternate route. They show reachability at that point. Measuring loss at the moment of failure would require continuous probes spanning the change.

![Grafana shows a break in R1 and R3 health, a continuous green R2 row and all routers healthy at the end.](assets/ospf-failover.png)

The R1 and R3 neighbor traces overlap. The health timeline separates each router. The apparent width of the red interval reflects when Prometheus observed state, while the shell timestamps establish the 90-second duration.

## A different way to get the same route

In a separate test, raising R1's cost on eth2 to 50 also sent traffic through R2. Both direct neighbors stayed Full. The general health check passed, but a fresh configuration comparison found the added line `ip ospf cost 50`. A path check confirmed the metric and next hop.

| Test | Route to R3 | What identified the change |
| --- | --- | --- |
| Link down | Via R2, cost 20 | Two missing adjacencies and two router alerts |
| Higher outbound cost | Via R2, cost 20 | R1 configuration difference and exact path check |
| Restored | Direct, cost 10 | Fresh backup comparison, path verification and health checks |

The [canary playbook](../playbooks/deploy_ospf_change.yml) tested both normal completion and simulated rejection. Both runs removed the override. The rejected run returned exit code 2 after verifying recovery. Treat that as a result of this Ansible run, not a universal rollback code.

## Reproduce the observations

Follow the [runbook](runbook.md). The standard failover script waits 45 seconds before sampling. To repeat the longer monitoring test, use the following **instead of** that script, with monitoring already running. Confirm the topology and interface mapping in the runbook first. Run only on this isolated lab.

```bash
(
  set -euo pipefail
  exec 9>reports/failover.lock
  flock -n 9
  python -m src.network_assurance
  python -m src.verify_change clab-routeguard-r1 eth2 10.255.0.3/32 default 10 10.0.13.2
  test "$(sudo -n docker inspect -f '{{index .Config.Labels "containerlab"}}' clab-routeguard-r1)" = routeguard
  trap 'sudo -n docker exec -u 0 clab-routeguard-r1 ip link set dev eth2 up' EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  trap 'exit 129' HUP
  sudo -n docker exec -u 0 clab-routeguard-r1 ip link set dev eth2 down
  sleep 90
)
```

In a second terminal after the route has changed, capture the route and four probes. Check the alerts again near the end of the hold.

```bash
sudo -n docker exec clab-routeguard-r1 vtysh -c 'show ip route 10.255.0.3/32'
sudo -n docker exec clab-routeguard-r1 ping -c 4 -I 10.255.0.1 10.255.0.3
curl -fsS http://127.0.0.1:9090/api/v1/alerts
```

After the hold, confirm that R1 eth2 is up. Repeat the direct path check and assurance after convergence, then check that the alerts clear. If cleanup was interrupted, use [manual recovery](runbook.md#5-exercise-failover-and-recover).
