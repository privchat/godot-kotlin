"""Run guarded GraphEdit drags under the passive window watcher on a dedicated desktop."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from graph_guard_frames import GROUPS, check_native, trace
from passive_tooltip_matrix import ROOT, qualify


if __name__ == "__main__":
    raise SystemExit(qualify(
        HERE / "stock.gd", control="GraphEdit guard", kotlin_fixture="kotlin_graph_drag_targets.kt",
        csharp_fixture="GraphDragTargetsReference.cs", marker="GRAPH_STOCK", before=(), after=trace(),
        compare_threads=True, screenshots=set(GROUPS), frame_groups=GROUPS, native_check=check_native,
        helpers=(HERE / "drag.gd", ROOT / "examples/graph/drag_guard.gd"),
    ))
