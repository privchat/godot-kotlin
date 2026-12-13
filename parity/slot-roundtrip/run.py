"""Compare nullable Node and Resource array slots through the actual scene serializer."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_tooltip_matrix import qualify

STEPS = ("live", "text", "moved", "binary", "cleared")
ROWS = [
    f"SLOT_UI step={step} looks={looks} squad={squad} identity=true"
    for step, (looks, squad) in zip(STEPS, [
        ("-+16+-+24+16+-", "-+A+-+B+A+-"),
        ("-+16+-+24+16+-", "-+A+-+B+A+-"),
        ("24+-+16+-+24+-", "B+-+A+-+B+-"),
        ("24+-+16+-+24+-", "B+-+A+-+B+-"),
        ("-+-+-", "-+-+-"),
    ], strict=True)
]

if __name__ == "__main__":
    raise SystemExit(qualify(
        Path(__file__).with_name("probe.gd"), control="SlotRoundtrip",
        kotlin_fixture="null_slot_store.kt", csharp_fixture="NullSlotStore.cs",
        managed_helpers=("KFormat.cs",), compare_threads=True, marker="SLOT_UI",
        before=(), after=ROWS, screenshots={step + ".png" for step in STEPS}, official_traces=ROWS,
    ))
