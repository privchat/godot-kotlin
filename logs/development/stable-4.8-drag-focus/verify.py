from itertools import product
from pathlib import Path
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity/clip-hover"))
from window_pair import expected
from virtual_rows import check_drag_rows

if not __debug__:
    raise RuntimeError("Assertions required")
with ZipFile(here / "logs.zip") as z:
    hashes = z.read("profile.sha256").splitlines()
    assert hashes[0].split()[0] == hashes[2].split()[0]
    for lang, variant, mode in product(("kotlin", "csharp"), ("stock", "patched"), ("safe", "separate")):
        stock = variant == "stock"
        name = f"{lang}-{variant}-{mode}-virtual.log"
        text = z.read("checked/" + name).decode()
        regression = z.read("regression/" + name).decode()
        for log in (text, regression):
            assert log.rstrip().endswith("exit=0") and "ERROR:" not in log and "leaked" not in log
            assert "6b1d9928d" in log
        check_drag_rows(regression, stock, lang == "kotlin", layout=True)
        lines = text.splitlines()
        assert [s for s in lines if s.startswith("WINDOW_DROP")] == [
            *expected(stock, layout=True, transitions=True, roundtrip=True),
            "WINDOW_DROP focus_cancel valid=true drag=0 checks=1 dropped=",
            "WINDOW_DROP_RESULT passed=true released=true"]
        state = str(stock).lower()
        assert f"FOCUS_CANCEL focused=true dragging={state}" in lines
        assert f"POST dragging={state} src=drag=1 checks=0 dropped=" in lines
        for case in ("third", "late_third"):
            assert f"ALTERNATE {case} drag=0 checks=2 dropped=payload@20,30->65,30" in lines
        for case in ("roundtrip", "late_return"):
            assert f"ALTERNATE {case} drag=0 checks=1 dropped=" in lines
        if lang == "kotlin":
            assert {"instance_create=45", "instance_free=45", "instances_alive=0"} <= set(text.split())
print("152 window cases, 240 regression paths, 4 stuck controls, 4 cancellations")
