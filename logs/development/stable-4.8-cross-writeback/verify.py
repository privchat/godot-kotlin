"""Replay the writeback debugger matrix and both export reports without starting Godot."""
from pathlib import Path
import json
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity"))
from debugger_external_board import split_sources

with ZipFile(here / "logs.zip") as z:
    assert z.testzip() is None
    for path in ("cross-before", "cross-after", "cross-both"):
        script, board, cases = split_sources(path == "cross-both")
        assert z.read(path + "/break_store.kt").decode() == script
        assert z.read(path + "/board.kt").decode() == board
    red = z.read("cross-before/recheck.log")
    assert b'REMOTE_DONE [["9:202:cdp","15:206:ogxps","15:316:rcagzps"],"headless",0]' in red
    assert b'REMOTE_STACK [3,' in red and b'REMOTE_STACK [6,' not in red
    total = 0
    for path in ("cross-after", "cross-both"):
        _, _, cases = split_sources(path == "cross-both")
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
                if values.get("value") is not None:
                    assert type(actual["value"]) is (float if name.endswith(("_float", "_double")) else int)
                    assert "observed" not in actual and "mode" not in actual
                total += 1
    assert total == 480 and len(cases) == 30
    assert z.read("cross-main/results.log").count(b"game_exit=0 receiver_exit=0") == 19
    reports = [json.loads(z.read(tag + "-export.json")) for tag in ("macos", "macos-release")]
    assert reports[0]["pck_sha256"] == reports[1]["pck_sha256"]
    assert reports[0]["product_dylib_uuid"] != reports[1]["product_dylib_uuid"]
    for tag, report in zip(("macos", "macos-release"), reports):
        assert len(report["results"]) == len(set(report["scenes"])) == 65 and not report["packed_script_sources"]
        assert all(not r["failures"] and r["callables_balanced"] and not any(r["cleanup"].values()) for r in report["results"])
        for scene in report["scenes"]:
            assert z.read(f"{tag}-product-{scene}.log").rstrip().endswith(b"DEVELOPMENT_EXIT_CODE=0")
print("Verified 60 writeback cases, 480 stops, 19 existing debugger cases and 130 packaged scenes.")
