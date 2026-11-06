"""Strict sequential quality gate; captures every command, including failures."""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path


def paths_outside_scope(changed: list[str]) -> list[str]:
    """Return paths rejected by the historical routing-increment scope policy."""
    allowed = (
        "src/smartroute/routing/",
        "tests/routing/",
        "benchmarks/routing/",
        "docs/routing/",
        "data/graphs/",
    )
    allowed_files = (
        "requirements.txt",
        "pyproject.toml",
        "data/elevation/FABDEM_license.txt",  # FABDEM increment 08338a9/dcabf06 (3 Nov 2026)
        "data/elevation/FABDEM_readme.txt",  # FABDEM increment 08338a9/dcabf06 (3 Nov 2026)
        "data/elevation/binh_thanh_fabdem.meta.json",  # FABDEM increment 08338a9/dcabf06 (3 Nov 2026)
        "data/elevation/binh_thanh_fabdem.tif",  # FABDEM increment 08338a9/dcabf06 (3 Nov 2026)
        "docs/reports/AI_Declaration.md",  # append-only AI declaration
        "requirements-elevation-download.txt",  # FABDEM increment 08338a9/dcabf06 (3 Nov 2026)
    )
    return [p for p in changed if not p.startswith(allowed) and p not in allowed_files]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", required=True)
    args = parser.parse_args()
    output = Path("docs/routing/evidence") / f"{args.label}_gate.txt"
    env = {
        **os.environ,
        "PATH": str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"],
    }
    commands = [
        [
            "ruff",
            "check",
            "src/smartroute/routing",
            "tests/routing",
            "benchmarks/routing",
        ],
        [
            "ruff",
            "format",
            "--check",
            "src/smartroute/routing",
            "tests/routing",
            "benchmarks/routing",
        ],
        ["mypy", "src/smartroute/routing"],
        [
            "pytest",
            "-m",
            "not network",
            "--cov=smartroute.routing",
            "--cov-report=term-missing",
            "--cov-report=json:docs/routing/evidence/coverage.json",
            "--cov-fail-under=92",
            "-q",
        ],
        ["pytest", "-m", "perf", "-q"],
        [
            sys.executable,
            "-m",
            "smartroute.routing.cli",
            "--from",
            "10.8016,106.7110",
            "--to",
            "10.7950,106.7218",
            "--vehicle",
            "SCOOTER_AUTO",
            "--model",
            "V3",
        ],
        [sys.executable, "benchmarks/routing/run_benchmarks.py", "--seed", "42"],
        [
            "git",
            "diff",
            "--stat",
            "main...HEAD",
            "--",
            ".",
            ":!src/smartroute/routing",
            ":!tests/routing",
            ":!benchmarks/routing",
            ":!docs/routing",
            ":!data/graphs",
        ],
    ]
    failures = []
    started = time.perf_counter()
    with output.open("w") as log:
        for command in commands:
            print("$ " + " ".join(command), file=log, flush=True)
            result = subprocess.run(
                command, env=env, stdout=log, stderr=subprocess.STDOUT
            )
            print(f"EXIT={result.returncode}\n", file=log, flush=True)
            print(command[0], "PASS" if result.returncode == 0 else "FAIL", flush=True)
            if result.returncode:
                failures.append(command[0])
        data = json.loads(Path("docs/routing/evidence/coverage.json").read_text())
        for name in ("search", "costs", "verify"):
            percent = data["files"][f"src/smartroute/routing/{name}.py"]["summary"][
                "percent_covered"
            ]
            print(f"{name}.py: {percent:.4f}% (required >=95%)", file=log)
            if percent < 95:
                failures.append(name + " coverage")
        # main predates teammate work already present at baseline; audit this run separately.
        changed = subprocess.check_output(
            ["git", "diff", "--name-only", "2c06742", "--"], text=True
        ).splitlines()
        outside = paths_outside_scope(changed)
        if outside:
            failures.append("scope: " + str(outside))
        print(f"Actual run scope outside allowed paths: {outside}", file=log)
        print(
            f"{'FAIL ' + str(failures) if failures else 'PASS'}; elapsed_s={time.perf_counter() - started:.2f}",
            file=log,
        )
    sys.exit(bool(failures))


if __name__ == "__main__":
    main()
