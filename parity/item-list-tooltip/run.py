#!/usr/bin/env python3
"""Compare native ItemList tooltips before and after changes under a stationary pointer."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_tooltip_matrix import qualify

MARKER = "ITEM_TOOLTIP initial=true native=true captured=true unrelated=true raw_updated=true"
BEFORE = [f"{MARKER} updated=false stationary=true", "ITEM_TOOLTIP_BASELINE stale=true"]
AFTER = [
    f"{MARKER} updated=true stationary=true",
    "ITEM_TOOLTIP_MUTATIONS fallback=true renamed=true moved=true removed=true hidden=true "
    "enable_stayed_hidden=true stationary=true captured=true",
    "ITEM_TOOLTIP_REFLOW reopened=true scrolled=true captured=true cleared=true stationary=true",
]


if __name__ == "__main__":
    raise SystemExit(qualify(
        Path(__file__).with_name("probe.gd"), control="ItemList",
        kotlin_fixture="kotlin_item_list_tooltip.kt", csharp_fixture="ItemListTooltipReference.cs",
        marker="ITEM_TOOLTIP", before=BEFORE, after=AFTER, screenshots={"initial.png", "updated.png", "scrolled.png"},
    ))
