"""Recover OSM layer tags omitted from a frozen GraphML, keyed by its byte checksum."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

CONFIG_NAME = "configs/hcmc_underpass_layers.json"
CONFIG_PATH = Path(__file__).resolve().parents[3] / CONFIG_NAME


def layer_overrides(
    path: Path, graph_sha256: str | None = None
) -> dict[str, str | list[str]]:
    """Look up the exact graph digest in the versioned city underpass configuration."""
    if not CONFIG_PATH.is_file():
        return {}
    if graph_sha256 is None:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1 << 20), b""):
                digest.update(chunk)
        graph_sha256 = digest.hexdigest()
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return data["graphs"].get(graph_sha256, {}).get("edges", {})
    except (OSError, ValueError, KeyError, AttributeError, TypeError) as error:
        raise ValueError(f"Invalid underpass layer supplement {CONFIG_PATH}") from error
