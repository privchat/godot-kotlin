#!/usr/bin/env python3
"""Verify the last drawn pixel of a stretched SubViewport accepts input."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_tooltip_matrix import qualify

CASES = ("exact", "both", "right", "bottom", "reset")
FRAMES = {name + ".png" for name in CASES}


def expected(fixed):
    rows = []
    for case in CASES:
        hit = "true" if fixed or case in ("exact", "reset") else "false"
        rows.append(f"VIEW_EDGE {case} drawn=true aligned={hit} hover={hit} click={hit} focus={hit}")
    return rows


if __name__ == "__main__":
    raise SystemExit(qualify(
        Path(__file__).with_name("probe.gd"), control="SubViewport edge",
        kotlin_fixture="kotlin_keyboard_focus_routes.kt", csharp_fixture="KeyboardFocusRoutesReference.cs",
        marker="VIEW_EDGE", screenshots=FRAMES, before_screenshots=FRAMES,
        before=expected(False), after=expected(True),
    ))
