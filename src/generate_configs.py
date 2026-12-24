import ipaddress
import re
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from src.validate_inventory import load_inventory, validate_inventory

PROJECT_ROOT = Path(__file__).resolve().parents[1]

TEMPLATE_DIR = PROJECT_ROOT / "templates"
OUTPUT_DIR = PROJECT_ROOT / "reports" / "configs"


def render_config(device):
    hostname = device["hostname"]

    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,62}", hostname):
        raise ValueError(f"Invalid hostname: {hostname}")

    if device["platform"] != "frr":
        raise ValueError("Unsupported network platform")

    loopback = ipaddress.IPv4Interface(device["loopback"])

    if loopback.network.prefixlen != 32:
        raise ValueError("Invalid loopback prefix")

    interface_names = set()
    interface_addresses = set()

    for interface in device["interfaces"]:
        name = interface["name"]
        address = ipaddress.IPv4Interface(interface["address"])

        if not re.fullmatch(r"eth[1-9][0-9]*", name):
            raise ValueError(f"Invalid interface: {name}")

        if name in interface_names:
            raise ValueError(f"Duplicate interface: {name}")

        if address.network.prefixlen != 30:
            raise ValueError(f"Invalid link prefix: {address}")

        if address.ip not in address.network.hosts():
            raise ValueError(f"Invalid host address: {address}")

        if address.ip in interface_addresses:
            raise ValueError("Duplicate interface IP address")

        interface_names.add(name)
        interface_addresses.add(address.ip)

    environment = Environment(
        loader=FileSystemLoader(TEMPLATE_DIR),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
        autoescape=False,
    )

    template = environment.get_template("frr.conf.j2")

    return template.render(
        hostname=hostname,
        loopback=str(loopback),
        router_id=str(loopback.ip),
        interfaces=device["interfaces"],
    )


def main():
    inventory = load_inventory()
    devices = inventory["devices"]

    validate_inventory(devices)

    configurations = {device["hostname"]: render_config(device) for device in devices}

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    for hostname, configuration in configurations.items():
        output_file = OUTPUT_DIR / f"{hostname}.conf"

        output_file.write_text(configuration, encoding="utf-8")

        print(f"[GENERATED] {output_file.name}")

    print(f"\nGenerated {len(configurations)} configurations.")


if __name__ == "__main__":
    main()
