"""Offline audit of the shared method-callable fixtures, export logs and passive Metal frames."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image

root = Path(sys.argv[1])
cs = json.loads((root / "csharp-reference.json").read_text())
assert cs["passed"] and cs["kotlin_runtime"]["unchanged"] and cs["kotlin_runtime"]["deployed_matches_build"]
assert cs["editor"]["version"] == "4.8.stable.mono.official.6b1d9928d"
assert cs["provenance"]["published_digest"] == "sha256:" + cs["provenance"]["local_sha256"]
groups = [r for r in cs.values() if isinstance(r, dict) and "passed" in r]
assert len(groups) == 209 and all(g["passed"] for g in groups)
probes = {p["scene"]: p for p in cs["probes"]}
assert len(probes) == len(cs["probes"]) == 36
dup = "OWN_LANG_DUP second=31 explicit=1 args=1 valid=true"
calls = "OWN_LANG_CALLS hits=13 fresh=true remaining=0"
desktop = "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0"


def ledger(text, n):
    fields = text.split(" conn[")[1].split("]", 1)[0].split()
    for field in ("conn_created", "conn_engine_freed", "conn_handouts", "conn_handout_drops"):
        assert fields.count(f"{field}={n}") == 1, field
    assert "conn_live=0" in fields and "conn_handout_live=0" in fields


def packed(scene, log):
    assert log.rstrip().endswith("DEVELOPMENT_EXIT_CODE=0")
    if scene == "signal_ownership_probe":
        assert dup in log and calls in log
        assert log.count("is already connected to given callable") == 4
        assert "PROBE_CLEANUP scene=signal_ownership_probe failures=0" in log


with ZipFile(root / "headless.zip") as z:
    assert z.testzip() is None
    assert hashlib.sha256(z.read("csharp_trace_contracts.json")).hexdigest() == cs["trace_contracts_sha256"]
    assert b"none JVM" in z.read("native-only.json")
    assert b"OWN_LANG_DUP second=0 explicit=2 args=0 valid=true" in z.read("before/signal-ownership-probe.log")
    life = z.read("lifetime.log").decode()
    assert "METHOD_LIFETIME passed=true lookups=512 released=true" in life
    ledger(life, 4)
    for scene, log, prefix, _ in json.loads(z.read("probes.json")):
        probe = probes.pop(scene)
        assert probe["comparison_passed"] and probe["trace_results_passed"] and not probe["unexpected_trace_difference"]
        assert probe["csharp_exit"] == 0 and probe["kotlin_passed"] and probe["csharp_passed"]
        def trace(name):
            return [s for s in z.read(name).decode().splitlines() if s.startswith(prefix)]
        pairs = list(zip(trace("csharp-reference-" + scene + ".log"), trace(log + ".log"), strict=True))
        assert [a for a, b in pairs if a == b] == probe["same_lines"]
        assert [a for a, b in pairs if a != b] == probe["csharp_only_lines"]
        assert [b for a, b in pairs if a != b] == probe["kotlin_only_lines"]
        if scene == "signal_ownership_probe":
            assert pairs.count((dup, dup)) == pairs.count((calls, calls)) == 1
            assert probe["kotlin_only_lines"] == ["OWN_EVENT_BASELINE connections=0 middleman=false"]
    assert not probes
    products = {}
    for tag in ("macos", "macos-release"):
        r = products[tag] = json.loads(z.read(tag + "-export.json"))
        assert len(r["results"]) == len(set(r["scenes"])) == 65 and not r["packed_script_sources"]
        assert "signal_ownership_probe" in r["scenes"]
        assert all(not row["failures"] and row["callables_balanced"] and not any(row["cleanup"].values()) for row in r["results"])
        for scene in r["scenes"]:
            packed(scene, z.read(f"{tag}-product-{scene}.log").decode())
        assert r["product_dylib_sha256"] in z.read("artifacts.log").decode()
    assert products["macos"]["pck_sha256"] == products["macos-release"]["pck_sha256"]
    assert products["macos"]["product_dylib_uuid"] != products["macos-release"]["product_dylib_uuid"]

stages = {"single": (10, 0), "pair": (20, 10), "other": (20, 20), "none": (20, 20), "once": (30, 20)}
expected = [f"METHOD_UI step={k} hits={v}" for k, v in stages.items()] + ["METHOD_UI_RESULT passed=true released=true"]
colors = [(0, 255, 0), (255, 255, 0), (0, 0, 255), (0, 0, 0), (255, 0, 0)]


def check_trace(log):
    assert [s for s in log.splitlines() if s.startswith("METHOD_UI")] == expected
    assert "ERROR:" not in log and "leaked at exit" not in log


with ZipFile(root / "windows.zip") as z, ZipFile(root / "apps.zip") as apps:
    assert z.testzip() is None and apps.testzip() is None
    ui = json.loads(z.read("result.json"))
    result = json.loads(apps.read("result.json"))
    assert result == json.loads((root / "apps.json").read_text())
    assert result["passed"] and result["pck_matches"] and result["distinct_uuids"]
    assert ui["passed"] and ui["kotlin_dylib_sha256"] == cs["kotlin_runtime"]["begin"]["deployed_library_sha256"]
    for language in ("kotlin", "csharp"):
        assert ui["official_headless"][language]["passed"]
        check_trace(z.read("official-" + language + ".log").decode())
    for backend in ("mobile", "forward_plus"):
        for mode in ("safe", "separate"):
            key = backend + "-" + mode
            name = mode + "-csharp-" + backend
            refs = ui["runs"][name]["screenshots"]
            for language in ("kotlin", "csharp"):
                folder = mode + "-" + language + "-" + backend
                log = z.read(folder + "/engine.log").decode()
                check_trace(log)
                assert desktop in log and "Metal " in log and f"--render-thread {mode}" in log
                if language == "kotlin":
                    ledger(log, 2)
                for file, digest in refs.items():
                    assert hashlib.sha256(z.read(folder + "/" + file)).hexdigest() == digest
            for variant, tag in (("debug", "macos"), ("release", "macos-release")):
                product = result["products"][variant]
                assert product["library_uuid"] == products[tag]["product_dylib_uuid"]
                assert product["signature_exit"] == product["export_exit"] == 0 and product["launch"]["passed"]
                assert product["rebind"][key]["passed"] and product["callback"][key]["passed"]
                base = variant + "-callback-" + key
                launcher = apps.read(base + "-launcher.log").decode()
                assert desktop in launcher and "PASSIVE_LAUNCHSERVICES registered=true window=true" in launcher
                assert f"--render-thread {mode}" in launcher and f"--rendering-method {backend}" in launcher
                log = apps.read(base + "-app.log").decode()
                check_trace(log)
                assert "PROBE_CLEANUP scene=method_callback_probe failures=0" in log
                assert "PROBE_REQUEST channel=argv scene=method_callback_probe" in log
                verdict = json.loads(apps.read(base + "-probe-result.json"))
                assert verdict["callables_balanced"] and len(verdict["cleanup"]) == 7 and not any(verdict["cleanup"].values())
                for step, color in zip(stages, colors, strict=True):
                    ref = Image.open(BytesIO(z.read(name + "/" + step + ".png"))).convert("RGB")
                    image = Image.open(BytesIO(apps.read(base + "-" + step + ".png"))).convert("RGB")
                    assert ref.size == (480, 260) and image.size == (960, 540)
                    assert image.crop((200, 32, 360, 160)).getcolors() == [(160 * 128, color)]
                    assert ref.tobytes() == image.crop((0, 0, 480, 260)).tobytes()
                    for box in ((480, 0, 960, 260), (0, 260, 960, 540)):
                        area = image.crop(box)
                        assert area.getcolors() == [(area.width * area.height, ref.getpixel((479, 259)))]
print("Verified method identity, release, 36 paired probes, 209 groups, 130 packaged scenes and 80 method frames.")
