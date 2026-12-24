# RouteGuard

RouteGuard validates a JSON inventory and generates FRRouting (FRR) configurations for a three-router OSPF lab. It writes files locally and leaves routers unchanged.

## Project status

Active development · Phase 1, Lesson 3

## Implemented features

- Read devices from [inventory/devices.json](inventory/devices.json).
- Reject empty, whitespace-only and duplicate hostnames.
- Check IPv4 loopback addresses, require a /32 prefix and reject duplicate addresses.
- Print the hostname, platform, role and loopback for each valid device.
- Render one FRR configuration per router using the [Jinja2 template](templates/frr.conf.j2).
- Validate data interface names, /30 host addresses and per-router uniqueness of interface names and IP addresses.
- Generate OSPF area 0 configurations with passive loopbacks, loopback-derived router IDs and point-to-point links.
- Run six inventory tests and five configuration generation tests with pytest. Check code quality with Ruff.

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

This lab uses `eth1` and higher for data links. Each /30 address must be a usable host address. Duplicate interface addresses are checked within each router. Cross-router link checks and live FRR validation are future work.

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
- Build a virtual routing lab and verify OSPF connectivity.
- Deploy configurations with Ansible and check for drift before and after changes.
- Add a REST API, dashboard and CI/CD pipeline.

## Author

Pascal Gathungu
