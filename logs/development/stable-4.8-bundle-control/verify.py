from pathlib import Path
import json
import sys
from zipfile import ZipFile

if not __debug__:
    raise RuntimeError("Assertions required")
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity/texture-async-mip-readback"))
from bundle_control import verify_control

with ZipFile(here / "logs.zip") as z:
    def read(key, attempt=5):
        return z.read(f"bundle-control-{attempt}/{key}").decode()

    products = json.loads(read("products.json"))
    assert products["debug"]["pck_sha256"] == products["release"]["pck_sha256"]
    assert products["debug"]["library_uuid"] != products["release"]["library_uuid"]
    for variant, manifest in [("debug", "macos-export.json"), ("release", "macos-release-export.json")]:
        official = json.loads((here / manifest).read_text())
        other = products["release" if variant == "debug" else "debug"]
        assert official["other_variant_uuid"] == other["library_uuid"]
        assert official["pck_sha256"] == official["other_variant_pck_sha256"]
        entry = products[variant]
        assert entry["passed"] and entry["library_uuid"] == official["product_dylib_uuid"]
        assert entry["deployed_sha256"] == official["deployed_dylib_sha256"]
        assert len(official["results"]) == len(set(official["scenes"])) == 65
        assert {r["scene"] for r in official["results"]} == set(official["scenes"])
        for row in official["results"]:
            assert row["failures"] == 0 and row["callables_balanced"] and row["arm64"]
            assert not any(row["cleanup"].values())
        for mode in ("safe", "separate"):
            name = f"{variant}-{mode}.log"
            assert "payload@20,30->49,40" in read(name, 1)
            assert "PROBE_CLEANUP scene=" not in read(name, 1)
            assert ("instances_alive=2" if variant == "debug" else "[exit -11]") in read(name, 2)
            text = read(name)
            verify_control(text, mode, entry)
            print(variant, mode, "65 official scenes per variant, headless display rejected, 19 released")
