"""Reproduce the reconciled gate in the original isolated feature checkout."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = Path(__file__).resolve().parent
BASE = "dcabf06dcc19a66d95650dc2504ddc45643343b6"
OVERLAY = [
    "benchmarks/routing/quality_gate.py",
    "tests/routing/test_quality_gate_scope.py",
    "docs/routing/FIX_LOG.md",
    "docs/reports/AI_Declaration.md",
]


def main():
    head = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    protected = [
        "src/smartroute/routing",
        "benchmarks/routing/truth_params.yaml",
        "tests/routing/golden",
    ]
    subprocess.run(
        ["git", "diff", "--exit-code", BASE, head, "--", *protected],
        cwd=ROOT,
        check=True,
    )
    cache = ROOT / ".cache/lab04"
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="r2-gate-", dir=cache) as temporary:
        checkout = Path(temporary) / "checkout"
        subprocess.run(
            ["git", "worktree", "add", "--detach", str(checkout), BASE],
            cwd=ROOT,
            check=True,
        )
        try:
            subprocess.run(
                [
                    "git",
                    "restore",
                    "--source=" + head,
                    "--staged",
                    "--worktree",
                    "--",
                    *OVERLAY,
                ],
                cwd=checkout,
                check=True,
            )
            hashes = {}
            for name in OVERLAY:
                committed = subprocess.check_output(
                    ["git", "show", head + ":" + name], cwd=ROOT
                )
                assert (checkout / name).read_bytes() == committed
                hashes[name] = hashlib.sha256(committed).hexdigest()
            command = [
                sys.executable,
                "benchmarks/routing/quality_gate.py",
                "--label",
                "lab04_final_r2",
            ]
            started = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(
                timespec="seconds"
            )
            env = {**os.environ, "PYTHONPATH": str(checkout / "src")}
            with (EVIDENCE / "final_routing_gate_runner.txt").open("w") as output:
                result = subprocess.run(
                    command,
                    cwd=checkout,
                    env=env,
                    stdout=output,
                    stderr=subprocess.STDOUT,
                )
                output.write(f"\nGATE_EXIT={result.returncode}\n")
            shutil.copyfile(
                checkout / "docs/routing/evidence/lab04_final_r2_gate.txt",
                EVIDENCE / "final_routing_gate.txt",
            )
            shutil.copyfile(
                checkout / "docs/routing/evidence/coverage.json",
                EVIDENCE / "final_coverage.json",
            )
            metadata = {
                "started_at": started,
                "completed_at": datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(
                    timespec="seconds"
                ),
                "feature_base": BASE,
                "overlay_commit": head,
                "overlay_sha256": hashes,
                "command": command,
                "pythonpath": "isolated checkout/src",
                "routing_tree": subprocess.check_output(
                    ["git", "rev-parse", head + ":src/smartroute/routing"],
                    cwd=ROOT,
                    text=True,
                ).strip(),
                "protected_paths_match_base": protected,
                "gate_exit": result.returncode,
                "gate_log_sha256": hashlib.sha256(
                    (EVIDENCE / "final_routing_gate.txt").read_bytes()
                ).hexdigest(),
                "coverage_sha256": hashlib.sha256(
                    (EVIDENCE / "final_coverage.json").read_bytes()
                ).hexdigest(),
            }
            (EVIDENCE / "r2_gate_provenance.json").write_text(
                json.dumps(metadata, indent=2) + "\n"
            )
            print((EVIDENCE / "final_routing_gate_runner.txt").read_text())
            return result.returncode
        finally:
            subprocess.run(
                ["git", "worktree", "remove", "--force", str(checkout)],
                cwd=ROOT,
                check=True,
            )


if __name__ == "__main__":
    raise SystemExit(main())
