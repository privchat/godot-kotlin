#!/usr/bin/env python3
"""Compare native Tree tooltips before and after changes under a stationary pointer."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_tooltip_matrix import qualify

MARKER = "TREE_TOOLTIP initial=true native=true captured=true unrelated=true raw_updated=true"
BEFORE = [f"{MARKER} updated=false stationary=true", "TREE_TOOLTIP_BASELINE stale=true"]
AFTER = [
    f"{MARKER} updated=true stationary=true",
    "TREE_TOOLTIP_CELL captured=true fallback=true rename=true hidden=true stayed_hidden=true",
    "TREE_TOOLTIP_BUTTON hit=true updated=true captured=true stationary=true",
    "TREE_TOOLTIP_HEADER hit=true updated=true captured=true cleared=true stationary=true",
    "TREE_TOOLTIP_LAYOUT reopened=true collapsed=true expanded=true removed=true cleared=true stationary=true",
]


if __name__ == "__main__":
    raise SystemExit(qualify(
        Path(__file__).with_name("probe.gd"), control="Tree",
        kotlin_fixture="kotlin_tree_tooltip.kt", csharp_fixture="TreeTooltipReference.cs",
        marker="TREE_TOOLTIP", before=BEFORE, after=AFTER, screenshots={"initial.png", "updated.png", "button.png", "header.png"},
    ))
