from pathlib import Path
import sys
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity/texture-async-mip-readback"))
from tail_control import verify, verify_sync

assert len({line.split()[0] for line in (here/"engines.sha").read_text().splitlines()}) == 2
for kind in ("original", "fixed"):
    for mode in ("safe", "separate"):
        text = (here / f"{kind}-{mode}.log").read_text()
        assert text.startswith("Godot Engine v4.8.stable.kotlin_passive.6b1d9928d ")
        assert text.rstrip().endswith("exit=0")
        verify_sync(text)
        verify(text, kind == "original", "metal")
        print(kind, mode, "8 expected outcomes")
