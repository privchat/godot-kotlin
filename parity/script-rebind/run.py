"""Compare button-driven script replacement on both Metal render threads."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_tooltip_matrix import qualify

if __name__ == "__main__":
    rows = [
        "BORROW_UI step=derived answer=target attacks for 15 hits=1",
        "BORROW_UI step=repeat answer=target attacks for 15 hits=2",
        "BORROW_UI step=wrong answer=missing hits=-1",
        "BORROW_UI step=rebound answer=target attacks for 24 hits=1",
        "BORROW_UI step=freed answer=missing hits=-2",
    ]
    raise SystemExit(qualify(
        Path(__file__).with_name("probe.gd"), control="CrossScript",
        kotlin_fixture="cross_actor.kt", csharp_fixture="CrossActor.cs",
        script_pairs=(("cross_target.kt", "CrossTarget.cs"), ("cross_heir.kt", "CrossHeir.cs")),
        managed_helpers=("KFormat.cs",), compare_threads=True, marker="BORROW_UI",
        before=(), after=[*rows, "BORROW_UI_INPUT clicks=5 outside=0 pixels=true"],
        screenshots={"derived.png", "repeat.png", "wrong.png", "rebound.png", "freed.png"},
        official_traces=[*rows, "BORROW_UI_API signals=5"],
    ))
