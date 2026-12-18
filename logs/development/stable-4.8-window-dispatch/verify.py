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
from mip_contract import check_threads, full_mip_rows, verify_transfers

with ZipFile(here / "logs.zip") as z:
    def read(name):
        return z.read("dispatch106-" + name).decode()

    for build in ("before", "after", "vulkan"):
        original = build == "before"
        runs = json.loads(read(build + "/runs.json"))
        reference = None
        assert len(runs) == 8
        for lang in ("kotlin", "csharp"):
            for mode in ("safe", "separate", "disabled", "official"):
                key = lang + "-" + mode
                text = read(build + "/" + key + ".log")
                assert runs[key]["exit"] == 0 and "--headless" in runs[key]["args"]
                enabled = mode in ("safe", "separate")
                verify(text, enabled, mode == "separate", original, "vulkan" if build == "vulkan" else "metal", archived=False)
                if not enabled:
                    continue
                print(build, key, check_threads(text, mode, 2))
                verify_transfers(text, not original)
                rows = full_mip_rows(text, original, lang == "kotlin", integers=True, normalized=True)
                assert len(rows) == 106
                if reference is None:
                    reference = rows
                assert rows == reference
                for damaged in (text.replace(rows[-24], rows[-23]), text.replace(rows[-1], ""), text.replace(rows[-1], rows[-1] + "\n" + rows[-1]),
                                text.replace(rows[-1], rows[-1].replace("sync=true", "sync=false"))):
                    try:
                        full_mip_rows(damaged, original, lang == "kotlin", integers=True, normalized=True)
                    except ValueError:
                        continue
                    raise AssertionError("Invalid normalized transfer accepted")
        print(build, "4 x 106 rows and four disabled controls")
