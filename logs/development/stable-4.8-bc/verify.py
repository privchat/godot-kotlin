import hashlib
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
    for line in read("patches.sha256").splitlines():
        digest, path = line.split()
        assert hashlib.sha256((root / path).read_bytes()).hexdigest() == digest
    for mode in ("safe", "separate"):
        for build in ("before", "after"):
            fixed = build == "after"
            traces = []
            for lang in ("kotlin", "csharp"):
                text = read(f"product-pairs/{lang}-{build}-{mode}.log")
                assert text.rstrip().endswith("exit=0")
                verify(text, fixed)
                verify_reuse(text, fixed)
                formats = verify_formats(text, fixed, volumes=True, depth=True, bc=True)
                if lang == "kotlin":
                    verify_staged(text, formats)
                traces.append(formats)
            assert traces[0] == traces[1]
    packs, baselines = set(), {}
    for backend in ("metal", "vulkan"):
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
                verify_staged(text, rows + verify_formats(text, volumes=True, depth=True, bc=True))
                assert texture_rows(text, backend, depth=True, bc=True) == texture_rows(ref, backend, depth=True, bc=True)
                assert compute_rows(text, True, backend) == compute_rows(cs, False, backend)
                assert language_snapshots(text) == language_snapshots(cs)
                assert exit_rows(text) == exit_rows(cs)
                if backend == "vulkan":
                    assert "/libMoltenVK.dylib" in text and "/libvulkan." in text
                trace = rows + texture_rows(text, backend, depth=True, bc=True) + language_snapshots(text)
                assert baselines.setdefault("trace", trace) == trace
    assert len(packs) == 1
    print("Verified 8 runs x 46 texture cases including 72 volume checks, 8 pending exits and 4 disabled controls")
