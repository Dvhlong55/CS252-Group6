"""The integrated root and both modular UIs must qualify partial flood data."""
import subprocess
from pathlib import Path


def test_shipped_route_cards_and_map_view():
    probe = Path(__file__).resolve().parents[1] / "routing" / "citywide_web_probe.cjs"
    subprocess.run(["node", str(probe)], check=True)
