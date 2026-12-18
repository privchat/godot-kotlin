import json
from pathlib import Path
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
root = here.parents[2]
sys.path.insert(0, str(root / "parity/texture-async-mip-readback"))
from export_metal import (check, compute_rows, language_snapshots, exit_rows, pending_rows,
                          loaded_images, texture_rows, verify_formats, verify_staged)
from tail_pair import verify, verify_reuse

with ZipFile(here / "logs.zip") as z:
    assert z.testzip() is None
    def read(name):
        return z.read(name).decode()
    sys.path.insert(0, str(root / "parity/clip-hover"))
    from virtual_rows import expected_virtual_rows
    assert "COMPUTE_DEVICE unavailable" in read("no-device/cs-safe.log")
    assert "[exit 1]" in read("no-device/cs-safe.log")
    packs, baselines = set(), {}
    for backend in ("metal",):
        def log(key):
            return read(f"{backend}/{key}.log")
        report = json.loads(read(f"{backend}/products.json"))
        assert report["debug"]["library_uuid"] != report["release"]["library_uuid"]
        for variant in ("debug", "release"):
            entry = report[variant]
            assert entry["passed"] and entry["artifact_matches"] and entry["signature_exit"] == 0
            assert entry["skipped_kt_sources"] == 429
            packs.add(entry["pck_sha256"])
            disabled = log(variant + "-disabled")
            loaded_images(disabled, entry)
            assert not check(disabled, variant, "disabled", backend)
            assert not any(s.startswith(("PAIR ", "REUSE ", "FORMAT_", "STAGED_MIPS ")) for s in disabled.splitlines())
            for mode in ("safe", "separate"):
                cs, ref = log("cs-" + mode), log("textures-cs-" + mode)
                assert all("[exit 0]" in t and "ERROR:" not in t and "leaked" not in t for t in (cs, ref))
                pending_rows(log("pending-cs-" + mode), backend=backend)
                text, pending = log(f"{variant}-{mode}"), log(f"{variant}-pending-{mode}")
                loaded_images(text, entry)
                loaded_images(pending, entry)
                pending_rows(pending, variant, backend)
                rows = check(text, variant, mode, backend, archived=False)
                assert len(rows) == 13
                verify_staged(text, rows + verify_formats(text, volumes=True))
                assert texture_rows(text, backend) == texture_rows(ref, backend)
                assert compute_rows(text, True, backend) == compute_rows(cs, False, backend)
                assert language_snapshots(text) == language_snapshots(cs)
                assert exit_rows(text) == exit_rows(cs)
                drag = log(f"{variant}-clip-{mode}")
                loaded_images(drag, entry)
                assert "ERROR:" not in drag and "leaked" not in drag and "[exit 0]" in drag
                assert "OFFSCREEN display=headless rd=true" in drag and "PACKAGED mode=" + variant in drag
                assert {"instance_create=18", "instance_free=18", "instances_alive=0"} <= set(drag.split())
                assert [r for r in drag.splitlines() if r.startswith("VIRTUAL ")] == list(expected_virtual_rows(False))
                trace = rows + texture_rows(text, backend) + language_snapshots(text)
                assert baselines.setdefault("trace", trace) == trace
    assert len(packs) == 1
    print("Verified 24 drag paths, 116 texture cases, 4 pending exits and 2 disabled controls")
