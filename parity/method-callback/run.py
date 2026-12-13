"""Test typed Button.pressed handlers on two live script instances."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_tooltip_matrix import qualify

if __name__ == "__main__":
    hits = {"single": (10, 0), "pair": (20, 10), "other": (20, 20), "none": (20, 20), "once": (30, 20)}
    rows = [f"METHOD_UI step={step} hits={value}" for step, value in hits.items()]
    raise SystemExit(qualify(
        Path(__file__).with_name("probe.gd"), control="MethodCallback",
        kotlin_fixture="signal_ownership_store.kt", csharp_fixture="SignalOwnershipStore.cs",
        compare_threads=True, marker="METHOD_UI", before=(), after=rows,
        screenshots={step + ".png" for step in hits}, official_traces=rows,
    ))
