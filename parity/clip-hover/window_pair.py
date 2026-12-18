"""Run only on a dedicated graphical login with the passive watcher."""
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_tooltip_matrix import qualify


LAYOUT = ("shift", "shift_out", "ignore", "reenable")


def expected(stock, *, layout=False):
    for mode in ("normal", "clip", "restore", "reject") + (LAYOUT if layout else ()):
        cancelled = mode in ("clip", "shift_out", "ignore") and not stock
        payload = "" if cancelled or mode == "reject" else "payload@20,30->70,40"
        if mode == "shift":
            payload = "payload@20,30->60,20"
        elif mode == "shift_out" and stock:
            payload = "payload@20,30->-10,40"
        yield f"WINDOW_DROP {mode} valid=true drag=0 checks={1 if cancelled else 2} dropped={payload}"


if __name__ == "__main__":
    if os.environ.get("GODOT_KOTLIN_DEDICATED_DESKTOP") != "1":
        raise SystemExit("Dedicated graphical session required. No engine launched.")
    raise SystemExit(qualify(
        Path(__file__).with_name("window_drag.gd"), control="Window drop",
        kotlin_fixture="control_virtuals.kt", csharp_fixture="ControlVirtuals.cs",
        managed_helpers=("KFormat.cs",), compare_threads=True, marker="WINDOW_DROP",
        before=(), after=list(expected(False, layout=True)), screenshots={m + ".png" for m in ("normal", "clip", "restore", "reject", *LAYOUT)},
        official_stale=True, official_traces=list(expected(True, layout=True)),
    ))
