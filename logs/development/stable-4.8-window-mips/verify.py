"""Recheck positive, negative and disabled paths without creating a window."""
from itertools import product
import json
from pathlib import Path
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity/texture-async-mip-readback"))
from headless_metal import verify
from mip_contract import full_mip_rows

if not __debug__:
    raise RuntimeError("Assertions required")
with ZipFile(here / "logs.zip") as z:
    parse = z.read("parse.log").decode()
    assert "4.8.stable.official.6b1d9928d" in parse and "ERROR:" not in parse and parse.rstrip().endswith("exit=0")
    for build in ("before", "after"):
        reference = None
        runs = json.loads(z.read(build + "/runs.json"))
        for lang, mode in product(("kotlin", "csharp"), ("official", "disabled", "safe", "separate")):
            key = lang + "-" + mode
            run = runs[key]
            assert run["exit"] == 0 and "--headless" in run["args"]
            text = z.read(f"{build}/{key}.log").decode()
            enabled = mode in ("safe", "separate")
            verify(text, enabled, mode == "separate", build == "before", archived=False)
            if enabled:
                rows = full_mip_rows(text, build == "before", lang == "kotlin")
                if reference is None:
                    reference = rows
                assert len(rows) == 46 and rows == reference
    text = z.read("after/kotlin-safe.log").decode()
    checks = 0
    for line in text.splitlines():
        if not line.startswith(("TEXTURE_MIPS ", "STAGED_MIPS ", "TEXTURE_MIPS_RESULT ", "FORMAT_")):
            continue
        edits = ["", line + "\n" + line]
        if " bytes=" in line:
            edits.append(line.replace(" bytes=", " bytes=9"))
        for edit in edits:
            try:
                full_mip_rows(text.replace(line + "\n", edit + "\n", 1), False, True)
            except ValueError:
                checks += 1
            else:
                raise AssertionError((line, edit))
    assert checks == 280, checks
    print("8 x 46 GPU rows, 8 no-device controls, 280 malformed logs rejected, package script parsed")
