#!/usr/bin/env python3
"""Compare public Texture3DRD image readback on real Metal using Kotlin and C#."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_rd_matrix import qualify

CASES = ("rgba", "bgra", "sampling_only")


def trace(fixed, separate):
    lines = []
    for case in CASES:
        decoded = fixed and case != "sampling_only"
        lines.append(f"RD_VOLUME_CASE {case} matching_slices={str(decoded).lower()} "
                     f"empty={str(not decoded).lower()} visible=true stable=true")
    return lines + ["RD_VOLUME_LIFETIME initially_empty=true cleared=true released=true",
                    "RD_VOLUME_RESULT passed=true"]


def diagnostics(fixed, separate, errors):
    if fixed:
        return len(errors) == 1 and "lacks RenderingDevice.TEXTURE_USAGE_CAN_COPY_FROM_BIT" in errors[0]
    return len(errors) == 1 and "Texture3DRD::_get_data must be overridden" in errors[0]


def frame_identity(fixed, images):
    return len(set(images.values())) == len(CASES)


if __name__ == "__main__":
    raise SystemExit(qualify(Path(__file__).with_name("probe.gd"), __doc__, "RD_VOLUME_", "RD_VOLUME_LOGS",
                             {f"{case}.png" for case in CASES}, trace, diagnostics, frame_identity,
                             "--expect-missing-volume-readback", kotlin_fixture="kotlin_rd_volume_readback.kt",
                             csharp_fixture="RdVolumeReadbackReference.cs"))
