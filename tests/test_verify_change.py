from src.verify_change import get_interface_cost, route_matches


def sample_routes():
    return {
        "10.255.0.3/32": [
            {
                "protocol": "ospf",
                "selected": True,
                "installed": True,
                "metric": 20,
                "nexthops": [
                    {
                        "ip": "10.0.12.2",
                        "active": True,
                        "fib": True,
                    }
                ],
            }
        ]
    }


def test_expected_route():
    assert route_matches(
        sample_routes(),
        "10.255.0.3/32",
        20,
        "10.0.12.2",
    )


def test_wrong_metric():
    assert not route_matches(
        sample_routes(),
        "10.255.0.3/32",
        50,
        "10.0.12.2",
    )


def test_wrong_next_hop():
    assert not route_matches(
        sample_routes(),
        "10.255.0.3/32",
        20,
        "10.0.13.2",
    )


def test_explicit_interface_cost():
    config = "interface eth2\n ip ospf cost 50\n!\n"

    assert get_interface_cost(config, "eth2") == 50


def test_default_interface_cost():
    config = "interface eth2\n ip ospf area 0\n!\n"

    assert get_interface_cost(config, "eth2") is None


def test_uninstalled_route():
    routes = sample_routes()
    routes["10.255.0.3/32"][0]["installed"] = False
    assert not route_matches(routes, "10.255.0.3/32", 20, "10.0.12.2")


def test_extra_forwarding_next_hop():
    routes = sample_routes()
    routes["10.255.0.3/32"][0]["nexthops"].append(
        {"ip": "10.0.13.2", "active": True, "fib": True}
    )
    assert not route_matches(routes, "10.255.0.3/32", 20, "10.0.12.2")
