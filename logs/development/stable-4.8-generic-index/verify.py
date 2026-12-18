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
    assert z.read("before/break_store.kt") == z.read("generic-final/break_store.kt")
    red = z.read("before/minus_long.log")
    assert b'REMOTE_DONE [["9:202:cdp","15:206:ogxps","15:316:rcagzps"],"headless",0]' in red
    assert any(b'REMOTE_STOP ' in line and b'"continuationTrace":"rcagzp"' in line and
               b'"observed":200' in line for line in red.splitlines())
    total = 0
    for mode, path in (("inline", "inline-final"), ("generic-inline", "generic-final"), ("reified-set", "setter-final")):
        assert z.read(path + "/build.log").count(b"game_exit=0 receiver_exit=0") == 30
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
    assert total == 720
    assert b"getter=false types=[null, null]" in z.read("ir.txt")
    for name in ("Getter.log", "standalone.log"):
        assert b"NoSuchElementException: List is empty" in z.read(name)
    assert b"compilation failed" not in z.read("Setter.log")
    print("90 remote cases, 720 stops, stale pre-fix caller reproduced")
reports = [json.loads((here / name).read_text()) for name in ("macos-export.json", "macos-release-export.json")]
for report, other in (reports, reports[::-1]):
    assert report["other_variant_uuid"] == other["product_dylib_uuid"] != report["product_dylib_uuid"]
    assert report["pck_sha256"] == other["pck_sha256"]
    assert len(report["results"]) == 65 and {r["scene"] for r in report["results"]} == set(report["scenes"])
    assert all(not r["failures"] and r["callables_balanced"] and r["arm64"] and not any(r["cleanup"].values()) for r in report["results"])
    print(report["preset"], len(report["results"]), report["product_dylib_uuid"])
