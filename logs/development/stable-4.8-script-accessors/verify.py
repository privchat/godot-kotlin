"""Replay the writeback debugger matrix and both export reports without starting Godot."""
from pathlib import Path
import json
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity"))
from debugger_script_accessors import generate

with ZipFile(here / "logs.zip") as z:
    assert z.testzip() is None
    script, cases = generate()
    assert z.read("sa-before/break_store.kt").decode() == z.read("sa-fix/break_store.kt").decode() == script
    assert b"exposes its 'private-in-file' return type 'Packet'" in z.read("sa-before/build-summary.log")
    assert z.read("sa-old/break_store.kt").decode() == script.replace("private class Packet", "internal class Packet")
    assert b'REMOTE_DONE [["12:true:sgsggg"],"headless",0]' in z.read("sa-old/inlineMember.log")
    total = 0
    for name, (case, expected) in cases.items():
        log = z.read("sa-fix/" + name + ".log").decode().splitlines()
        assert "game_exit=0" in log and "receiver_exit=0" in log
        def rows(key):
            prefix = "AUTHORED_CONDITIONS_REMOTE_" + key + " "
            return [json.loads(line[len(prefix):]) for line in log if line.startswith(prefix)]
        assert rows("STACK") == case["expected_full_stacks"]
        assert rows("DONE") == [[case["results"], "headless", 0]]
        for (frame, actual), (target, values) in zip(rows("STOP"), expected, strict=True):
            assert frame == target and all(actual[k] == v for k, v in values.items())
            if frame[2].startswith(("set ", "get ")):
                assert ("this" in actual) == name.endswith("Extension")
                assert "box" not in actual
            total += 1
    assert total == 36 and len(cases) == 4
    assert z.read("sa-main/results.log").count(b"game_exit=0 receiver_exit=0") == 36
    reports = [json.loads(z.read(tag + "-export.json")) for tag in ("macos", "macos-release")]
    assert reports[0]["pck_sha256"] == reports[1]["pck_sha256"]
    assert reports[0]["product_dylib_uuid"] != reports[1]["product_dylib_uuid"]
    for tag, report in zip(("macos", "macos-release"), reports):
        assert len(report["results"]) == len(set(report["scenes"])) == 65 and not report["packed_script_sources"]
        assert all(not r["failures"] and r["callables_balanced"] and not any(r["cleanup"].values()) for r in report["results"])
        for scene in report["scenes"]:
            assert z.read(f"{tag}-product-{scene}.log").rstrip().endswith(b"DEVELOPMENT_EXIT_CODE=0")
print("Verified 4 accessor cases, 36 stops, 36 existing debugger cases and 130 packaged scenes.")
