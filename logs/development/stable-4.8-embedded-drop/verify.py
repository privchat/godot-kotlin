import json
from pathlib import Path
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
root = here.parents[2]
sys.path.insert(0, str(root / "parity/texture-async-mip-readback"))
from export_metal import (check, compute_rows, language_snapshots, exit_rows, pending_rows,
                          loaded_images, texture_rows, verify_formats, verify_staged)
if not __debug__:
    raise RuntimeError("Run without -O")

with ZipFile(here / "logs.zip") as z:
    assert z.testzip() is None
    def read(name):
        return z.read(name).decode()
    sys.path.insert(0, str(root / "parity/clip-hover"))
    from virtual_rows import check_drag_rows
    for variant in ("stock", "patched"):
        for mode in ("safe", "separate"):
            for lang in ("kotlin", "csharp"):
                text = read(f"pair/{lang}-{variant}-{mode}-virtual.log")
                assert "6b1d9928d" in text and "ERROR:" not in text and "leaked" not in text
                assert text.strip().endswith("exit=0")
                assert ("mono." in text.splitlines()[0]) == (lang == "csharp")
                assert ("kotlin_passive" in text.splitlines()[0]) == (variant == "patched")
                check_drag_rows(text, stock=variant == "stock", kotlin=lang == "kotlin")
    packs, baselines = set(), {}
    for backend in ("metal",):
        def log(key):
            return read(f"logs/{key}.log")
        report = json.loads(read(f"logs/products.json"))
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
                check_drag_rows(drag, stock=False, kotlin=True)
                trace = rows + texture_rows(text, backend) + language_snapshots(text)
                assert baselines.setdefault("trace", trace) == trace
    assert len(packs) == 1
    print("Verified 112 editor and 56 packaged drag paths, 116 texture cases, 4 pending exits and 2 disabled controls")
