#!/usr/bin/env python3
"""Compare GraphEdit hit testing and Metal wire highlights following viewport changes."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_tooltip_matrix import qualify

MARKER = "GRAPH_HOVER initial_hit=true initial_color=true scrolled_hit=true"
BEFORE = [f"{MARKER} scrolled_highlight=false stationary=true"]
AFTER = [
    f"{MARKER} scrolled_highlight=true stationary=true",
    "GRAPH_HOVER_LAYOUT zoom=true restored=true moved=true moved_back=true removed=true stationary=true",
]


if __name__ == "__main__":
    raise SystemExit(qualify(
        Path(__file__).with_name("probe.gd"), control="GraphEdit connections",
        kotlin_fixture="kotlin_graph_connection_snapshots.kt", csharp_fixture="GraphConnectionSnapshotsReference.cs",
        marker="GRAPH_HOVER", before=BEFORE, after=AFTER,
        screenshots={"initial.png", "scrolled.png", "zoom.png", "moved.png", "removed.png"},
        before_screenshots={"initial.png", "scrolled.png"},
    ))
