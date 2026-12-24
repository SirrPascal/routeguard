from src.metrics_exporter import summarize_state

EXPECTED = {"10.255.0.2/32", "10.255.0.3/32"}


def sample_neighbors():
    return {
        "neighbors": {
            "10.255.0.2": [{"nbrState": "Full/-"}],
            "10.255.0.3": [{"nbrState": "Full/-"}],
        }
    }


def sample_routes():
    return {
        prefix: [
            {
                "protocol": "ospf",
                "selected": True,
                "installed": True,
                "nexthops": [{"active": True, "fib": True}],
            }
        ]
        for prefix in EXPECTED
    }


def test_healthy_telemetry():
    result = summarize_state(
        sample_neighbors(),
        sample_routes(),
        EXPECTED,
    )

    assert result["healthy"] == 1
    assert result["full_neighbors"] == 2
    assert result["installed_prefixes"] == 2


def test_missing_neighbor():
    neighbors = sample_neighbors()
    neighbors["neighbors"].pop("10.255.0.3")

    result = summarize_state(
        neighbors,
        sample_routes(),
        EXPECTED,
    )

    assert result["healthy"] == 0
    assert result["full_neighbors"] == 1


def test_missing_route():
    routes = sample_routes()
    routes.pop("10.255.0.2/32")

    result = summarize_state(
        sample_neighbors(),
        routes,
        EXPECTED,
    )

    assert result["healthy"] == 0


def test_non_full_neighbor():
    neighbors = sample_neighbors()

    neighbors["neighbors"]["10.255.0.3"][0]["nbrState"] = "Init/-"

    result = summarize_state(
        neighbors,
        sample_routes(),
        EXPECTED,
    )

    assert result["healthy"] == 0


def test_unexpected_neighbor():
    neighbors = sample_neighbors()
    neighbors["neighbors"]["10.255.0.99"] = [{"nbrState": "Full/-"}]
    result = summarize_state(neighbors, sample_routes(), EXPECTED)
    assert result["healthy"] == 0
    assert result["full_neighbors"] == 3


def test_no_active_fib_next_hop():
    routes = sample_routes()
    routes["10.255.0.2/32"][0]["nexthops"] = [
        {"active": True, "fib": False},
        {"active": False, "fib": True},
    ]
    result = summarize_state(sample_neighbors(), routes, EXPECTED)
    assert result["healthy"] == 0
    assert result["installed_prefixes"] == 1
