#!/usr/bin/env python3
"""Verify rejected RenderingDevice texture replacements preserve material pixels in Metal windows."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_rd_matrix import qualify

CASES = {"storage", "shared", "format", "cube_shape"}
FRAMES = {f"{label}.png" for label in CASES | {"empty", "bound", "cleared", "rebound"}}


def trace(fixed, separate):
    result = str(fixed).lower()
    markers = [f"RD_VALIDATION_CASE {case} source_preserved={result} stable_handle_and_size=true"
               for case in ("storage", "shared", "format", "cube_shape")]
    return markers + ["RD_VALIDATION_RESULT passed=true"]


def diagnostics(fixed, separate, errors):
    rejected = (
        "TEXTURE_USAGE_SAMPLING_BIT", "Please create the texture object using the original texture",
        "Unsupported image format", "imfmt.image_format == Image::FORMAT_MAX",
    )
    if fixed:
        return (len(errors) == len(rejected) + 1
                and all(any(clue in line for line in errors) for clue in (*rejected, "tf.texture_type != RD::TEXTURE_TYPE_CUBE")))
    failures = (
        "Attempting to use an uninitialized RID", 'Parameter "by_tex" is null.',
        "needs to have the same type as the uniform", 'Parameter "us" is null.',
        "Uniforms supplied for set", "RID allocations of type",
    )
    return (all(any(clue in line for line in errors) for clue in (*rejected, failures[0], failures[-1]))
            and all(any(clue in line for clue in (*rejected, *failures)) for line in errors))


def frame_identity(fixed, images):
    if not fixed:
        return True
    return (all(images[f"{case}.png"] == images["bound.png"] for case in CASES)
            and images["empty.png"] == images["cleared.png"]
            and len({images["empty.png"], images["bound.png"], images["rebound.png"]}) == 3)


if __name__ == "__main__":
    probe = Path(__file__).resolve().parents[1] / "rd-texture-material" / "probe.gd"
    raise SystemExit(qualify(probe, __doc__, "RD_VALIDATION_", "RD_VALIDATION_LOGS",
                             FRAMES, trace, diagnostics, frame_identity, "--expect-invalid-replacement"))
