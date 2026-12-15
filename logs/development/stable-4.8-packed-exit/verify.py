"""Offline validation of packaged shutdown and C# control logs."""
import json
import sys
from pathlib import Path
from zipfile import ZipFile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity/texture-async-mip-readback"))
from export_metal import check, loaded_images, pending_rows

with ZipFile(here / "logs.zip") as z:
    assert z.testzip() is None
    report = json.loads(z.read("products.json"))
    assert report["debug"]["library_uuid"] != report["release"]["library_uuid"]
    assert report["debug"]["pck_sha256"] == report["release"]["pck_sha256"]
    for variant in ("debug", "release"):
        entry = report[variant]
        assert entry["passed"] and entry["artifact_matches"] and entry["signature_exit"] == 0
        for mode in ("disabled", "safe", "separate"):
            text = z.read(f"{variant}-{mode}.log").decode()
            loaded_images(text, entry)
            check(text, variant, mode)
            if mode == "disabled":
                continue
            ref = pending_rows(z.read(f"pending-cs-{mode}.log").decode())
            text = z.read(f"{variant}-pending-{mode}.log").decode()
            loaded_images(text, entry)
            assert pending_rows(text, variant) == ref
print("Verified 4 pending exits against 2 managed controls plus 6 regular launches.")
