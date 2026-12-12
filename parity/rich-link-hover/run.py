#!/usr/bin/env python3
"""Compare native rich-text link hover signals as content scrolls under a stationary pointer."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_tooltip_matrix import qualify

LEAD = "RICH_LINK_HOVER entered=true first_tip=true second_tip=true images=true"
BEFORE = [
    f"{LEAD} switched=false stationary=true",
    "RICH_LINK_HOVER_CLEAR ended=false dismissed=true",
]
AFTER = [
    f"{LEAD} switched=true stationary=true",
    "RICH_LINK_HOVER_CLEAR ended=true dismissed=true",
    "RICH_LINK_HOVER_CALLBACK first=true scroll=true ended_once=true content_cleared=true dismissed=true",
]
FRAMES = {"quest-a.png", "quest-b.png"}


if __name__ == "__main__":
    raise SystemExit(qualify(
        Path(__file__).with_name("probe.gd"), control="RichTextLabel links",
        kotlin_fixture="kotlin_rich_link_hover.kt", csharp_fixture="RichLinkHoverReference.cs",
        marker="RICH_LINK_HOVER", before=BEFORE, after=AFTER, screenshots=FRAMES, before_screenshots=FRAMES,
    ))
