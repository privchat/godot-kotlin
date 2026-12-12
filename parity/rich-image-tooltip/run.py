#!/usr/bin/env python3
"""Compare native RichTextLabel inline-image tooltips while the pointer stays still."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_tooltip_matrix import qualify

MARKER = "RICH_IMAGE_TOOLTIP initial=true native=true captured=true unrelated=true raw=true"
BEFORE = [f"{MARKER} updated=false stationary=true"]
AFTER = [
    f"{MARKER} updated=true stationary=true",
    "RICH_IMAGE_TOOLTIP_LAYOUT updated_capture=true fallback=true fallback_capture=true restored=true "
    "scroll_hit=true scrolled=true scroll_capture=true cleared=true stationary=true",
]


if __name__ == "__main__":
    raise SystemExit(qualify(
        Path(__file__).with_name("probe.gd"), control="RichTextLabel",
        kotlin_fixture="kotlin_rich_image_tooltip.kt", csharp_fixture="RichImageTooltipReference.cs",
        marker="RICH_IMAGE_TOOLTIP", before=BEFORE, after=AFTER,
        screenshots={"initial.png", "updated.png", "fallback.png", "scrolled.png"},
    ))
