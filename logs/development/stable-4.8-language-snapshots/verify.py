"""Cross-check callback payloads, device cleanup, loaded binaries and stock exports."""
import json
import sys
from pathlib import Path
from zipfile import ZipFile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity/texture-async-mip-readback"))
from export_metal import check, compute_rows, language_snapshots, loaded_images


def trace(text, kotlin, calls=0):
    assert "[exit 0]" in text and "ERROR:" not in text and "leaked" not in text
    if kotlin:
        for key in ("conn_open", "conn_live", "conn_handout_live", "cb_held_live", "instances_alive"):
            assert key + "=0" in text.split()
        assert f"conn_calls={calls}" in text.split()
    return compute_rows(text, kotlin) + language_snapshots(text)


with ZipFile(here / "logs.zip") as z:
    assert z.testzip() is None
    def read(path):
        return z.read(path + ".log").decode()
    for language in ("managed", "kotlin"):
        text = read("lang-controls/" + language + "-official")
        assert "[exit 0]" in text and "official.6b1d9928d" in text
        assert "SNAPSHOT_NO_RENDERER capture_refused=true empty=true" in text
        assert "LOCAL_DEVICE_NO_RENDERER unavailable=true close_refused=true" in text
    products = json.loads(z.read("lang-products/products.json"))
    assert products["debug"]["library_uuid"] != products["release"]["library_uuid"]
    assert products["debug"]["pck_sha256"] == products["release"]["pck_sha256"]
    for variant, tag in (("debug", "macos"), ("release", "macos-release")):
        entry = products[variant]
        stock = json.loads(z.read(tag + "-export.json"))
        assert entry["passed"] and entry["artifact_matches"] and entry["signature_exit"] == 0
        assert entry["library_uuid"] == stock["product_dylib_uuid"]
        assert entry["deployed_sha256"] == stock["deployed_dylib_sha256"]
        assert len(stock["results"]) == len(set(stock["scenes"])) == 65 and not stock["packed_script_sources"]
        for result, scene in zip(stock["results"], stock["scenes"], strict=True):
            assert not result["failures"] and result["callables_balanced"] and not any(result["cleanup"].values())
            assert read(tag + "-product-" + scene).rstrip().endswith("DEVELOPMENT_EXIT_CODE=0")
        for mode in ("disabled", "safe", "separate"):
            text = read("lang-products/" + variant + "-" + mode)
            loaded_images(text, entry)
            rows = check(text, variant, mode)
            if mode == "disabled":
                assert not rows and "LANGUAGE_SNAPSHOT" not in text
                continue
            ref = trace(read("lang-controls/cs-" + mode), False)
            assert trace(read("lang-products/cs-" + mode), False) == ref
            assert trace(read("lang-controls/kt-" + mode), True, 13) == ref
            assert trace(text, True, 34) == ref
print("Verified 130 official scenes, two no-device controls, 8 Kotlin editor and 16 packaged callback snapshots.")
