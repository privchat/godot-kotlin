#!/usr/bin/env python3
"""Compare partial and complete RenderingDevice Image readbacks in passive Metal windows."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_rd_matrix import qualify


def trace(fixed, separate):
    return [f"RD_PARTIAL_CASE partial exact={str(fixed).lower()} empty={str(not fixed).lower()} shape=true",
            "RD_PARTIAL_CASE complete exact=true empty=false shape=true",
            "RD_PARTIAL_LIFETIME drawn=true stable=true detached=true released=true",
            "RD_PARTIAL_RESULT passed=true"]


def diagnostics(fixed, separate, errors):
    if fixed:
        return not errors
    return len(errors) == 6 and all(
        "RGBA8 with 3 mipmaps) = 172 bytes, got 160 bytes" in errors[i]
        and "Texture with no path has no data" in errors[i + 1] for i in range(0, 6, 2)
    )


def frame_identity(fixed, images):
    return images["partial.png"] == images["complete.png"]


if __name__ == "__main__":
    raise SystemExit(qualify(Path(__file__).with_name("probe.gd"), __doc__, "RD_PARTIAL_", "RD_PARTIAL_LOGS",
                             {"partial.png", "complete.png"}, trace, diagnostics, frame_identity,
                             "--expect-missing-partial-mips", shared_scripts=("readback.gd",), kotlin_fixture="kotlin_rd_volume_readback.kt",
                             csharp_fixture="RdVolumeReadbackReference.cs"))
