"""Replay both editor and exported integer readback runs with the existing GPU regression."""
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

    assert "Unsupported staged readback format" in read("before.log")
    assert read("before.log").rstrip().endswith("[exit 1]")
    assert debug["deployed_dylib_sha256"] in read("inputs.txt")
    for mode in ("safe", "separate"):
        for lang in ("kotlin", "csharp"):
            text = read(f"original-{lang}-{mode}.log")
            assert "--expect-incorrect-mips" in text.splitlines()[0]
            verify(text, "metal", lang, original=True)
            assert text.count("async=false updated_sync=true updated_async=false") == 36
            if lang == "kotlin":
                assert text.count("STAGED_MIPS ") == 36
    print("144 original Metal cases reproduced, 72 Kotlin staged transfers passed")
    for backend in ("metal", "vulkan"):
        products = json.loads(read(backend + "/products.json"))
        for mode in ("safe", "separate"):
            runs = {
                "csharp": read(f"{backend}-csharp-{mode}.log"),
                "kotlin": read(f"{backend}-kotlin-{mode}.log"),
                "reference": read(f"{backend}/integer-cs-{mode}.log"),
            }
            for variant in ("debug", "release"):
                text = runs[variant] = read(f"{backend}/{variant}-integer-{mode}.log")
                loaded_images(text, products[variant])
                assert f"PACKAGED mode={variant}" in text and "OFFSCREEN display=headless rd=true" in text
            for kind, text in runs.items():
                kotlin = kind not in ("csharp", "reference")
                verify(text, backend, "kotlin" if kotlin else "csharp")
                assert f"--render-thread {mode}" in text.splitlines()[0]
                if kotlin:
                    assert {"instance_create=1", "instance_free=1", "instances_alive=0"} <= set(text.split())
            print(backend, mode, "5 x 36 rows matched")
subprocess.run([sys.executable, "-B", root / "parity/clip-hover/verify_packed.py", here], check=True)
