"""Replay both editor and exported integer and normalized readback runs with the existing GPU regression."""
from pathlib import Path
import json
import subprocess
import sys
from zipfile import ZipFile

if not __debug__:
    raise RuntimeError("Assertions required")
here = Path(__file__).resolve().parent
root = here.parents[2]
sys.path.insert(0, str(root / "parity/texture-async-mip-readback"))
from integer import verify
from export_metal import loaded_images
from mip_contract import check_threads, check_readback_threads

debug, release = [json.loads((here / name).read_text()) for name in
                  ("macos-export.json", "macos-release-export.json")]
assert debug["pck_sha256"] == release["pck_sha256"]
assert debug["product_dylib_uuid"] != release["product_dylib_uuid"]
assert debug["scenes"] == release["scenes"]
for report, other in ((debug, release), (release, debug)):
    assert report["cross_variant_checks"] == "both variants exported from the current build and the current project"
    assert report["other_variant_uuid"] == other["product_dylib_uuid"]
    assert report["other_variant_pck_sha256"] == other["pck_sha256"]
    assert len(report["results"]) == 65
    assert {r["scene"] for r in report["results"]} == set(report["scenes"])
    for row in report["results"]:
        assert row["failures"] == 0 and row["callables_balanced"] and row["arm64"]
        assert not any(row["cleanup"].values())
    print(report["preset"], len(report["results"]), report["product_dylib_uuid"])

with ZipFile(here / "logs.zip") as z:
    def read(name):
        return z.read(name).decode()

    for backend in ("metal", "vulkan"):
        products = json.loads(read(backend + "/products.json"))
        for mode in ("safe", "separate"):
            for name in ("textures-cs", "debug", "release"):
                trace = read(f"{backend}/{name}-{mode}.log")
                assert check_readback_threads(trace, mode, 2)["readback_callbacks"] == 138
            for family, count in (("integer", 36), ("normalized", 24)):
                reference = read(f"{backend}/{family}-cs-{mode}.log")
                assert check_readback_threads(reference, mode, 1)["readback_callbacks"] == count * 3
                verify(reference, backend, "csharp", normalized=family=="normalized")
                for variant in ("debug", "release"):
                    text = read(f"{backend}/{variant}-{family}-{mode}.log")
                    assert check_readback_threads(text, mode, 1)["readback_callbacks"] == count * 3
                    loaded_images(text, products[variant])
                    assert f"PACKAGED mode={variant}" in text and "OFFSCREEN display=headless rd=true" in text
                    assert f"--render-thread {mode}" in text.splitlines()[0]
                    verify(text, backend, "kotlin", normalized=family=="normalized")
                    assert {"instance_create=1", "instance_free=1", "instances_alive=0"} <= set(text.split())
                    assert text.count("STAGED_MIPS ") == count
                print(backend, mode, family, "both variants matched C#")
subprocess.run([sys.executable, "-B", root / "parity/clip-hover/verify_packed.py", here], check=True)

row = "MIP_THREAD caller=1 render=5\n"
for bad, mode in [("", "safe"), (row * 2, "safe"), (row.replace("=5", "=1") * 2, "separate"),
                  (row, "separate"), (row * 3, "separate"), (row + row.replace("=5", "=6"), "separate")]:
    try:
        check_threads(bad, mode, 2)
    except ValueError:
        continue
    raise AssertionError((bad, mode))
print("6 invalid thread traces rejected")

# A passing render-thread marker alone does not prove callback ownership.
with ZipFile(here.parent / "stable-4.8-render-threads/logs.zip") as prior:
    for backend in ("metal", "vulkan"):
        for mode in ("safe", "separate"):
            for name in ("textures-cs", "debug", "release"):
                trace = prior.read(f"{backend}/{name}-{mode}.log").decode()
                check_threads(trace, mode, 2)
                try:
                    check_readback_threads(trace, mode, 2)
                except ValueError as error:
                    assert "Invalid texture callback ownership" in str(error)
                else:
                    raise AssertionError("Accepted prior render-only evidence")
print("12 prior render-only logs rejected")
