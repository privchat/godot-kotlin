#!/usr/bin/env python3
"""Compare flat and layered RD image channels in passive Metal windows."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_rd_matrix import qualify


def trace(fixed, separate):
    rgb, bgra = str(fixed).lower(), str(not fixed).lower()
    return [f"RD_IMAGE_DATA {phase} rgb_order={rgb} storage_order={bgra}" for phase in ("initial", "updated")] + [
        "RD_IMAGE_LIFETIME draw=true stable=true detached=true released=true", "RD_IMAGE_RESULT passed=true",
    ]


def diagnostics(fixed, separate, errors):
    return not errors


def frame_identity(fixed, images):
    return images["initial.png"] != images["updated.png"]


if __name__ == "__main__":
    raise SystemExit(qualify(Path(__file__).with_name("probe.gd"), __doc__, "RD_IMAGE_", "RD_IMAGE_LOGS",
                             {"initial.png", "updated.png"}, trace, diagnostics, frame_identity,
                             "--expect-bgra-order", kotlin_fixture="kotlin_rd_volume_readback.kt",
                             csharp_fixture="RdVolumeReadbackReference.cs"))
