from itertools import product
from pathlib import Path
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity/clip-hover"))
from window_pair import expected

if not __debug__:
    raise RuntimeError("Run without -O")
with ZipFile(here / "logs.zip") as z:
    guard = z.read("guard.txt").decode()
    assert "No engine launched." in guard and guard.strip().endswith("OK")
    for lang, variant, mode in product(("kotlin", "csharp"), ("stock", "patched"), ("safe", "separate")):
        name = f"{lang}-{variant}-{mode}-virtual.log"
        text = z.read(name).decode()
        assert "ERROR:" not in text and "leaked" not in text and text.strip().endswith("exit=0")
        assert "6b1d9928d" in text and ("mono." in text.splitlines()[0]) == (lang == "csharp")
        assert ("kotlin_passive" in text.splitlines()[0]) == (variant == "patched")
        rows = [line for line in text.splitlines() if line.startswith("WINDOW_DROP")]
        assert rows == [*expected(variant == "stock"), "WINDOW_DROP_RESULT passed=true released=true"]
        if lang == "kotlin":
            assert {"instance_create=8", "instance_free=8", "instances_alive=0"} <= set(text.split())
        print(name, "verified")
