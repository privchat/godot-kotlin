"""Offline replay of the scalar Inspector and packaged runtime evidence."""
from io import BytesIO
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image

root = Path(sys.argv[1])
defaults = dict(lives=3, speed=10, stance=1, count=4)
inputs = dict(lives=4294967296, speed=101, stance=3, count=4294967296)
corrected = dict(lives=-2147483648, speed=100, stance=2, count=4294967296)
quiet = "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0"


def clean(z, name):
    log = z.read(name + ".log").decode()
    assert log.rstrip().endswith("[exit 0]") and "ERROR:" not in log and "leaked at exit" not in log
    return log


def edits(key, window):
    for step in ("initial", "write", "undo", "redo"):
        yield step, key, (inputs if step in ("write", "redo") else defaults)[key]
    if window:
        for step in ("revert", "revert_undo", "revert_redo"):
            yield step, key, (inputs if step == "revert_undo" else defaults)[key]


def overrides(scene):
    return {k: int(v) for k, _, v in (line.partition(" = ") for line in scene.splitlines()) if k in defaults}


with ZipFile(root / "inspector.zip") as z:
    assert z.testzip() is None
    for prefix in ("prior/", "current/"):
        report = json.loads(z.read(prefix + "result.json"))
        current = prefix == "current/"
        for lang in ("csharp", "kotlin"):
            kt = lang == "kotlin"
            for window in ([False, True] if current else [False]):
                name = lang + ("-window" if window else "")
                log = clean(z, prefix + name)
                assert report[name]["passed"] and report[name]["exit"] == 0 and "SCALAR_RESULT failures=0" in log
                steps = [item for key in defaults for item in edits(key, window)]
                if window:
                    assert quiet in log and "Metal " in log
                    assert not overrides(z.read(prefix + name + "-reverted.tscn").decode())
                    steps.extend(("before_save", k, v) for k, v in defaults.items())
                if current and kt:
                    for domain in ("flags -128:127", "tier -32768:32767", "mask 0:4294967295", "big 0:9223372036854775807"):
                        assert "DOMAIN " + domain in log
                steps.extend(("corrected", k, v) for k, v in corrected.items())
                expected = []
                for step, k, v in steps:
                    warn = current and kt and k in ("lives", "stance") and v == inputs[k]
                    expected.append(f"SCALAR key={k} step={step} value={v} warning={str(warn).lower()} ok=true")
                assert expected == report[name]["trace"] == [s for s in log.splitlines() if s.startswith("SCALAR ")]
            reload_log = clean(z, prefix + lang + "-reload")
            assert "SCALAR_RELOAD_RESULT passed=true" in reload_log
            if kt:
                assert "prop_set_fail=2 " in reload_log and "instances_alive=0 " in reload_log
            expected = []
            for scene, values in (("invalid", inputs), ("corrected", corrected)):
                assert overrides(z.read(prefix + lang + "-" + scene + ".tscn").decode()) == values
                actual = values if scene == "corrected" else dict(inputs, lives=3 if kt else 0, stance=1 if kt else 3)
                for key in ("lives", "speed", "count", "stance"):
                    v = actual[key]
                    field = ("IDLE", "GUARD", "CHARGE", "3")[v] if key == "stance" else str(v)
                    expected.append(f"SCALAR_RELOAD scene={scene} key={key} value={v} field={field} ok=true")
            assert expected == [s for s in reload_log.splitlines() if s.startswith("SCALAR_RELOAD ")]
    for key in ("lives", "stance"):
        data = z.read("current/" + key + ".png")
        image = Image.open(BytesIO(data)).convert("RGB")
        assert image.width > 100 and image.height > 20 and image.getextrema()[0][1] > 128
        assert "SCALAR_RECT " + key in z.read("current/kotlin-window.log").decode()
    print("Inspector, native revert and runtime reloads verified.")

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
print("Verified Inspector edits, undo/redo, scene reloads, 36 paired probes, 209 groups and 130 packaged scenes.")
