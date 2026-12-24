# RouteGuard

[![RouteGuard CI](https://github.com/SirrPascal/routeguard/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/SirrPascal/routeguard/actions/workflows/ci.yml)

**What can a successful ping hide?** I took the direct link between two routers down for 90 seconds. All four probes I sent during the outage reached the destination through a third router. Meanwhile, Prometheus raised two alerts because the network had lost a redundant path.

RouteGuard is my three-router OSPF lab for testing how network changes affect forwarding. Python compares live FRRouting (FRR) state with the inventory. Ansible captures configurations and tests a reversible change. Prometheus and Grafana show when the network loses and regains redundancy.

[Run the lab](docs/runbook.md) · [Review the experiment](docs/failover.md) · [Inspect the dashboard JSON](monitoring/grafana/dashboards/network-operations.json)

## The two paths from R1 to R3

```mermaid
flowchart LR
    R1(("R1<br/>10.255.0.1")) ---|"10.0.12.0/30"| R2(("R2<br/>10.255.0.2"))
    R2 ---|"10.0.23.0/30"| R3(("R3<br/>10.255.0.3"))
    R1 ---|"10.0.13.0/30 · test link"| R3
```

Each link has a normal cost of 10 in area 0. R1 normally reaches R3's loopback directly. When R1's `eth2` goes down, OSPF selects the path through R2 at cost 20.

| Observation | Before | Link down | Recovered |
| --- | --- | --- | --- |
| Full neighbors on R1 / R2 / R3 | 2 / 2 / 2 | 1 / 2 / 1 | 2 / 2 / 2 |
| R1 next hop to `10.255.0.3/32` | `10.0.13.2` | `10.0.12.2` | `10.0.13.2` |
| OSPF path cost | 10 | 20 | 10 |
| Healthy routers | 3 of 3 | 1 of 3 | 3 of 3 |
| Firing router alerts | None | R1 and R3 | None |

![Grafana history during the link test. R1 and R3 turn red while R2 stays green. All three recover by the end of the window.](docs/assets/ospf-failover.png)

*Grafana, 24 December 2026, 16:46:20–16:50:00 UTC. The top row shows the final sample. The timeline shows the outage. The four pings sampled the alternate path after OSPF had switched routes. They cannot establish packet loss during convergence.*

## How the lab works

```mermaid
flowchart TB
    I["JSON inventory"] --> G["Python validation and Jinja2"]
    G --> C["Containerlab topology and FRR configs"]
    C --> F["Three FRR routers"]
    I --> A["Python assurance"]
    F -->|"OSPF JSON"| A
    F -->|"Running configs"| B["Ansible backups"]
    B --> D["Drift comparison"]
    S["Reviewed baseline"] --> D
    F -->|"OSPF JSON"| E["Python exporter · 9108"]
    E -->|"15 s scrape"| P["Prometheus · 9090"]
    P --> L["Four alert rules"]
    P --> V["Grafana · 3000"]
```

GitHub Actions runs [offline checks](.github/workflows/ci.yml) on pull requests into `main` and pushes to `main`. The live lab runs on a Linux host. Changes require an operator to start the playbook there.

<details>
<summary>Text view and reusable diagrams</summary>

```text
Normal       R1 --------- R3     cost 10
Alternate    R1 --- R2 --- R3    cost 20

Inventory -> Python + Jinja2 -> Containerlab -> FRR
FRR -> Python assurance -> health report
FRR -> Ansible backups + approved baseline -> drift report
FRR -> Python exporter -> Prometheus -> Grafana and alerts
```

[Path comparison (SVG)](docs/assets/ospf-paths.svg) · [System architecture (SVG)](docs/assets/architecture.svg)

</details>

## Try the offline checks

Use Python 3.12 from a checkout of this branch. These checks work without a running router, Docker or elevated privileges. The tested host was Ubuntu 24.04 ARM64.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
ruff check .
ruff format --check .
python -m pytest -q
python -m src.validate_inventory
python -m src.generate_configs
ansible-inventory -i inventory/ansible.yml --graph
ansible-playbook -i inventory/ansible.yml playbooks/backup_configs.yml --syntax-check
ansible-playbook -i inventory/ansible.yml playbooks/deploy_ospf_change.yml --syntax-check
```

The monitoring branch passed **40 tests**. Generation writes three startup files under `reports/configs/`. In a separate CI exercise, [GitHub rejected a duplicate loopback](https://github.com/SirrPascal/routeguard/actions/runs/51628548724) and [accepted the correction](https://github.com/SirrPascal/routeguard/actions/runs/51628640447). The duplicate stayed on a test branch.

## Verify a running lab

After [deploying the topology and reviewing the baseline](docs/runbook.md), run these commands from the repository root with the virtual environment active. The backup must succeed before the drift comparison reads the files.

```bash
sudo -n docker ps
python -m src.network_assurance
ansible-playbook -i inventory/ansible.yml playbooks/backup_configs.yml && \
  python -m src.config_drift
```

| Question | Check | Evidence |
| --- | --- | --- |
| Are both expected neighbors Full and remote loopbacks forwarding? | [Network assurance](src/network_assurance.py) | `reports/network-health.json` |
| Does the running configuration match the reviewed snapshot? | [Drift detection](src/config_drift.py) | `reports/drift-report.json` |
| Did R1 select exactly the intended next hop and metric? | [Path verification](src/verify_change.py) | Command exit status and output |
| Can a packet reach R3 from R1's loopback? | [Failover exercise](scripts/test_failover.sh) | Ping replies and three health snapshots |

## A change that keeps every neighbor up

The [Ansible canary](playbooks/deploy_ospf_change.yml) temporarily raises R1's outbound cost on `eth2` to 50. The direct link stays up, but the route through R2 costs only 20. The playbook checks the exact route because all three routers can still pass general assurance.

```mermaid
flowchart TD
    A["Back up all routers"] --> B{"Baseline, health and direct path pass?"}
    B -->|No| C["Stop before changing R1"]
    B -->|Yes| D["Set R1 eth2 cost to 50"]
    D --> E{"Path via R2 and network checks pass?"}
    E -->|Yes| F["Restore default cost"]
    E -->|Failure or simulated rejection| H["Record the failed check"]
    H --> F
    F --> G["Verify direct path and health"]
    G --> I["Report success or rejection"]
```

Both the successful and deliberately rejected runs restored the direct path. A forced interruption can prevent cleanup. The [runbook](docs/runbook.md) includes manual recovery steps.

## Scope

The lab assumes a full mesh of three FRR routers. The exporter and drift checker use fixed router lists. Configuration comparison is text-based. The exporter runs as a separate process, and Prometheus evaluates alerts locally without sending notifications. Generated reports, baseline files and the Grafana password stay outside Git.

**Pascal Gathungu** · [SirrPascal](https://github.com/SirrPascal)
