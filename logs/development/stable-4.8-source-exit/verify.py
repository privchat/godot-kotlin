import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
root = here.parents[2]
sys.path.insert(0, str(root / "parity/texture-async-mip-readback"))
from export_metal import (check, compute_rows, language_snapshots, exit_rows, pending_rows,
                          loaded_images)

with ZipFile(here / "logs.zip") as z:
    assert z.testzip() is None
    def read(name):
        return z.read(name).decode()
    if not __debug__:
        raise RuntimeError("Assertions required")
    sys.path.insert(0, str(root / "parity/clip-hover"))
    from virtual_rows import check_drag_rows
    from export_metal import packaged_texture_rows
    from window_pair import check_embedded, check_source_exit
    for line in read("inputs.sha256").splitlines():
        digest, path = line.split()
        assert hashlib.sha256((root / path).read_bytes()).hexdigest() == digest
    def events(text):
        return [row for row in text.splitlines() if row.startswith(
            ("WINDOW_DROP", "ALTERNATE ", "POST ", "FOCUS_CANCEL ", "MOVED "))]
    def source_rows(text):
        return [line for line in text.splitlines() if line.startswith(("SOURCE_EXIT ", "SOURCE_CLEAN "))]
    source_reference = {}
    hashes = [line.split()[0] for line in read("profile.sha256").splitlines()]
    assert len(hashes) == 2 and hashes[0] == hashes[1]
    reference = {}
    for variant in ("stock", "patched"):
        for language in ("kotlin", "csharp"):
            for mode in ("safe", "separate"):
                if variant == "patched":
                    previous = read(f"exit-force/{language}-{variant}-{mode}-virtual.log")
                    old = [s for s in previous.splitlines() if s.startswith("SOURCE_EXIT ")]
                    assert len(old) == 8 and previous.rstrip().endswith("exit=0")
                    assert sum("forced=true" in s and "stuck=true" in s and "remaining=true" in s for s in old) == 4
                    assert sum("forced=false" in s and "stuck=false" in s and "remaining=false" in s for s in old) == 4
                source = read(f"checked/{language}-{variant}-{mode}-virtual.log")
                assert "6b1d9928d" in source and source.strip().endswith("exit=0")
                assert "ERROR:" not in source and "leaked" not in source
                check_source_exit(source, stock=variant == "stock", kotlin=language == "kotlin")
                assert source_reference.setdefault(variant, source_rows(source)) == source_rows(source)
                log = read(f"packed-reference/{language}-{variant}-{mode}-virtual.log")
                assert "6b1d9928d" in log and log.strip().endswith("exit=0")
                assert "ERROR:" not in log and "leaked" not in log
                check_embedded(log, stock=variant == "stock", kotlin=language == "kotlin")
                assert reference.setdefault(variant, events(log)) == events(log)
    assert reference["patched"] != reference["stock"]
    packs, baselines = set(), {}
    for backend in ("metal", "vulkan"):
        folder = backend
        def log(key):
            return read(f"{folder}/{key}.log")
        report = json.loads(read(f"{folder}/products.json"))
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
                clip = log(f"{variant}-clip-{mode}")
                loaded_images(clip, entry)
                assert all("[exit 0]" in t and "ERROR:" not in t and "leaked" not in t for t in (clip, text, pending))
                assert "OFFSCREEN display=headless rd=true" in clip and "PACKAGED mode=" + variant in clip
                check_drag_rows(clip, stock=False, kotlin=True, layout=True)
                source = log(f"{variant}-source-exit-{mode}")
                loaded_images(source, entry)
                assert "OFFSCREEN display=headless rd=true" in source and "PACKAGED mode=" + variant in source
                assert f"HEADLESS_LOCAL_{backend.upper()} device= Apple M3 Max" in source
                assert source.rstrip().endswith("[exit 0]") and "ERROR:" not in source and "leaked" not in source
                check_source_exit(source, stock=False, kotlin=True)
                assert source_rows(source) == source_reference["patched"]
                for old, new in (("retained=true", "retained=false"), ("remaining=false", "remaining=true"),
                                 ("next=drag=1", "next=drag=0"), ("->70,40", "->71,40")):
                    try:
                        check_source_exit(source.replace(old, new, 1), stock=False, kotlin=True)
                    except ValueError:
                        continue
                    raise AssertionError(old)
                window = log(f"{variant}-window-{mode}")
                loaded_images(window, entry)
                assert window.rstrip().endswith("[exit 0]") and "ERROR:" not in window and "leaked" not in window
                assert "OFFSCREEN display=headless rd=true" in window and "PACKAGED mode=" + variant in window
                assert f"HEADLESS_LOCAL_{backend.upper()} device= Apple M3 Max" in window
                check_embedded(window, stock=False, kotlin=True)
                assert events(window) == reference["patched"]
                for old, new in (("POST dragging=false", "POST dragging=true"),
                                 ("->65,30", "->65,31"), ("instance_free=45", "instance_free=44")):
                    try:
                        check_embedded(window.replace(old, new, 1), stock=False, kotlin=True)
                    except ValueError:
                        continue
                    raise AssertionError(old)
                paired = packaged_texture_rows(text, backend, kotlin=True)
                assert len(paired) == 55 and paired == packaged_texture_rows(ref, backend, kotlin=False)
                assert compute_rows(text, True, backend) == compute_rows(cs, False, backend)
                assert language_snapshots(text) == language_snapshots(cs)
                assert exit_rows(text) == exit_rows(cs)
                if backend == "vulkan":
                    assert "/libMoltenVK.dylib" in text and "/libvulkan." in text
                trace = paired + language_snapshots(text)
                assert baselines.setdefault("trace", trace) == trace
    assert len(packs) == 1
    print("8 x 55 C# comparisons, 152 packaged window cases, 240 drag paths, 8 pending exits, 4 disabled, 64 packaged source exits, 56 mutations rejected")
