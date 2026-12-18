"""Replay the terminal responses and check both package manifests offline."""
import json
from pathlib import Path
import re
import sys
import zipfile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity"))
from debugger_member_watches import GROUPS

if not __debug__:
    raise RuntimeError("Run without -O")

with zipfile.ZipFile(here / "logs.zip") as archive:
    logs = [p for p in archive.namelist() if p.startswith("final/") and p.endswith(".log")]
    assert len(logs) == 10
    for path in logs:
        assert archive.read(path).strip().endswith((b"[exit 0]", b"[engine_exit 0]")), path
        assert b"_CONTRACT " in archive.read(path[:-4] + ".txt"), path
    assert b"recursive_reads=0" in archive.read("final/engine_accessors.txt")
    assert b"WATCH_RESUMED hits=15" in archive.read("mutating-before.log")
    text = archive.read("final/member_watches.log").decode()
    assert "WATCH_RESUMED hits=5" in text and "instances_alive=0" in text
    assert "ERROR:" not in text and "leaked" not in text
    stops = text.split("Debugger Break, Reason: 'Breakpoint'")[1:]
    for stop, group in zip(stops, GROUPS, strict=True):
        rows = re.findall(r"^debug> (.*)$", stop, re.M)
        assert [v.rstrip() for v in rows[:len(group)]] == [v for _, v in group]
    print("terminal suites", len(logs), "Watch responses", sum(map(len, GROUPS)))

debug, release = [json.loads((here / name).read_text()) for name in
                  ("macos-export.json", "macos-release-export.json")]
assert debug["pck_sha256"] == release["pck_sha256"]
assert debug["product_dylib_uuid"] != release["product_dylib_uuid"]
assert debug["scenes"] == release["scenes"]
for report in (debug, release):
    assert len(report["results"]) == 65
    assert {r["scene"] for r in report["results"]} == set(report["scenes"])
    for row in report["results"]:
        assert row["failures"] == 0 and row["callables_balanced"] and row["arm64"]
        assert not any(row["cleanup"].values()), row
    print(report["preset"], len(report["results"]), report["product_dylib_uuid"])
