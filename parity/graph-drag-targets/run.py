#!/usr/bin/env python3
"""Compare mouse-driven GraphEdit connection requests in passive Metal windows."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_tooltip_matrix import qualify

MARKER = "GRAPH_DRAG_TARGET"
FRAMES = {"snapped.png", "departed.png"}
BEFORE = [f"{MARKER} valid=true reverse=true departed=stale"]
AFTER = [
    f"{MARKER} valid=true reverse=true departed=true",
    f"{MARKER}_CHANGES disabled=true scrolled=true release_position=true replaced=true",
    f"{MARKER}_CALLBACK target_type=true source_type=true changed_rule=true reverse_rename=true recovered=true",
]


if __name__ == "__main__":
    raise SystemExit(qualify(
        Path(__file__).with_name("probe.gd"), control="GraphEdit drag",
        kotlin_fixture="kotlin_graph_drag_targets.kt", csharp_fixture="GraphDragTargetsReference.cs",
        marker=MARKER, before=BEFORE, after=AFTER, screenshots=FRAMES, before_screenshots=FRAMES,
        helpers=(Path(__file__).with_name("drag.gd"),),
    ))
