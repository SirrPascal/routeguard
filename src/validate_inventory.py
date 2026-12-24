import ipaddress
import json
from pathlib import Path


def load_inventory():
    inventory_path = Path(__file__).resolve().parents[1] / "inventory" / "devices.json"

    with inventory_path.open() as file:
        return json.load(file)


def validate_inventory(devices):
    hostnames = set()
    addresses = set()

    for device in devices:
        hostname = device["hostname"]
        if not hostname or not hostname.strip():
            raise ValueError("Hostname cannot be empty")

        platform = device["platform"]
        role = device["role"]

        if hostname in hostnames:
            raise ValueError(f"Duplicate hostname: {hostname}")

        address = ipaddress.IPv4Interface(device["loopback"])

        if address.network.prefixlen != 32:
            raise ValueError(f"Invalid loopback prefix: {address}")

        if address.ip in addresses:
            raise ValueError(f"Duplicate IP address: {address.ip}")

        hostnames.add(hostname)
        addresses.add(address.ip)

        print(f"[PASS] {hostname} | {platform} | {role} | {address}")

    print(f"\nValidated {len(devices)} devices.")


def main():
    inventory = load_inventory()
    validate_inventory(inventory["devices"])


if __name__ == "__main__":
    main()
