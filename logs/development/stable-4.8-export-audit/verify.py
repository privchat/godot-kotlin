from pathlib import Path
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity"))
from verify_export_compute import texture_trace
from mip_contract import check_threads, full_mip_rows

with ZipFile(here.parent / "stable-4.8-window-dispatch/logs.zip") as z:
    for build in ("before", "after", "vulkan"):
        original = build == "before"
        for mode in ("safe", "separate"):
            for lang in ("kotlin", "csharp"):
                text = z.read(f"dispatch106-{build}/{lang}-{mode}.log").decode()
                kt = lang == "kotlin"
                rows = full_mip_rows(text, original, kt, integers=True, normalized=True)
                record = dict(mip_threads=check_threads(text, mode, 2), trace=rows, mip_rows=rows)
                texture_trace(text, record, mode, original, kt)
                product = kt and not original
                if product:
                    texture_trace(text, record, mode, original, kt, product=True)
                for damaged in [text.replace(rows[-1], ""), text.replace("MIP_THREAD", "MISSING"),
                                text.replace("PAIR 0 ", "PAIR 1 "), text.replace(rows[0], rows[1])]:
                    try:
                        texture_trace(damaged, record, mode, original, kt, product=product)
                    except ValueError:
                        continue
                    raise RuntimeError("damaged trace accepted")
                print(build, mode, lang, len(rows), "four corruptions rejected")
