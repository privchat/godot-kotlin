"""Compare the actual packaged Vulkan and Metal routes with C# and expected RGBA."""
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
root = here.parents[2]
sys.path.insert(0, str(root / "parity/texture-async-mip-readback"))
from export_metal import check, compute_rows, exit_rows, language_snapshots, loaded_images, pending_rows
from headless_metal import verify


def trace(text, kotlin, backend):
    assert "[exit 0]" in text and "ERROR:" not in text and "leaked" not in text
    assert "HEADLESS_LOCAL_" + backend.upper() + " device= Apple M3 Max" in text
    rows = compute_rows(text, kotlin, backend) + language_snapshots(text) + exit_rows(text)
    device = "COMPUTE_DEVICE Apple M3 Max" + (" (Apple9)" if backend == "metal" else "")
    assert [s for s in rows if s.startswith("COMPUTE_DEVICE ")] == [device]
    return [s for s in rows if not s.startswith("LOCAL_BACKEND ") and s != device]


with ZipFile(here / "logs.zip") as z:
    assert z.testzip() is None
    def read(name):
        return z.read(name).decode()
    assert read("base.txt").strip() == "6b1d9928daae3867beddb1110a99468b4b09cf34"
    for line in read("patches.sha256").splitlines():
        digest, path = line.split()
        assert hashlib.sha256((root / path).read_bytes()).hexdigest() == digest
    assert "exit=77" in read("default.log")
    assert "fsr_extension=0 fdm_extension=0 r8_attachment=0 rg8_attachment=0" in read("local.log")
    assert "exit=0" in read("local.log")
    runs = json.loads(read("first/runs.json"))
    mips = None
    for lang in ("kotlin", "csharp"):
        for mode in ("official", "disabled", "safe", "separate"):
            name = lang + "-" + mode
            text = read("first/" + name + ".log")
            assert runs[name]["exit"] == 0 and "--headless" in runs[name]["args"]
            assert ("official.6b1d9928d" in text) == (mode == "official")
            enabled = mode in ("safe", "separate")
            rows = verify(text, enabled, mode == "separate", backend="vulkan")
            if enabled:
                assert "/libMoltenVK.dylib" in text and "/libvulkan." in text
                if mips is None:
                    mips = rows
                assert mips == rows and len(rows) == 7
    control = None
    packs = []
    for folder, backend in (("products/", "vulkan"), ("metal/", "metal")):
        report = json.loads(read(folder + "products.json"))
        assert report["debug"]["library_uuid"] != report["release"]["library_uuid"]
        for variant in ("debug", "release"):
            entry = report[variant]
            assert entry["passed"] and entry["artifact_matches"] and entry["signature_exit"] == 0
            packs.append(entry["pck_sha256"])
            prefix = folder + variant + "-"
            disabled = read(prefix + "disabled.log")
            loaded_images(disabled, entry)
            assert not check(disabled, variant, "disabled", backend)
            for mode in ("safe", "separate"):
                ref = trace(read(folder + "cs-" + mode + ".log"), False, backend)
                if control is None:
                    control = ref
                text = read(prefix + mode + ".log")
                pending = read(prefix + "pending-" + mode + ".log")
                for log in (text, pending):
                    loaded_images(log, entry)
                    if backend == "vulkan":
                        assert "/libMoltenVK.dylib" in log and "/libvulkan." in log
                assert check(text, variant, mode, backend) == mips
                assert trace(text, True, backend) == ref == control
                assert pending_rows(pending, variant, backend) == pending_rows(
                    read(folder + "pending-cs-" + mode + ".log"), backend=backend)
    assert len(set(packs)) == 1
print("Verified Vulkan preflight, 28 editor reads, 4 controls and 20 packaged launches across both backends.")
