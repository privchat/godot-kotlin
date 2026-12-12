#!/usr/bin/env python3
"""Qualify persistent GraphEdit edges across missing nodes and ports in real Metal windows."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_rd_matrix import qualify

VISIBLE = "stored=true point=true rect=true visible=true wire=true mini=true captured=true"
SUSPENDED = "stored=true point=false rect=false visible=false wire=false mini=false captured=true"
OLD_PORTLESS = "stored=true point=false rect=false visible=true wire=false mini=true captured=true"
BASELINE = "stored=true point=false rect=true visible=true wire=true mini=true captured=true"


def trace(fixed, separate):
    lines = [f"GRAPH_WIRE_STATE initial {VISIBLE}",
             f"GRAPH_WIRE_STATE missing {SUSPENDED if fixed else BASELINE}",
             f"GRAPH_WIRE_STATE restored {VISIBLE}"]
    lines.extend((f"GRAPH_WIRE_STATE portless {SUSPENDED if fixed else OLD_PORTLESS}",
                  f"GRAPH_WIRE_STATE reopened {VISIBLE}"))
    return lines + ["GRAPH_WIRE_RESULT passed=true released=true"]


def diagnostics(fixed, separate, errors):
    if fixed:
        return not errors
    return len(errors) == 3 and all("p_port_idx = 0 is out of bounds (left_port_cache.size() = 0)" in line
                                    for line in errors)


def frame_identity(fixed, images):
    return (images["initial.png"] == images["restored.png"]
            and (not fixed or images["initial.png"] == images["reopened.png"])
            and len({images["initial.png"], images["missing.png"], images["portless.png"]}) == 3)


if __name__ == "__main__":
    raise SystemExit(qualify(Path(__file__).with_name("probe.gd"), __doc__, "GRAPH_WIRE_", "GRAPH_WIRE_LOGS",
                             {"initial.png", "missing.png", "restored.png", "portless.png", "reopened.png"},
                             trace, diagnostics, frame_identity, "--expect-stale-geometry",
                             kotlin_fixture="kotlin_graph_connection_snapshots.kt",
                             csharp_fixture="GraphConnectionSnapshotsReference.cs"))
