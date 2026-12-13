"""Shared offline checks for the official C# suite and the two macOS products."""
import hashlib
import json
from zipfile import ZipFile


def verify_products(root, binding):
    cs = json.loads((root / "csharp-reference.json").read_text())
    assert cs["passed"] and cs["editor"]["version"] == "4.8.stable.mono.official.6b1d9928d"
    assert cs["kotlin_runtime"]["unchanged"] and cs["kotlin_runtime"]["deployed_matches_build"]
    assert cs["kotlin_runtime"]["begin"]["deployed_library_sha256"] == binding
    groups = [r for r in cs.values() if isinstance(r, dict) and "passed" in r]
    assert len(groups) == 209 and all(g["passed"] for g in groups)
    probes = {p["scene"]: p for p in cs["probes"]}
    assert len(probes) == len(cs["probes"]) == 36
    with ZipFile(root / "headless.zip") as z:
        assert z.testzip() is None and z.read("official.exit").strip() == b"0"
        assert hashlib.sha256(z.read("csharp_trace_contracts.json")).hexdigest() == cs["trace_contracts_sha256"]
        assert b"none JVM" in z.read("native-only.json")
        for scene, log, marker, _ in json.loads(z.read("probes.json")):
            probe = probes.pop(scene)
            assert probe["comparison_passed"] and probe["trace_results_passed"] and not probe["unexpected_trace_difference"]
            assert probe["csharp_exit"] == 0 and probe["kotlin_passed"] and probe["csharp_passed"]

            def trace(name):
                return [s for s in z.read(name + ".log").decode().splitlines() if s.startswith(marker)]

            pairs = list(zip(trace("csharp-reference-" + scene), trace(log), strict=True))
            assert [a for a, b in pairs if a == b] == probe["same_lines"]
            assert [a for a, b in pairs if a != b] == probe["csharp_only_lines"]
            assert [b for a, b in pairs if a != b] == probe["kotlin_only_lines"]
        assert not probes
        products = {}
        for tag in ("macos", "macos-release"):
            r = products[tag] = json.loads(z.read(tag + "-export.json"))
            assert len(r["results"]) == len(set(r["scenes"])) == 65 and not r["packed_script_sources"]
            assert "export_scalar_probe" in r["scenes"]
            assert all(not row["failures"] and row["callables_balanced"] and not any(row["cleanup"].values()) for row in r["results"])
            for scene in r["scenes"]:
                text = z.read(f"{tag}-product-{scene}.log").decode()
                assert text.rstrip().endswith("DEVELOPMENT_EXIT_CODE=0")
                if scene == "export_scalar_probe":
                    assert "EXPORT_SCALAR_RESULT failures=0" in text
            assert r["product_dylib_sha256"] in z.read("artifacts.log").decode()
        assert products["macos"]["pck_sha256"] == products["macos-release"]["pck_sha256"]
        assert products["macos"]["product_dylib_uuid"] != products["macos-release"]["product_dylib_uuid"]
    print("Verified 36 paired probes, 209 groups and 130 packaged scenes.")
