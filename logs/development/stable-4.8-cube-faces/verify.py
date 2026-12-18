"""Replay cube, existing texture transfers, signed export receipts and restored drag frames."""
from pathlib import Path
from zipfile import ZipFile
import sys
import json
import subprocess

if not __debug__:
    raise RuntimeError("Assertions required")
here = Path(__file__).resolve().parent
root = here.parents[2]
sys.path.insert(0, str(root / "parity/texture-async-mip-readback"))
from export_metal import loaded_images
from headless_metal import verify
from mip_contract import check_cube_faces, check_readback_threads, verify_transfers, full_mip_rows

with ZipFile(here / "editor.zip") as control, ZipFile(here / "logs.zip") as products:
    for backend in ("metal", "vulkan"):
        runs = json.loads(control.read(f"{backend}/runs.json"))
        data = json.loads(products.read(f"{backend}/products.json"))
        for language in ("kotlin", "csharp"):
            for mode in ("official", "disabled", "safe", "separate"):
                name = f"{language}-{mode}"
                text = control.read(f"{backend}/{name}.log").decode()
                assert runs[name]["exit"] == 0
                enabled = mode in ("safe", "separate")
                verify(text, enabled, mode=="separate", backend=backend, archived=False)
                if not enabled:
                    assert "CUBE_READBACK" not in text
                    continue
                check_cube_faces(text)
                verify_transfers(text, True)
                assert check_readback_threads(text, mode, 2)["readback_callbacks"] == 318
                assert len(full_mip_rows(text, False, language=="kotlin", integers=True, normalized=True)) == 106
        for mode in ("safe", "separate"):
            for name in ("textures-cs", "debug", "release"):
                text = products.read(f"{backend}/{name}-{mode}.log").decode()
                if name != "textures-cs":
                    loaded_images(text, data[name])
                check_cube_faces(text)
                assert check_readback_threads(text, mode, 2)["readback_callbacks"] == 138
                for damaged in (text.replace("faces=12 changed=6", "faces=12 changed=0"),
                                text.replace("faces=6 changed=0 bytes=340 passed=true", "faces=6 changed=0 bytes=340 passed=false"),
                                text + "\nCUBE_READBACK extra"):
                    try:
                        check_cube_faces(damaged)
                    except ValueError:
                        continue
                    raise AssertionError("damaged cube trace accepted")
        print(backend, "10 device runs, 4 no-device controls", flush=True)
reports = [json.loads((here / name).read_text()) for name in ("macos-export.json", "macos-release-export.json")]
for report, other in (reports, reports[::-1]):
    assert report["other_variant_uuid"] == other["product_dylib_uuid"] != report["product_dylib_uuid"]
    assert report["pck_sha256"] == other["pck_sha256"]
    assert len(report["results"]) == 65 and {r["scene"] for r in report["results"]} == set(report["scenes"])
    assert all(not r["failures"] and r["callables_balanced"] and r["arm64"] and not any(r["cleanup"].values()) for r in report["results"])
subprocess.run([sys.executable, "-B", root / "parity/clip-hover/verify_packed.py", here, "--restored"], check=True)
