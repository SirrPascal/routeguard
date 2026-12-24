# RouteGuard

RouteGuard validates a JSON inventory and generates FRRouting (FRR) configurations for a three-router OSPF lab. The generator writes files locally. A separate Containerlab command deploys them to three virtual routers.

## Project status

Active development · Phase 2, Lesson 4

## Implemented features

- Read devices from [inventory/devices.json](inventory/devices.json).
- Reject empty, whitespace-only and duplicate hostnames.
- Check IPv4 loopback addresses, require a /32 prefix and reject duplicate addresses.
- Print the hostname, platform, role and loopback for each valid device.
- Render one FRR configuration per router using the [Jinja2 template](templates/frr.conf.j2).
- Validate data interface names, /30 host addresses and per-router uniqueness of interface names and IP addresses.
- Generate OSPF area 0 configurations with passive loopbacks, loopback-derived router IDs and point-to-point links.
- Run six inventory tests and five configuration generation tests with pytest. Check code quality with Ruff.
- Run three FRR routers on a triangle of virtual Ethernet links with Containerlab.
- Collect version, interface, OSPF neighbor and route information with [the lab inspection script](scripts/check_lab.sh).

## Installation

Run these commands from the repository root on Linux or macOS. The project has been tested with Python 3.12.3.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

In a new terminal, run `source .venv/bin/activate` again. In VS Code, select `.venv/bin/python` as the Python interpreter.

## Validating the inventory

The first device in the sample inventory shows the fields used for validation and configuration generation.

```json
{
  "hostname": "R1",
  "platform": "frr",
  "role": "core",
  "loopback": "10.255.0.1/32",
  "interfaces": [
    {"name": "eth1", "address": "10.0.12.1/30"},
    {"name": "eth2", "address": "10.0.13.1/30"}
  ]
}
```

```bash
python src/validate_inventory.py
```

A successful run ends with `Validated 3 devices.` for the sample inventory. Validation stops at the first error. Earlier pass messages apply only to the devices already checked.

## Generating configurations

Run from the repository root with the virtual environment active.

```bash
python -m src.generate_configs
cat reports/configs/R1.conf
```

The generator validates the inventory and renders every device before writing files. If a device fails validation, existing files remain unchanged. A successful run replaces the matching files under `reports/configs/`, which Git ignores.

| Router | Loopback | eth1 | eth2 |
| --- | --- | --- | --- |
| R1 | 10.255.0.1/32 | 10.0.12.1/30 | 10.0.13.1/30 |
| R2 | 10.255.0.2/32 | 10.0.12.2/30 | 10.0.23.1/30 |
| R3 | 10.255.0.3/32 | 10.0.13.2/30 | 10.0.23.2/30 |

This lab uses `eth1` and higher for data links. Each /30 address must be a usable host address. Duplicate interface addresses are checked within each router. The generator does not yet check address conflicts across routers or validate both ends of a link.

## Running the virtual network

The lab was verified on Ubuntu 24.04 ARM64 with Docker Engine 29.1.3, Containerlab 0.83.0 and FRR 10.7.1. Use a Linux lab host with Docker running and [Containerlab installed](https://containerlab.dev/install/). The following commands use sudo for Docker and Containerlab.

Before first deployment, check that `172.31.252.0/24` is free in the VM routing table and Docker networks. The [topology](routeguard.clab.yml) uses this subnet for management on eth0 with external access disabled. OSPF runs on the three data links and advertises the passive loopbacks.

```bash
ip route
sudo docker network ls
sudo docker pull --platform linux/arm64 quay.io/frrouting/frr:10.7.1
python -m src.generate_configs
sudo containerlab deploy -t routeguard.clab.yml
```

For an existing deployment, start here. The script collects evidence from each router without changing configuration.

```bash
sudo containerlab inspect -t routeguard.clab.yml
./scripts/check_lab.sh | tee reports/network-inspection.txt
```

Wait for two Full neighbors per router and two remote /32 routes marked `O>*` before testing. Each ping uses the source loopback so the return route is exercised.

```bash
sudo docker exec clab-routeguard-r1 ping -c 4 -I 10.255.0.1 10.255.0.2
sudo docker exec clab-routeguard-r1 ping -c 4 -I 10.255.0.1 10.255.0.3
sudo docker exec clab-routeguard-r2 ping -c 4 -I 10.255.0.2 10.255.0.3
```

During commissioning, all three adjacencies reached Full. After convergence, each of the six directed loopback tests received four replies. Git ignores generated configurations, reports and the Containerlab runtime directory.

## Running tests

```bash
python -m pytest -v
```

## Code quality

```bash
ruff check .
ruff format --check .
```

## Planned features

- Check inter-router address uniqueness and verify both ends of each link.
- Automate OSPF health checks with Python and structured router output.
- Deploy configurations with Ansible and check for drift before and after changes.
- Add a REST API, dashboard and CI/CD pipeline.

## Author

Pascal Gathungu
