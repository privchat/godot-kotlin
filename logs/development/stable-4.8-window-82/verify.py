"""Replay the headless controls used by the native texture gates."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile

if not __debug__:
    raise RuntimeError("Assertions required")
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity/texture-async-mip-readback"))
from headless_metal import verify
from integer import verify as check_integer
from mip_contract import full_mip_rows, verify_transfers

with ZipFile(here / "logs.zip") as z:
    def read(name):
        return z.read("combined82-" + name).decode()

    for build in ("before", "after"):
        original = build == "before"
        runs = json.loads(read(build + "/runs.json"))
        reference = None
        for lang in ("kotlin", "csharp"):
            for mode in ("safe", "separate", "disabled", "official"):
                key = lang + "-" + mode
                text = read(build + "/" + key + ".log")
                assert runs[key]["exit"] == 0 and "--headless" in runs[key]["args"]
                enabled = mode in ("safe", "separate")
                verify(text, enabled, mode == "separate", original, archived=False)
                if not enabled:
                    continue
                verify_transfers(text, not original)
                rows = full_mip_rows(text, original, lang == "kotlin", integers=True)
                assert len(rows) == 82
                if reference is None:
                    reference = rows
                assert rows == reference
                for damaged in (text.replace(rows[-1], ""), text.replace(rows[-1], rows[-1] + "\n" + rows[-1]),
                                text.replace(rows[-1], rows[-1].replace("sync=true", "sync=false"))):
                    try:
                        full_mip_rows(damaged, original, lang == "kotlin", integers=True)
                    except ValueError:
                        continue
                    raise AssertionError("Invalid integer transfer accepted")
        print(build, "4 x 82 rows and four disabled controls")
    for tag in ("original", "metal", "vulkan"):
        for lang in ("kotlin", "csharp"):
            for mode in ("safe", "separate"):
                check_integer(read(f"integer/{tag}-{lang}-{mode}.log"), "vulkan" if tag == "vulkan" else "metal",
                              lang, original=tag == "original")
    print("12 x 36 standalone integer rows")
