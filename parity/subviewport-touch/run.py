#!/usr/bin/env python3
"""Verify independent touch capture in a stretched SubViewport."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_tooltip_matrix import qualify

CASES = ("exact", "both", "right", "bottom", "unit")
FRAMES = {name + ".png" for name in CASES}


def expected(fixed):
    rows = []
    for case in CASES:
        hit = "true" if fixed or case in ("exact", "unit") else "false"
        rows.append(f"TOUCH_PAIR {case} drawn=true edge={hit} start=true drag=true finish=true")
    return rows


if __name__ == "__main__":
    headless = "--official-only" in sys.argv
    if headless:
        sys.argv.remove("--official-only")
    mapped = "--mapped" in sys.argv
    if mapped:
        if not headless:
            raise SystemExit("--mapped requires --official-only")
        sys.argv.remove("--mapped")
    raise SystemExit(qualify(Path(__file__).with_name("probe.gd"),
        helpers=(Path(__file__).resolve().parents[2] / "examples/touch/stretch_touch.gd",) if mapped else (),
        official_args=("--mapped",) if mapped else (), compare_threads=mapped,
        official_only=headless, control="SubViewport touch",
        kotlin_fixture="kotlin_touch_surface.kt", csharp_fixture="TouchSurfaceReference.cs",
        marker="TOUCH_PAIR", screenshots=FRAMES, before_screenshots=FRAMES,
        before=expected(False), after=expected(True),
        official_traces=[row.replace("drawn=true", "drawn=false") for row in expected(mapped)],
    ))
