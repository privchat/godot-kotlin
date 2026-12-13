#!/usr/bin/env python3
"""Compare keyboard focus after authored Control paths become stale."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_tooltip_matrix import qualify

MARKER = "KEYBOARD_FOCUS"
INITIAL = f"{MARKER} default=true configured=true authored=true hidden=true"
FRAMES = {"valid.png", "removed.png"}
BEFORE_DIAGNOSTICS = tuple(
    f"ERROR: {direction} focus node {problem}"
    for problem in ("path is invalid: '../Last'.", "is not a control: 'Last'.")
    for direction in ("Next", "Previous", "Neighbor")
)


if __name__ == "__main__":
    raise SystemExit(qualify(
        Path(__file__).with_name("probe.gd"), control="Control keyboard focus",
        kotlin_fixture="kotlin_keyboard_focus_routes.kt", csharp_fixture="KeyboardFocusRoutesReference.cs",
        marker=MARKER, screenshots=FRAMES, before_screenshots=FRAMES,
        before=[INITIAL, f"{MARKER}_CASES missing=stuck wrong_type=stuck paths_preserved=true restored=true"],
        after=[INITIAL, f"{MARKER}_CASES missing=true wrong_type=true paths_preserved=true restored=true"],
        before_diagnostics=BEFORE_DIAGNOSTICS,
    ))
