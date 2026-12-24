import pytest

from src.validate_inventory import validate_inventory


def test_valid_inventory():
    devices = [
        {
            "hostname": "R1",
            "platform": "frr",
            "role": "core",
            "loopback": "10.255.0.1/32",
        }
    ]

    validate_inventory(devices)


def test_duplicate_hostname():
    devices = [
        {
            "hostname": "R1",
            "platform": "frr",
            "role": "core",
            "loopback": "10.255.0.1/32",
        },
        {
            "hostname": "R1",
            "platform": "frr",
            "role": "distribution",
            "loopback": "10.255.0.2/32",
        },
    ]

    with pytest.raises(ValueError, match="Duplicate hostname"):
        validate_inventory(devices)


def test_duplicate_ip():
    devices = [
        {
            "hostname": "R1",
            "platform": "frr",
            "role": "core",
            "loopback": "10.255.0.1/32",
        },
        {
            "hostname": "R2",
            "platform": "frr",
            "role": "distribution",
            "loopback": "10.255.0.1/32",
        },
    ]

    with pytest.raises(ValueError, match="Duplicate IP address"):
        validate_inventory(devices)


def test_invalid_prefix():
    devices = [
        {
            "hostname": "R1",
            "platform": "frr",
            "role": "core",
            "loopback": "10.255.0.1/24",
        }
    ]

    with pytest.raises(ValueError, match="Invalid loopback prefix"):
        validate_inventory(devices)


def test_invalid_ip_address():
    devices = [
        {
            "hostname": "R1",
            "platform": "frr",
            "role": "core",
            "loopback": "999.255.0.1/32",
        }
    ]

    with pytest.raises(ValueError):
        validate_inventory(devices)


def test_empty_hostname():
    devices = [
        {
            "hostname": "",
            "platform": "frr",
            "role": "core",
            "loopback": "10.255.0.1/32",
        }
    ]

    with pytest.raises(ValueError, match="Hostname cannot be empty"):
        validate_inventory(devices)
