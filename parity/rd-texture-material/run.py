#!/usr/bin/env python3
"""Qualify continuously bound RenderingDevice material textures in Metal game windows."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_rd_matrix import qualify

FRAMES = {"empty.png", "bound.png", "cleared.png", "rebound.png"}


def trace(fixed, separate):
    result = str(fixed).lower()
    return [
        f"RD_LIVE_FRAME empty={result} bound={result} cleared={result} rebound={result}",
        f"RD_LIVE_STATE empty_read={result} zero=true stable_handle={result} source=true shape=true",
        "RD_LIVE_CLEAN caller_owned=true sources_freed=true fixture_freed=true",
        "RD_LIVE_RESULT passed=true",
    ]


def diagnostics(fixed, separate, errors):
    if fixed:
        return not errors
    expected = (
        "needs to have the same type as the uniform", 'Parameter "us" is null.',
        "Uniforms supplied for set",
    )
    return (all(any(expected[0] in line and f"expected: {kind}, actual: 2D" in line for line in errors)
                for kind in ("2DArray", "3D", "Cube", "CubeArray"))
            and all(any(clue in line for clue in expected) for line in errors))


def frame_identity(fixed, images):
    if not fixed:
        return True
    return (images["empty.png"] == images["cleared.png"]
            and len({images["empty.png"], images["bound.png"], images["rebound.png"]}) == 3)


if __name__ == "__main__":
    raise SystemExit(qualify(Path(__file__).with_name("probe.gd"), __doc__, "RD_LIVE_", "RD_LIVE_LOGS",
                             FRAMES, trace, diagnostics, frame_identity, "--expect-broken"))
