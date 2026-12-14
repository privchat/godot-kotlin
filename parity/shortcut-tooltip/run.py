#!/usr/bin/env python3
"""Compare stationary skill button tooltips after rebinding a keyboard shortcut."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_tooltip_matrix import qualify

if __name__ == "__main__":
    threads = "--threads" in sys.argv
    if threads:
        sys.argv.remove("--threads")
    keys = "KEY_TOOLTIP_KEYS counts=[1, 1, 2, 2, 2, 2, 3, 3, 4, 4]"
    raise SystemExit(qualify(
        Path(__file__).with_name("probe.gd"), control="Button",
        kotlin_fixture="kotlin_shortcut_tooltip.kt", csharp_fixture="ShortcutTooltipReference.cs",
        marker="KEY_TOOLTIP", before=["KEY_TOOLTIP native=true raw=true updated=false stationary=true"],
        after=["KEY_TOOLTIP native=true raw=true updated=true stationary=true",
               "KEY_TOOLTIP_ACTIONS replaced=true detached=true described=true plain=true shown=true key_only=true "
               "cleared=true dismissed=true captured=true stationary=true",
               "KEY_TOOLTIP_CUSTOM quiet=true reopened=true released=true raw=true suppressed=true", keys],
        screenshots={"initial.png", "updated.png", "plain.png", "key-only.png"},
        official_traces=["KEY_TOOLTIP_API raw=true hidden=true cleared=true", keys], compare_threads=threads,
    ))
