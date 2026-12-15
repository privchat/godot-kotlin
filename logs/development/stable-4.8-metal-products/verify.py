"""Verify the captured template runs and compare their device traces against C#."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity/texture-async-mip-readback"))
from export_metal import check, compute_rows
from headless_metal import verify

with ZipFile(here / "logs.zip") as z, ZipFile(here.parent / "stable-4.8-headless-metal/logs.zip") as prior:
    assert z.testzip() is None
    assert b"adopted=false" in z.read("packs1/debug-safe.log")
    report = json.loads(z.read("packs4/products.json"))
    assert report["debug"]["pck_sha256"] == report["release"]["pck_sha256"]
    assert report["debug"]["library_uuid"] != report["release"]["library_uuid"]
    for mode in ("safe", "separate"):
        cs = z.read("packs4/cs-" + mode + ".log").decode()
        assert "[exit 0]" in cs and "ERROR:" not in cs and "leaked" not in cs
        ref = compute_rows(cs, False)
        mips = verify(prior.read("final/csharp-" + mode + ".log").decode(), True, mode == "separate")
        for variant in ("debug", "release"):
            data = report[variant]
            assert data["passed"] and data["artifact_matches"] and data["signature_exit"] == 0
            assert data["skipped_kt_sources"] == 429
            text = z.read(f"packs4/{variant}-{mode}.log").decode()
            assert check(text, variant, mode) == mips and compute_rows(text, True) == ref
            assert not check(z.read(f"packs4/{variant}-disabled.log").decode(), variant, "disabled")
print("Verified 4 packed GPU runs, 2 disabled controls, 28 transfers and 40 pixel hashes against C#.")
