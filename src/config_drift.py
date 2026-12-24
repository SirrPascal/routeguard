import json
from difflib import unified_diff
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]

BASELINE_DIR = ROOT / "reports" / "baseline"
CURRENT_DIR = ROOT / "reports" / "backups"
REPORT_PATH = ROOT / "reports" / "drift-report.json"

ROUTERS = ("R1", "R2", "R3")


def normalize_config(config: str) -> list[str]:
    """Remove known non-configuration output."""

    ignored_lines = {
        "Building configuration...",
        "Current configuration:",
    }

    return [
        line.rstrip()
        for line in config.splitlines()
        if line.strip() and line.strip() not in ignored_lines
    ]


def compare_configs(baseline: str, current: str) -> list[str]:
    """Compare approved and current configurations."""

    return list(
        unified_diff(
            normalize_config(baseline),
            normalize_config(current),
            fromfile="baseline",
            tofile="current",
            lineterm="",
        )
    )


def check_router(
    hostname: str,
    baseline_dir: Path,
    current_dir: Path,
) -> dict:
    """Check one router for configuration drift."""

    baseline_file = baseline_dir / f"{hostname}.conf"
    current_file = current_dir / f"{hostname}.conf"

    try:
        baseline = baseline_file.read_text(encoding="utf-8")
        current = current_file.read_text(encoding="utf-8")

        if not normalize_config(baseline) or not normalize_config(current):
            raise ValueError("Empty configuration")

    except (OSError, ValueError) as error:
        return {
            "status": "ERROR",
            "error": str(error),
            "diff": [],
        }

    differences = compare_configs(baseline, current)

    return {
        "status": "DRIFT" if differences else "COMPLIANT",
        "diff": differences,
    }


def main() -> int:
    report = {}

    for hostname in ROUTERS:
        result = check_router(
            hostname,
            BASELINE_DIR,
            CURRENT_DIR,
        )

        report[hostname] = result

        print(f"[{result['status']}] {hostname}")

        if result["status"] == "ERROR":
            print(result["error"])

        for line in result["diff"]:
            print(line)

    # Diffs may contain sensitive configuration. Publish a complete, owner-only file.
    try:
        REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=REPORT_PATH.parent) as directory:
            temporary = Path(directory) / REPORT_PATH.name
            temporary.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            temporary.chmod(0o600)
            temporary.replace(REPORT_PATH)
    except OSError as error:
        print(f"Could not save report: {error}")
        return 2

    print(f"\nReport saved to: {REPORT_PATH}")

    statuses = {result["status"] for result in report.values()}

    if "ERROR" in statuses:
        return 2

    if "DRIFT" in statuses:
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
