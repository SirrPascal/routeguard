from src.config_drift import check_router, compare_configs


def test_identical_configurations():
    config = "hostname R1\nrouter ospf\n"

    assert compare_configs(config, config) == []


def test_configuration_drift():
    baseline = "interface eth2\n ip ospf area 0\n"

    current = "interface eth2\n ip ospf area 0\n ip ospf cost 50\n"

    differences = compare_configs(baseline, current)

    assert "+ ip ospf cost 50" in differences


def test_ignore_non_configuration_output():
    baseline = "hostname R1\n"

    current = "Building configuration...\nCurrent configuration:\nhostname R1\n"

    assert compare_configs(baseline, current) == []


def test_missing_configuration(tmp_path):
    result = check_router("R1", tmp_path, tmp_path)

    assert result["status"] == "ERROR"


def test_compliant_router(tmp_path):
    baseline_dir = tmp_path / "baseline"
    current_dir = tmp_path / "current"

    baseline_dir.mkdir()
    current_dir.mkdir()

    config = "hostname R1\n"

    (baseline_dir / "R1.conf").write_text(config)
    (current_dir / "R1.conf").write_text(config)

    result = check_router("R1", baseline_dir, current_dir)

    assert result["status"] == "COMPLIANT"
    assert result["diff"] == []


def test_removed_configuration_line():
    baseline = "interface eth2\n ip ospf area 0\n ip ospf cost 50\n"
    current = "interface eth2\n ip ospf area 0\n"

    differences = compare_configs(baseline, current)

    assert "- ip ospf cost 50" in differences


def test_empty_configuration(tmp_path):
    baseline_dir = tmp_path / "baseline"
    baseline_dir.mkdir()
    (baseline_dir / "R1.conf").write_text("hostname R1\n")
    (tmp_path / "R1.conf").write_text(
        "Building configuration...\nCurrent configuration:\n \n"
    )

    result = check_router("R1", baseline_dir, tmp_path)

    assert result == {"status": "ERROR", "error": "Empty configuration", "diff": []}
