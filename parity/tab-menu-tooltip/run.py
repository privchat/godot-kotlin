#!/usr/bin/env python3
"""Compare TabContainer and PopupMenu tooltips under a stationary native pointer."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_tooltip_matrix import qualify

MARKER = "TAB_MENU_TOOLTIP"


def shown(control, updated, stale):
    return (f"{MARKER} {control} initial=true native=true captured=true preserved=true raw=true "
            f"updated={updated} stale={stale} stationary=true")


BEFORE = [shown("tabs", "false", "true"), shown("menu", "false", "true")]
AFTER = [
    shown("tabs", "true", "false"),
    f"{MARKER}_TABS captured=true hidden=true shown=true reordered=true order=true cleared=true stationary=true",
    shown("menu", "true", "false"),
    f"{MARKER}_MENU captured=true removed=true cleared=true stationary=true reopened=true hidden=true",
]

if __name__ == "__main__":
    raise SystemExit(qualify(
        Path(__file__).with_name("probe.gd"), control="Tabs and PopupMenu",
        kotlin_fixture="kotlin_tab_menu_tooltip.kt", csharp_fixture="TabMenuTooltipReference.cs",
        marker=MARKER, before=BEFORE, after=AFTER,
        screenshots={"tab-initial.png", "menu-initial.png", "tab-updated.png", "menu-updated.png"},
        before_screenshots={"tab-initial.png", "menu-initial.png"},
    ))
