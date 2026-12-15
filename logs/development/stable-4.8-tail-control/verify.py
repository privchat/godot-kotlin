from pathlib import Path
import json
import sys

here = Path(__file__).resolve().parent
probe = here.parents[2] / "parity/texture-async-mip-readback"
sys.path.insert(0, str(probe))
from tail_control import verify, digest

runs = json.loads((here / "runs.json").read_text())
assert digest(probe / "tail_control.gd") == runs["script"]
for name in ("original", "vulkan", "metal"):
    for mode in ("safe", "separate"):
        key = name + "-" + mode
        run = runs[key]
        assert run["exit"] == 0 and run["engine"] == runs[name + "-safe"]["engine"]
        assert run["command"][1:4] == ["--headless", "--render-thread", mode]
        assert ("--expect-incorrect-mips" in run["command"]) == (name == "original")
        verify((here / (key + ".log")).read_text(), name == "original", "metal" if name == "metal" else "vulkan")
        print(key, "verified")
assert len({runs[name + "-safe"]["engine"] for name in ("original", "vulkan", "metal")}) == 3
