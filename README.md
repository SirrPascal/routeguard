# RouteGuard

RouteGuard checks a JSON network inventory before you generate or deploy router configurations. The current Python validator runs locally without connecting to routers.

## Project status

Active development · Phase 1, Lesson 2

## Implemented features

- Read devices from [inventory/devices.json](inventory/devices.json).
- Reject empty, whitespace-only and duplicate hostnames.
- Check IPv4 loopback addresses, require a /32 prefix and reject duplicate addresses.
- Print the hostname, platform, role and loopback for each valid device.
- Run six automated tests with pytest and check code quality with Ruff.

## Installation

Run these commands from the repository root on Linux or macOS. The project has been tested with Python 3.12.3.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

In a new terminal, run `source .venv/bin/activate` again. In VS Code, select `.venv/bin/python` as the Python interpreter.

## Running the application

Each entry in the `devices` array needs a hostname, platform, role and loopback. For example, the first device in the sample inventory is

```json
{
  "hostname": "R1",
  "platform": "frr",
  "role": "core",
  "loopback": "10.255.0.1/32"
}
```

```bash
python src/validate_inventory.py
```

A successful run ends with `Validated 3 devices.` for the sample inventory. Validation stops at the first error. Earlier pass messages apply only to the devices already checked.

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

- Generate FRR configurations from Jinja2 templates.
- Build a virtual routing lab and verify OSPF connectivity.
- Deploy configurations with Ansible and check for drift before and after changes.
- Add a REST API, dashboard and CI/CD pipeline.

## Author

Pascal Gathungu
