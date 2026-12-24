from src.network_assurance import validate_router_state

EXPECTED_LOOPBACKS = ["10.255.0.2/32", "10.255.0.3/32"]


def sample_state():
    return {
        "neighbors": {
            "neighbors": {
                "10.255.0.2": [{"nbrState": "Full/-"}],
                "10.255.0.3": [{"nbrState": "Full/-"}],
            }
        },
        "routes": {
            "10.255.0.2/32": [{"protocol": "ospf"}],
            "10.255.0.3/32": [{"protocol": "ospf"}],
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
