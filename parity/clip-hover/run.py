"""Check native tooltip ownership across a transformed clip boundary."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_tooltip_matrix import qualify

ROWS = [f"CLIP_UI {step} hit=true" for step in ("inside", "outside", "unclipped", "hidden", "restored")]

if __name__ == "__main__":
    raise SystemExit(qualify(
        Path(__file__).with_name("probe.gd"), control="Clipped hover",
        kotlin_fixture="kotlin_control_tooltip.kt", csharp_fixture="ControlTooltipReference.cs",
        compare_threads=True, marker="CLIP_UI", before=(), after=ROWS,
        screenshots={"inside.png", "unclipped.png", "restored.png"}, official_traces=ROWS,
    ))
