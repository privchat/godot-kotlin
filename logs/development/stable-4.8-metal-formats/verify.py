import json
from pathlib import Path
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity/texture-async-mip-readback"))
from export_metal import check, compute_rows, language_snapshots, exit_rows, pending_rows, loaded_images
from headless_metal import verify_staged
from tail_pair import verify, verify_reuse, verify_formats

with ZipFile(here / "logs.zip") as z:
    assert z.testzip() is None
    report = json.loads(z.read("exports/products.json"))
    assert report["debug"]["pck_sha256"] == report["release"]["pck_sha256"]
    assert report["debug"]["library_uuid"] != report["release"]["library_uuid"]
    def read(name):
        return z.read("exports/" + name + ".log").decode()
    def pairs(text, fixed=True):
        verify(text, fixed)
        return verify_formats(text, fixed) + [verify_reuse(text, fixed)] + [s for s in text.splitlines() if s.startswith("PAIR ")]
    for mode in ("safe", "separate"):
        cs = read("cs-" + mode)
        assert "[exit 0]" in cs and "ERROR:" not in cs and "leaked" not in cs
        pending_rows(read("pending-cs-" + mode))
        for build in ("before", "after"):
            traces = []
            for language in ("kotlin", "csharp"):
                text = z.read(f"product-pairs/{language}-{build}-{mode}.log").decode()
                assert text.rstrip().endswith("exit=0")
                if language == "kotlin":
                    verify_staged(text, verify_formats(text, build == "after"))
                traces.append(pairs(text, build == "after"))
            assert traces[0] == traces[1]
        for variant in ("debug", "release"):
            data = report[variant]
            assert data["passed"] and data["artifact_matches"] and data["signature_exit"] == 0
            assert data["skipped_kt_sources"] == 429
            disabled = read(variant + "-disabled")
            assert not check(disabled, variant, "disabled") and "PAIR " not in disabled and "REUSE " not in disabled and "FORMAT_" not in disabled and "STAGED_MIPS " not in disabled
            text = read(variant + "-" + mode)
            pending = read(variant + "-pending-" + mode)
            for log in (disabled, text, pending):
                loaded_images(log, data)
            pending_rows(pending, variant)
            rows = check(text, variant, mode, archived=False)
            assert len(rows) == 13
            verify_staged(text, rows + verify_formats(text))
            assert pairs(text) == traces[1]
            assert compute_rows(text, True) == compute_rows(cs, False)
            assert language_snapshots(text) == language_snapshots(cs)
            assert exit_rows(text) == exit_rows(cs)
print("Verified 40 additional packaged format checks, 48 packaged reused snapshots, 32 packed pairs against C#, 52 mip cases, 4 pending exits and 2 disabled controls")
