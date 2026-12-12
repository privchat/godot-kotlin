#!/usr/bin/env python3
"""Qualify global RenderingDevice textures in passive Metal game windows."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_rd_matrix import qualify

DRAW = "RD_BRIDGE_DRAW attached=true shape=true initial=true computed=true stayed=true replaced=true selected=true"
RELEASE = "RD_BRIDGE_RELEASE source_live=true rids_freed=true device_live=true thread=true fixture_freed=true"
FRAME_NAMES = {"initial.png", "computed.png", "replacement.png"}
BASELINE_ERRORS = (
    "This function (finalize) can only be called from the render thread.",
    "The caller thread can't call the function `queue_redraw()` on this node.",
    "The function `update_minimum_size()` on this node can only be accessed from the main thread.",
    "The caller thread can't call the function `update_configuration_warnings()` on this node.",
    "2 ObjectDB instances were leaked at exit",
)


def trace(fixed, separate):
    cleared = {
        (False, False): "invalid=false zero_dimensions=true ordered=false revived=false main_notifications=true",
        (False, True): "invalid=false zero_dimensions=true ordered=false revived=true main_notifications=false",
        (True, False): "invalid=true zero_dimensions=true ordered=true revived=false main_notifications=true",
        (True, True): "invalid=true zero_dimensions=true ordered=true revived=false main_notifications=true",
    }
    return [DRAW, "RD_BRIDGE_CLEAR " + cleared[fixed, separate], RELEASE, "RD_BRIDGE_RESULT passed=true"]

def diagnostics(fixed, separate, errors):
    if fixed or not separate:
        return not errors
    return (all(any(clue in line for line in errors) for clue in BASELINE_ERRORS)
            and all(any(clue in line for clue in BASELINE_ERRORS) for line in errors))


def frame_identity(fixed, images):
    return len(set(images.values())) == len(images)


if __name__ == "__main__":
    raise SystemExit(qualify(Path(__file__).with_name("probe.gd"), __doc__, "RD_BRIDGE_", "RD_BRIDGE_LOGS",
                             FRAME_NAMES, trace, diagnostics, frame_identity, "--expect-stale"))
