"""Check Inspector interactions, runtime deserialization, paired traces and export archives offline."""
from io import BytesIO
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image

root = Path(sys.argv[1])
keys = ("looks", "strictLooks", "squad", "strictSquad")
native_steps = (("button", 1), ("button_undo", 0), ("button_redo", 1), ("button_restored", 0))
edits = (("empty", 3), ("undo", 0), ("redo", 3), ("partial", 3), ("filled", 3))
quiet = "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0"


def clean(z, name):
    log = z.read(name + ".log").decode()
    assert log.rstrip().endswith("[exit 0]") and "ERROR:" not in log and "leaked at exit" not in log
    return log


with ZipFile(root / "inspector.zip") as z:
    assert z.testzip() is None
    for prefix in ("prior/", "current/"):
        report = json.loads(z.read(prefix + "result.json"))
        for lang in ("kotlin", "csharp"):
            for window in ([False, True] if prefix == "current/" else [False]):
                name = lang + ("-window" if window else "")
                log = clean(z, prefix + name)
                assert report[name]["passed"] and "SLOTS_RESULT failures=0" in log
                if window:
                    assert quiet in log and "Metal " in log and "Forward Mobile" in log
                else:
                    assert "official.6b1d9928d" in log
                expected = []
                for cases in ([native_steps, edits] if window else [edits]):
                    for key in keys:
                        for step, size in cases:
                            warn = prefix == "current/" and lang == "kotlin" and key.startswith("strict") and size and step != "filled"
                            expected.append(f"SLOTS key={key} step={step} size={size} warning={str(bool(warn)).lower()} ok=true")
                assert [s for s in log.splitlines() if s.startswith("SLOTS ")] == expected == report[name]["trace"]
            reload_log = clean(z, prefix + lang + "-reload")
            assert "SLOTS_RELOAD_RESULT passed=true" in reload_log
            if lang == "kotlin":
                assert "prop_set_fail=2 " in reload_log and "instances_alive=0 " in reload_log
            expected = []
            for invalid in (True, False):
                file = "incomplete" if invalid else "filled"
                scene = z.read(prefix + lang + "-" + file + ".tscn").decode()
                for key in keys:
                    line, = [v for v in scene.splitlines() if v.startswith(key + " = ")]
                    assert ("null" in line) == invalid
                    size = 0 if invalid and lang == "kotlin" and key.startswith("strict") else 3
                    expected.append(f"SLOTS_RELOAD invalid={str(invalid).lower()} key={key} size={size} ok=true")
            assert [s for s in reload_log.splitlines() if s.startswith("SLOTS_RELOAD ")] == expected
    assert z.read("attempts/round1/kotlin.log").decode().splitlines().count("SLOTS_FAIL undo") == 2
    for key in ("strictLooks", "strictSquad"):
        data = z.read("current/" + key + ".png")
        assert data == (root / (key + ".png")).read_bytes()
        image = Image.open(BytesIO(data)).convert("RGB")
        assert image.width > 100 and image.height > 20 and max(image.getextrema()[0]) > 128
        assert "SLOTS_RECT " + key in z.read("current/kotlin-window.log").decode()

cs = json.loads((root / "csharp-reference.json").read_text())
assert cs["passed"] and cs["editor"]["version"] == "4.8.stable.mono.official.6b1d9928d"
assert cs["kotlin_runtime"]["unchanged"] and cs["kotlin_runtime"]["deployed_matches_build"]
assert cs["kotlin_runtime"]["begin"]["deployed_library_sha256"] == report["binding"]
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
        assert "null_slot_probe" in r["scenes"]
        assert all(not row["failures"] and row["callables_balanced"] and not any(row["cleanup"].values()) for row in r["results"])
        for scene in r["scenes"]:
            text = z.read(f"{tag}-product-{scene}.log").decode()
            assert text.rstrip().endswith("DEVELOPMENT_EXIT_CODE=0")
            if scene == "null_slot_probe":
                assert "NULL_SLOT_RESULT failures=0" in text
        assert r["product_dylib_sha256"] in z.read("artifacts.log").decode()
    assert products["macos"]["pck_sha256"] == products["macos-release"]["pck_sha256"]
    assert products["macos"]["product_dylib_uuid"] != products["macos-release"]["product_dylib_uuid"]
print("Verified Inspector edits, undo/redo, scene reloads, 36 paired probes, 209 groups and 130 packaged scenes.")
