import pytest

from src.generate_configs import render_config


def sample_device():
    return {
        "hostname": "R1",
        "platform": "frr",
        "role": "core",
        "loopback": "10.255.0.1/32",
        "interfaces": [
            {
                "name": "eth1",
                "address": "10.0.12.1/30",
            },
            {
                "name": "eth2",
                "address": "10.0.13.1/30",
            },
        ],
    }


def test_hostname_generation():
    configuration = render_config(sample_device())

    assert configuration.splitlines()[0] == "hostname R1"


def test_ospf_router_id():
    configuration = render_config(sample_device())

    assert "router ospf\n ospf router-id 10.255.0.1\n" in configuration


def test_interface_generation():
    configuration = render_config(sample_device())

    assert (
        "interface lo\n ip address 10.255.0.1/32\n ip ospf area 0.0.0.0\n ip ospf passive\n"
        in configuration
    )
    for name, address in [("eth1", "10.0.12.1/30"), ("eth2", "10.0.13.1/30")]:
        block = (
            f"interface {name}\n"
            f" ip address {address}\n"
            " ip ospf network point-to-point\n"
            " ip ospf area 0.0.0.0\n"
        )
        assert block in configuration


def test_invalid_interface_prefix():
    device = sample_device()
    device["interfaces"][0]["address"] = "10.0.12.1/24"

    with pytest.raises(ValueError, match="Invalid link prefix"):
        render_config(device)


def test_duplicate_interface_address():
    device = sample_device()
    device["interfaces"][1]["address"] = "10.0.12.1/30"

    with pytest.raises(ValueError, match="Duplicate interface IP address"):
        render_config(device)
