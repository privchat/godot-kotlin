"""Replay the computed member debugger matrix and both export reports without starting Godot."""
from pathlib import Path
import json
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity"))
from debugger_typed_getters import generate

with ZipFile(here / "logs.zip") as z:
    assert z.testzip() is None
    script, cases = generate()
    for folder in ("typed-before", "typed-after", "typed-fix"):
        assert z.read(folder + "/break_store.kt").decode() == script
        bridge = z.read(folder + "/generated.kt")
        for field in ("initialized", "annotated", "inferred", "inner", "outer"):
            assert (("kotlinDebug_BreakStore_" + field + "(").encode() in bridge) == (folder == "typed-before")
    for folder, trace in (("typed-before", "aigofiaifaigaigof"), ("typed-after", "aigof")):
        data = z.read(folder + "/nested.log").decode()
        assert data.count("REMOTE_STACK ") == 1
        assert 'REMOTE_STACK [3,"res://scripts/break_store.kt",39,"kotlin_computed"]' in data
        assert f'REMOTE_DONE [["17:{trace}"],"headless",0]' in data
    total = 0
    for name, (case, expected) in cases.items():
        log = z.read("typed-fix/" + name + ".log").decode().splitlines()
        assert "game_exit=0" in log and "receiver_exit=0" in log
        def rows(key):
            prefix = "AUTHORED_CONDITIONS_REMOTE_" + key + " "
            return [json.loads(line[len(prefix):]) for line in log if line.startswith(prefix)]
        assert rows("STACK") == case["expected_full_stacks"]
        assert rows("DONE") == [[case["results"], "headless", 0]]
        for (frame, actual), (target, values) in zip(rows("STOP"), expected, strict=True):
            assert frame == target and all(actual[k] == v for k, v in values.items())
            total += 1
    assert total == 3 and len(cases) == 1
    assert z.read("typed-main/results.log").count(b"game_exit=0 receiver_exit=0") == 36
    reports = [json.loads(z.read(tag + "-export.json")) for tag in ("macos", "macos-release")]
    assert reports[0]["pck_sha256"] == reports[1]["pck_sha256"]
    assert reports[0]["product_dylib_uuid"] != reports[1]["product_dylib_uuid"]
    for tag, report in zip(("macos", "macos-release"), reports):
        assert len(report["results"]) == len(set(report["scenes"])) == 65 and not report["packed_script_sources"]
        assert all(not r["failures"] and r["callables_balanced"] and not any(r["cleanup"].values()) for r in report["results"])
        for scene in report["scenes"]:
            assert z.read(f"{tag}-product-{scene}.log").rstrip().endswith(b"DEVELOPMENT_EXIT_CODE=0")
print("Verified nested getters, 3 stops, 36 existing debugger cases and 130 packaged scenes.")
