"""Offline replay including wrong-library and stale snapshot controls."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity/texture-async-mip-readback"))
from export_metal import check, compute_rows, loaded_images, snapshots


def refused(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError("negative control accepted")


with ZipFile(here / "logs.zip") as z:
    assert z.testzip() is None
    report = json.loads(z.read("snap2/products.json"))
    assert report["debug"]["library_uuid"] != report["release"]["library_uuid"]
    assert report["debug"]["pck_sha256"] == report["release"]["pck_sha256"]
    for variant, other in (("debug", "release"), ("release", "debug")):
        entry = report[variant]
        assert entry["passed"] and entry["signature_exit"] == 0 and entry["artifact_matches"]
        assert entry["skipped_kt_sources"] == 429
        for mode in ("disabled", "safe", "separate"):
            text = z.read(f"snap2/{variant}-{mode}.log").decode()
            loaded_images(text, entry)
            refused(loaded_images, text, dict(entry, library_uuid=report[other]["library_uuid"]))
            refused(loaded_images, text.replace("dyld[", "missing[", 1), entry)
            refused(loaded_images, text.replace("/Frameworks/", "/Other/"), entry)
            rows = check(text, variant, mode)
            if mode == "disabled":
                assert not rows and "QUEUE_SNAPSHOT" not in text
                continue
            cs = z.read(f"snap2/cs-{mode}.log").decode()
            assert "[exit 0]" in cs and "ERROR:" not in cs and "leaked" not in cs
            assert len(rows) == 7 and compute_rows(text, True) == compute_rows(cs, False)
            actual = snapshots(text)
            assert len(actual) == 4 and actual == snapshots(cs)
            refused(snapshots, text.replace(actual[1], actual[0]))
            refused(snapshots, text.replace(actual[0], actual[0][:-1] + "x"))
print("Verified 6 loaded image pairs, 16 post-close snapshots, 40 draw hashes and 26 rejection controls.")
