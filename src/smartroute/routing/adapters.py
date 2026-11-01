"""Optional explicit integration bridges; no teammate code is modified.

No real interface existed at reconnaissance. The defaults are opt-in bridge
module names, NOT claims that these are teammates' existing implementations.
A teammate may supply a bridge with these exports or pass explicit bindings.
Missing bridge modules fall back; an installed module's broken import propagates.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from importlib import import_module

from .stubs import ReferenceSignalDelay
from .types import CostFunction, HazardOverlay, Vehicle


@dataclass(frozen=True)
class Integrations:
    """Normalized bindings: costs/signals in seconds, clearances in metres."""

    weff: CostFunction | None = None
    signal: Callable[[float, float, float], float] = ReferenceSignalDelay()
    overlay: HazardOverlay | None = None
    clearance: Mapping[str, float] | None = None
    label: str = "reference"


def load_integrations(modules: Mapping[str, str] | None = None) -> Integrations:
    """Load optional documented bridges; return deterministic references if absent."""
    paths = modules or {
        key: f"smartroute_integrations.{key}"
        for key in ("weff", "signal", "overlay", "clearance")
    }
    loaded = {}
    for key, path in paths.items():
        try:
            loaded[key] = import_module(path)
        except ModuleNotFoundError as error:
            if error.name not in (path, path.split(".")[0]):
                raise
    exports = {
        "weff": "W_eff",
        "signal": "signal_delay",
        "overlay": "overlay",
        "clearance": "H_SAFE",
    }
    for key, module in loaded.items():
        if key not in exports or not hasattr(module, exports[key]):
            raise ValueError(f"Integration bridge {key} is missing its required export")
    clearance = getattr(loaded.get("clearance"), "H_SAFE", None)
    if clearance is not None:
        # The four agreed thresholds are an integration contract, not tunable silently.
        if any(clearance[v.value] != v.h_safe for v in Vehicle):
            raise ValueError("Teammate clearance table disagrees with agreed profiles")
    labels = [
        f"{k}={owner}"
        for k, owner in (
            ("weff", "dung"),
            ("signal", "toan"),
            ("overlay", "phuc"),
            ("clearance", "duy"),
        )
        if k in loaded
    ]
    return Integrations(
        weff=getattr(loaded.get("weff"), "W_eff", None),
        signal=getattr(loaded.get("signal"), "signal_delay", ReferenceSignalDelay()),
        overlay=getattr(loaded.get("overlay"), "overlay", None),
        clearance=clearance,
        label=",".join(labels) if labels else "reference",
    )
