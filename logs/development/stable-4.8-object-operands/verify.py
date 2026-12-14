"""Replay the writeback debugger matrix and both export reports without starting Godot."""
from pathlib import Path
import json
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity"))
from debugger_object_assignments import generate as assignment
from debugger_object_writebacks import generate as writeback

with ZipFile(here / "logs.zip") as z:
    assert z.testzip() is None
    for path in ("obj-before", "obj-after"):
        assert z.read(path + "/break_store.kt") == z.read("obj-final/break_store.kt")
    red = z.read("obj-before/PrivateRequired.log")
    assert b'REMOTE_DONE [["10:vvvvv"],"headless",0]' in red and b"REMOTE_STACK " not in red
    assert b'REMOTE_STACK [6,"res://scripts/break_store.kt",6,"plusAssign","res://scripts/break_store.kt",29,' in z.read("obj-after/PrivateRequired.log")
    total = 0
    for path, generator in (("obj-final", assignment), ("obj-write-final", writeback)):
        caller, cases = generator()
        assert len(cases) == (4 if generator is assignment else 30)
        assert z.read(path + "/break_store.kt").decode() == caller
        for name, (case, expected) in cases.items():
            log = z.read(path + "/" + name + ".log").decode().splitlines()
            assert "game_exit=0" in log and "receiver_exit=0" in log
            def rows(key):
                prefix = "AUTHORED_CONDITIONS_REMOTE_" + key + " "
                return [json.loads(line[len(prefix):]) for line in log if line.startswith(prefix)]
            assert rows("STACK") == case["expected_full_stacks"]
            assert rows("DONE") == [[case["results"], "headless", 0]]
            for (frame, actual), (target, values) in zip(rows("STOP"), expected, strict=True):
                assert frame == target and all(actual.get(k) == v for k, v in values.items())
                if generator is assignment or values.get("value") is not None:
                    assert "value" in actual and "observed" not in actual and "mode" not in actual
                total += 1
    assert total == 300 and len(cases) == 30
    assert z.read("obj-main/results.log").count(b"game_exit=0 receiver_exit=0") == 23
    reports = [json.loads(z.read(tag + "-export.json")) for tag in ("macos", "macos-release")]
    assert reports[0]["pck_sha256"] == reports[1]["pck_sha256"]
    assert reports[0]["product_dylib_uuid"] != reports[1]["product_dylib_uuid"]
    for tag, report in zip(("macos", "macos-release"), reports):
        assert len(report["results"]) == len(set(report["scenes"])) == 65 and not report["packed_script_sources"]
        assert all(not r["failures"] and r["callables_balanced"] and not any(r["cleanup"].values()) for r in report["results"])
        for scene in report["scenes"]:
            assert z.read(f"{tag}-product-{scene}.log").rstrip().endswith(b"DEVELOPMENT_EXIT_CODE=0")
print("Verified 34 object cases, 300 stops, 23 existing debugger cases and 130 packaged scenes.")
