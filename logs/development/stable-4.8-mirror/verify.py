"""Replay virtual drag transforms and cleanup against both C# engines."""
from pathlib import Path
from zipfile import ZipFile
from itertools import product
import sys

if not __debug__:
    raise RuntimeError("Assertions required")
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity/clip-hover"))
from virtual_rows import check_drag_rows

with ZipFile(here / "editor.zip") as z:
    for variant, mode in product(("stock", "patched"), ("safe", "separate")):
        def trace(lang):
            text = z.read(f"{lang}-{variant}-{mode}-virtual.log").decode()
            assert text.rstrip().endswith(" exit=0") and "ERROR:" not in text and "leaked" not in text
            def check(data):
                check_drag_rows(data, variant == "stock", lang == "kotlin", layout=True, mirror=True)
            check(text)
            rows = [l for l in text.splitlines() if l.startswith(("VIRTUAL ", "EMBEDDED "))]
            assert len(rows) == 36
            negatives = [text.replace(l, "") for l in rows if " mirror" in l]
            assert len(negatives) == 6
            if lang == "kotlin":
                negatives.extend([text.replace("owned_live=0", "owned_live=1") + "\nowned_live=0",
                                  text.replace("instance_free=108", "instance_free=108 instance_free=107")])
            for damaged in negatives:
                try:
                    check(damaged)
                except ValueError:
                    continue
                raise AssertionError("Incomplete trace accepted")
            return rows
        assert trace("kotlin") == trace("csharp")
        print(variant, mode, "36 matching rows, 14 corruptions rejected")

with ZipFile(here / "editor.zip") as editor, ZipFile(here / "logs.zip") as products:
    def rows(data):
        return [line for line in data.splitlines() if line.startswith((b"VIRTUAL ", b"EMBEDDED "))]
    for backend, variant, mode in product(("metal", "vulkan"), ("debug", "release"), ("safe", "separate")):
        reference = rows(editor.read(f"csharp-patched-{mode}-virtual.log"))
        assert rows(products.read(f"{backend}/{variant}-clip-{mode}.log")) == reference
        print(backend, variant, mode, "36 rows match protected C#")
