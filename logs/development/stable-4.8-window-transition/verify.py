from itertools import product
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity/clip-hover"))
from mask import verify
from window_pair import expected

if not __debug__:
    raise RuntimeError("Assertions required")
with TemporaryDirectory() as tmp, ZipFile(here / "logs.zip") as z:
    z.extractall(tmp)
    root = Path(tmp)
    assert verify(root / "metal", "metal") == verify(root / "vulkan", "vulkan")
    for lang, variant, mode in product(("kotlin", "csharp"), ("stock", "patched"), ("safe", "separate")):
        text = (root / "checked" / f"{lang}-{variant}-{mode}-virtual.log").read_text()
        assert text.rstrip().endswith("exit=0") and "ERROR:" not in text and "leaked" not in text
        rows = [s for s in text.splitlines() if s.startswith("WINDOW_DROP")]
        assert rows == [*expected(variant == "stock", layout=True, transitions=True),
                        "WINDOW_DROP_RESULT passed=true released=true"]
        assert [s for s in text.splitlines() if s.startswith(("MOVED ", "ALTERNATE "))] == [
            "MOVED window=(350, 30) screen=(330, 90) local=(-20, 60)",
            "ALTERNATE overlay drag=0 checks=0 dropped=",
            "ALTERNATE retarget drag=0 checks=2 dropped=payload@20,30->35,35"]
        if lang == "kotlin":
            assert {"instance_create=26", "instance_free=26", "instances_alive=0"} <= set(text.split())
    print("Verified 96 embedded drops and 104 Kotlin instance releases")
