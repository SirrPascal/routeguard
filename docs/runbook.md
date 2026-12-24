# RouteGuard lab runbook

[Project overview](../README.md) · [Failure evidence](failover.md)

Run commands from the repository root on an isolated Linux lab host. The tested stack used Ubuntu 24.04 ARM64, Python 3.12, Docker Engine 29.1.3 with Compose v2, Containerlab 0.83.0 and FRR 10.7.1. Install the [Python dependencies and run the offline checks](../README.md#try-the-offline-checks) first. Use a fresh shell with `source .venv/bin/activate` for each terminal.

## 1. Start the lab

The [topology](../routeguard.clab.yml) reserves `172.31.252.0/24` for management with external access disabled. Check for overlaps and existing containers before deploying. Ansible uses local Python modules and privilege escalation for Docker. The Python collectors use `sudo -n`, so the account must already be able to run the Docker commands noninteractively. If authorization fails, resolve it before testing.

```bash
sudo -v
sudo -n docker ps
sudo -n docker network ls
ip route
sudo -n docker compose version
sudo -n containerlab version
python -m src.generate_configs
sudo -n docker pull quay.io/frrouting/frr:10.7.1
sudo -n containerlab deploy -t routeguard.clab.yml
sudo -n containerlab inspect -t routeguard.clab.yml
python -m src.network_assurance
```

Skip deployment if this lab already exists. Wait for OSPF to converge before treating a startup failure as a fault. Each router should have two Full neighbors and two remote loopback routes. The exporter also counts other forwarding OSPF prefixes, so its normal prefix count here is three.

| Router | Loopback | eth1 | eth2 |
| --- | --- | --- | --- |
| R1 | 10.255.0.1/32 | 10.0.12.1/30 | 10.0.13.1/30 |
| R2 | 10.255.0.2/32 | 10.0.12.2/30 | 10.0.23.1/30 |
| R3 | 10.255.0.3/32 | 10.0.13.2/30 | 10.0.23.2/30 |

The [JSON inventory](../inventory/devices.json) drives configuration generation and assurance. The [Ansible inventory](../inventory/ansible.yml) maps names to local containers. If a router changes, check both inventories, the topology, the exporter and the drift checker.

## 2. Establish the baseline once

```bash
umask 077
python -m src.network_assurance &&
  ansible-playbook -i inventory/ansible.yml playbooks/backup_configs.yml
```

Stop on any failed check. Review the three files in `reports/backups/` privately. Compare addresses, point-to-point links, passive loopbacks, router IDs and OSPF area 0 with the inventory and [template](../templates/frr.conf.j2). Confirm that R1 eth2 has no explicit cost. Only after review, create the baseline once.

```bash
mkdir -m 700 reports/baseline &&
  cp reports/backups/{R1,R2,R3}.conf reports/baseline/
python -m src.config_drift
```

If the directory exists, keep it and investigate differences. Never refresh an approved baseline as part of routine backup collection. Repeating the playbook without changing any configuration should yield `changed=0` for every router. A drift report describes the most recent successful backup. Collect again before drawing conclusions about current state.

| Command | 0 | 1 | 2 |
| --- | --- | --- | --- |
| `python -m src.network_assurance` | Healthy | Failed check or collection problem | No separate code defined |
| `python -m src.config_drift` | Compliant | Drift | Input or report error |
| `python -m src.verify_change …` | Expected cost and path | Mismatch | Invalid arguments or collection error |

## 3. Test a reversible change

Use one experiment at a time. Start with a compliant, healthy lab. Check [the plan](../inventory/change_plan.yml) against the interface table. These commands change only the running configuration.

```bash
python -m src.verify_change clab-routeguard-r1 eth2 10.255.0.3/32 default 10 10.0.13.2
ansible-playbook -i inventory/ansible.yml playbooks/deploy_ospf_change.yml
```

After a successful run, test rejection separately.

```bash
ansible-playbook -i inventory/ansible.yml playbooks/deploy_ospf_change.yml -e simulate_failure=true
```

Expect a nonzero exit. Confirm that the simulated check caused the rejection and both restoration checks passed. An unrelated failure is not evidence of rollback. The playbook always attempts to remove the override once the change block starts. If interrupted, inspect R1 and restore the default **only if the approved baseline shows no explicit cost**.

```bash
sudo -n docker exec clab-routeguard-r1 vtysh -c 'show running-config' |
  sed -n '/^interface eth2$/,/^!$/p'
# Recovery only, after checking the baseline
sudo -n docker exec clab-routeguard-r1 vtysh -c 'configure terminal' \
  -c 'interface eth2' -c 'no ip ospf cost'
```

After either run, verify the path, fresh compliance and health independently.

```bash
python -m src.verify_change clab-routeguard-r1 eth2 10.255.0.3/32 default 10 10.0.13.2
ansible-playbook -i inventory/ansible.yml playbooks/backup_configs.yml &&
  python -m src.config_drift
python -m src.network_assurance
```

## 4. Collect telemetry

Start the [exporter](../src/metrics_exporter.py) in its own terminal. Leave the process running. If port 9108 is already listening, check its metrics before starting another instance.

```bash
python -m src.metrics_exporter
```

In a second terminal, confirm successful collection for R1, R2 and R3. The following Bash block uses the image digests from the recorded ARM64 lab and creates an owner-only environment file on first setup. Keep the file private. Grafana uses this initial password when it creates its database.

```bash
curl -fsS http://127.0.0.1:9108/metrics
git check-ignore -v monitoring/.env
(
  set -euC
  umask 077
  if [ ! -e monitoring/.env ]; then
    password=$(openssl rand -hex 16)
    {
      echo 'PROMETHEUS_IMAGE=prom/prometheus@sha256:a6f2ddb4d32d78318cb4b13444db5bc15121785be19b74599ae1067a9a20761c'
      echo 'GRAFANA_IMAGE=grafana/grafana@sha256:5733544633c2af3000acf7cb689848aaa9a87f8562d15e3f27b3f0f1341263a7'
      printf 'GRAFANA_ADMIN_PASSWORD=%s\n' "$password"
    } > monitoring/.env
  fi
)
sudo -n docker compose --env-file monitoring/.env -f monitoring/compose.yml up -d
sudo -n docker compose --env-file monitoring/.env -f monitoring/compose.yml ps
```

Allow time for startup and the first scrape. Both services bind to the lab host's loopback address. The monitoring stack needs Linux host networking. Check the endpoints on the VM.

```bash
curl -fsS http://127.0.0.1:9090/-/ready
curl -fsS http://127.0.0.1:3000/api/health
curl -fsSG http://127.0.0.1:9090/api/v1/query --data-urlencode 'query=up{job="routeguard"}'
```

For remote access, forward ports 3000 and 9090 in VS Code or run this on your workstation after replacing `LAB_HOST` with the VM's SSH alias.

```bash
ssh -N -L 127.0.0.1:3000:127.0.0.1:3000 -L 127.0.0.1:9090:127.0.0.1:9090 LAB_HOST
```

Open [Grafana](http://127.0.0.1:3000/d/routeguard-noc) as `admin` using your private credential and [Prometheus alerts](http://127.0.0.1:9090/alerts). The [dashboard](../monitoring/grafana/dashboards/network-operations.json) and data source load from disk. Prometheus limits local history to 24 hours or 500 MB, whichever limit it reaches first.

| Signal | Interpretation |
| --- | --- |
| `up{job="routeguard"} == 0` | Prometheus cannot scrape the exporter. Check the process and port 9108. |
| `routeguard_collection_success == 0` | A router poll failed. Check Docker access and FRR. Unavailable measurements become NaN. |
| `time() - routeguard_last_poll_timestamp_seconds > 60` | The latest completed attempt is stale. Inspect the polling process. |
| `routeguard_router_healthy == 0` | Inspect neighbors and forwarding routes. Confirm which check failed using the assurance report. |

The exporter pauses ten seconds between collection rounds. Prometheus scrapes and evaluates every 15 seconds. The [router alert](../monitoring/alerts.yml) requires 20 seconds of continuous failure and the other rules require 30 seconds. Evaluation timing affects when a rule fires.

## 5. Exercise failover and recover

Only run this in the isolated three-router lab. The script checks the baseline, disables R1 eth2, waits 45 seconds before sampling, verifies the expected missing adjacencies and alternate route, pings R3 and restores the interface. It saves baseline, degraded and recovered snapshots in `reports/`.

```bash
./scripts/test_failover.sh
```

This short exercise can finish before an alert fires. The [recorded monitoring experiment](failover.md) held the link down for 90 seconds. If a forced termination bypasses cleanup, restore the lab interface and repeat the checks in section 3 after OSPF converges.

```bash
sudo -n docker exec -u 0 clab-routeguard-r1 ip link set dev eth2 up
python -m src.network_assurance
```

## 6. Stop a disposable lab

Stop the exporter with Ctrl+C in its terminal. Run the following only when finished with the lab. Compose keeps the monitoring volumes. Containerlab removes the three running routers. Keep any backups you need privately.

```bash
sudo -n docker compose --env-file monitoring/.env -f monitoring/compose.yml down
sudo -n containerlab destroy -t routeguard.clab.yml
```
