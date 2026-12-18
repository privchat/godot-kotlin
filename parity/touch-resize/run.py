"""Compare live touch capture while the viewport and control layout change."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_tooltip_matrix import qualify

STATES = {
    "down": ("1:2:down", "1:7:down"),
    "cross": ("2:2:drag", "2:7:drag"),
    "cancel": ("2:2:drag", "3:7:cancel"),
    "reuse": ("4:2:up", "3:7:cancel"),
    "finish": ("6:7:up", "3:7:cancel"),
    "rotate": ("8:2:drag", "5:7:drag"),
    "retarget": ("11:7:up", "8:2:up"),
}
ROWS = [f"RESIZE_UI step={step} a={a} b={b}" for step, (a, b) in STATES.items()]

if __name__ == "__main__":
    headless = "--official-only" in sys.argv
    if headless:
        sys.argv.remove("--official-only")
    mapped = "--mapped" in sys.argv
    if mapped:
        if not headless:
            raise SystemExit("--mapped requires --official-only")
        sys.argv.remove("--mapped")
    raise SystemExit(qualify(Path(__file__).with_name("probe.gd"),
        helpers=(Path(__file__).resolve().parents[2] / "examples/touch/stretch_touch.gd",) if mapped else (),
        official_args=("--mapped",) if mapped else (),
        official_only=headless, control="TouchResize",
        kotlin_fixture="kotlin_touch_surface.kt", csharp_fixture="TouchSurfaceReference.cs",
        compare_threads=True, marker="RESIZE_UI", before=(), after=ROWS,
        screenshots={step + ".png" for step in STATES}, official_traces=ROWS,
    ))
