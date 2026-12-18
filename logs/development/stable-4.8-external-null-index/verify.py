"""Replay the writeback debugger matrix and the pre-fix failure without starting Godot."""
from pathlib import Path
import json
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity"))
from debugger_board_modes import generate

with ZipFile(here / "logs.zip") as z:
    assert z.testzip() is None
    for name in ("break_store.kt", "board.kt"):
        assert z.read("before/" + name) == z.read("text/" + name)
    assert b"NoSuchElementException: List is empty" in z.read("before.log")
    total = 0
    for mode, path in (("external-null-text", "text"), ("external-null-number", "number")):
        assert z.read(path + "/build.log").count(b"game_exit=0 receiver_exit=0") == 30
        caller, extra, cases = generate(mode)
        assert len(cases) == 30
        for filename, content in {"break_store.kt": caller, **extra}.items():
            assert z.read(path + "/" + filename).decode() == content
        for name, (case, expected) in cases.items():
            log = z.read(path + "/" + name + ".log").decode().splitlines()
            assert any("4.8.stable.official.6b1d9928d" in row for row in log)
            assert "game_exit=0" in log and "receiver_exit=0" in log
            def rows(key):
                prefix = "AUTHORED_CONDITIONS_REMOTE_" + key + " "
                return [json.loads(line[len(prefix):]) for line in log if line.startswith(prefix)]
            assert rows("STACK") == case["expected_full_stacks"]
            assert rows("DONE") == [[case["results"], "headless", 0]]
            for (frame, actual), (target, values) in zip(rows("STOP"), expected, strict=True):
                assert frame == target and all(actual.get(k) == v for k, v in values.items())
                total += 1
    assert total == 480
    print(total, "stops matched")
