"""Replay the computed member debugger matrix and both export reports without starting Godot."""
from pathlib import Path
import json
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity"))
from debugger_mixed_accessors import generate

with ZipFile(here / "logs.zip") as z:
    assert z.testzip() is None
    script, cases = generate()
    assert b"outside the script-class subset" in z.read("mixed-before/build.log")
    assert z.read("mixed-after/published.log").count(b"REMOTE_STACK ") == 1
    assert z.read("mixed-fix/emptyGeneric.log").count(b"REMOTE_STACK ") == 1
    assert z.read("mixed-final/break_store.kt").decode() == script
    assert z.read("mixed-fix/break_store.kt").decode() == script
    reject = z.read("reject/reject.log")
    assert b"supported on export accessors" in reject and reject.rstrip().endswith(b"exit=1")
    total = 0
    for name, (case, expected) in cases.items():
        log = z.read("mixed-final/" + name + ".log").decode().splitlines()
        assert "game_exit=0" in log and "receiver_exit=0" in log
        def rows(key):
            prefix = "AUTHORED_CONDITIONS_REMOTE_" + key + " "
            return [json.loads(line[len(prefix):]) for line in log if line.startswith(prefix)]
        assert rows("STACK") == case["expected_full_stacks"]
        assert rows("DONE") == [[case["results"], "headless", 0]]
        for (frame, actual), (target, values) in zip(rows("STOP"), expected, strict=True):
            assert frame == target and all(actual[k] == v for k, v in values.items())
            total += 1
    assert total == 14 and len(cases) == 7
    assert b"ENGINE_ACCESSOR_DEBUG_CONTRACT game_exit=0 stops=5" in z.read("mixed-main-engine_accessors.result")
    assert b"AUTHOR_TERMINAL_WATCH_CONTRACT game_exit=0 stops=3 watches=47" in z.read("mixed-main-member_watches.result")
    terminal = z.read("mixed-main-terminal.log").decode().splitlines()
    assert terminal[-1] == "exit=0" and not any("ERROR:" in line for line in terminal)
    assert [s.rstrip() for s in terminal if s.startswith("debug>")] == [
        "debug> <active getter>", "debug>", "debug>", "debug> 12", "debug> gg", "debug> ANSWER 12:gg"]
    reports = [json.loads(z.read(tag + "-export.json")) for tag in ("macos", "macos-release")]
    assert reports[0]["pck_sha256"] == reports[1]["pck_sha256"]
    assert reports[0]["product_dylib_uuid"] != reports[1]["product_dylib_uuid"]
    for tag, report in zip(("macos", "macos-release"), reports):
        assert len(report["results"]) == len(set(report["scenes"])) == 65 and not report["packed_script_sources"]
        assert all(not r["failures"] and r["callables_balanced"] and not any(r["cleanup"].values()) for r in report["results"])
        for scene in report["scenes"]:
            assert z.read(f"{tag}-product-{scene}.log").rstrip().endswith(b"DEVELOPMENT_EXIT_CODE=0")
print("Verified regression, 14 mixed getter stops, 5 engine accessor stops and 130 exported scenes.")
