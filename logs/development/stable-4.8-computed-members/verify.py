"""Replay the computed member debugger matrix and both export reports without starting Godot."""
from pathlib import Path
import json
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity"))
from debugger_computed_members import generate

with ZipFile(here / "logs.zip") as z:
    assert z.testzip() is None
    script, cases = generate()
    assert z.read("computed-before/break_store.kt").decode() == z.read("computed-after/break_store.kt").decode() == script
    assert b"outside the script-class subset" in z.read("computed-before/build-summary.log")
    assert z.read("computed-unannotated/break_store.kt").decode() == script.replace('@Suppress("unused")', '// annotation omitted')
    assert b'REMOTE_DONE [["17:aiifaigaigofgifaigaigofofifaigaigof"],"headless",0]' in z.read("computed-unannotated/nested.log")
    total = 0
    for name, (case, expected) in cases.items():
        log = z.read("computed-after/" + name + ".log").decode().splitlines()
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
    assert z.read("computed-main/results.log").count(b"game_exit=0 receiver_exit=0") == 36
    for folder in ("computed-red", "computed-main"):
        data = z.read(folder + "/property-accessor-transfer-continuations.log")
        assert b'REMOTE_DONE [["33:7:33:agr","-1:7:33:atr"],"headless",0]' in data
    reports = [json.loads(z.read(tag + "-export.json")) for tag in ("macos", "macos-release")]
    assert reports[0]["pck_sha256"] == reports[1]["pck_sha256"]
    assert reports[0]["product_dylib_uuid"] != reports[1]["product_dylib_uuid"]
    for tag, report in zip(("macos", "macos-release"), reports):
        assert len(report["results"]) == len(set(report["scenes"])) == 65 and not report["packed_script_sources"]
        assert all(not r["failures"] and r["callables_balanced"] and not any(r["cleanup"].values()) for r in report["results"])
        for scene in report["scenes"]:
            assert z.read(f"{tag}-product-{scene}.log").rstrip().endswith(b"DEVELOPMENT_EXIT_CODE=0")
print("Verified nested getters, 3 stops, 36 existing debugger cases and 130 packaged scenes.")
