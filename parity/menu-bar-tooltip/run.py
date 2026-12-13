#!/usr/bin/env python3
"""Exercise MenuBar popup identity and stationary native tooltips in both layout directions."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_tooltip_matrix import qualify

MARKER = "MENU_BAR_TOOLTIP"
STALE = f"{MARKER}_ID order=true follows=false flags=false stale=true forward=false"
FIXED = f"{MARKER}_ID order=true follows=true flags=true stale=false forward=true"
BEFORE, AFTER = [STALE], [FIXED]
for rtl in ("false", "true"):
    shown = f"{MARKER} rtl={rtl} initial=true native=true captured=true kept=true raw=true"
    BEFORE.append(f"{shown} updated=false stale=true")
    AFTER.extend([f"{shown} updated=true stale=false",
                  f"{MARKER}_MUTATE rtl={rtl} frame=true hidden=true shown=true reordered=true "
                  "moved=true expanded=true removed=true cleared=true held=true restored=true exited=true"])

if __name__ == "__main__":
    raise SystemExit(qualify(
        Path(__file__).with_name("probe.gd"), control="MenuBar",
        kotlin_fixture="kotlin_tab_menu_tooltip.kt", csharp_fixture="TabMenuTooltipReference.cs",
        marker=MARKER, before=BEFORE, after=AFTER, official_traces=[STALE],
        screenshots={"initial.png", "updated.png", "party.png"},
    ))
