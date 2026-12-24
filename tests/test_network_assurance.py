from src.network_assurance import validate_router_state

EXPECTED_LOOPBACKS = ["10.255.0.2/32", "10.255.0.3/32"]


def sample_route():
    return {
        "protocol": "ospf",
        "selected": True,
        "installed": True,
        "nexthops": [
            {
                "active": True,
                "fib": True,
            }
        ],
    }


def sample_state():
    return {
        "neighbors": {
            "neighbors": {
                "10.255.0.2": [{"nbrState": "Full/-"}],
                "10.255.0.3": [{"nbrState": "Full/-"}],
            }
        },
        "routes": {
            "10.255.0.2/32": [sample_route()],
            "10.255.0.3/32": [sample_route()],
        },
    }


def test_healthy_network():
    assert validate_router_state(sample_state(), EXPECTED_LOOPBACKS) == []


def test_missing_neighbor():
    state = sample_state()
    del state["neighbors"]["neighbors"]["10.255.0.2"]

    assert validate_router_state(state, EXPECTED_LOOPBACKS) == [
        "Missing Full OSPF adjacency: 10.255.0.2"
    ]


def test_missing_route():
    state = sample_state()
    del state["routes"]["10.255.0.3/32"]

    assert validate_router_state(state, EXPECTED_LOOPBACKS) == [
        "Missing OSPF route: 10.255.0.3/32"
    ]


def test_non_full_neighbor():
    state = sample_state()
    state["neighbors"]["neighbors"]["10.255.0.2"][0]["nbrState"] = "Init/-"

    assert validate_router_state(state, EXPECTED_LOOPBACKS) == [
        "Missing Full OSPF adjacency: 10.255.0.2"
    ]


def test_unexpected_neighbor():
    state = sample_state()
    state["neighbors"]["neighbors"]["10.255.0.99"] = [{"nbrState": "Full/-"}]

    assert validate_router_state(state, EXPECTED_LOOPBACKS) == [
        "Unexpected OSPF neighbor: 10.255.0.99"
    ]


def test_route_not_installed():
    state = sample_state()
    state["routes"]["10.255.0.2/32"][0]["installed"] = False
    assert validate_router_state(state, EXPECTED_LOOPBACKS) == [
        "OSPF route not forwarding: 10.255.0.2/32"
    ]


def test_route_not_selected():
    state = sample_state()
    state["routes"]["10.255.0.2/32"][0]["selected"] = False
    assert validate_router_state(state, EXPECTED_LOOPBACKS) == [
        "OSPF route not forwarding: 10.255.0.2/32"
    ]


def test_nexthop_not_in_fib():
    state = sample_state()
    state["routes"]["10.255.0.2/32"][0]["nexthops"][0]["fib"] = False
    assert validate_router_state(state, EXPECTED_LOOPBACKS) == [
        "OSPF route not forwarding: 10.255.0.2/32"
    ]


def test_wrong_routing_protocol():
    state = sample_state()
    state["routes"]["10.255.0.2/32"][0]["protocol"] = "bgp"
    assert validate_router_state(state, EXPECTED_LOOPBACKS) == [
        "OSPF route not forwarding: 10.255.0.2/32"
    ]
