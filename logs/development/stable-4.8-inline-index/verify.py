"""Replay the writeback debugger matrix and both export reports without starting Godot."""
from pathlib import Path
import json
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity"))
from debugger_board_modes import generate

with ZipFile(here / "logs.zip") as z:
    assert z.testzip() is None
    assert z.read("inline-before/break_store.kt") == z.read("inline-fixed/break_store.kt")
    red = z.read("inline-before/minus_long.log")
    assert b'REMOTE_DONE [["9:202:cdp","15:206:ogxps","15:316:rcagzps"],"headless",0]' in red
    assert any(b'REMOTE_STOP ' in line and b'"continuationTrace":"rcagzp"' in line and
               b'"observed":200' in line for line in red.splitlines())
    total = 0
    for mode in ("inline", "direct", "direct-inline"):
        path = mode + "-fixed"
        caller, extra, cases = generate(mode)
        assert len(cases) == 30
        for filename, content in {"break_store.kt": caller, **extra}.items():
            assert z.read(path + "/" + filename).decode() == content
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
    assert total == 660 and len(cases) == 30
    assert z.read("inline-main/results.log").count(b"game_exit=0 receiver_exit=0") == 19
    reports = [json.loads(z.read(tag + "-export.json")) for tag in ("macos", "macos-release")]
    assert reports[0]["pck_sha256"] == reports[1]["pck_sha256"]
    assert reports[0]["product_dylib_uuid"] != reports[1]["product_dylib_uuid"]
    for tag, report in zip(("macos", "macos-release"), reports):
        assert len(report["results"]) == len(set(report["scenes"])) == 65 and not report["packed_script_sources"]
        assert all(not r["failures"] and r["callables_balanced"] and not any(r["cleanup"].values()) for r in report["results"])
        for scene in report["scenes"]:
            assert z.read(f"{tag}-product-{scene}.log").rstrip().endswith(b"DEVELOPMENT_EXIT_CODE=0")
print("Verified 90 writeback cases, 660 stops, 19 existing debugger cases and 130 packaged scenes.")
