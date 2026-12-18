"""Replay terminal responses, stock .NET values and both product manifests."""
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity"))
from debugger_string_watches import groups
from debugger_string_reference import reference_answers

if not __debug__:
    raise RuntimeError("Assertions required")

with ZipFile(here / "logs.zip") as archive:
    logs = [p for p in archive.namelist() if p.startswith("final/") and p.endswith(".log")]
    assert len(logs) == 11
    for path in logs:
        assert archive.read(path).strip().endswith((b"[exit 0]", b"[engine_exit 0]")), path
        assert b"_CONTRACT " in archive.read(path[:-4] + ".txt"), path
    assert b"recursive_reads=0" in archive.read("final/engine_accessors.txt")
    text = archive.read("final/string_watches.log").decode()
    assert text.splitlines().count("debug> WATCH_RESUMED hits=5") == 1
    assert "instances_alive=0" in text and "ERROR:" not in text and "leaked" not in text
    assert "AUTHOR_WATCH_READ_DONE 33:7:33:agagagagagagr | -1:7:33:atatr | fired=true note=local-note times=4" in text
    stops = text.split("Debugger Break, Reason: 'Breakpoint'")[1:]
    expected = groups()
    for stop, group in zip(stops, expected, strict=True):
        rows = re.findall(r"^debug> (.*)$", stop, re.M)
        assert [v.rstrip() for v in rows[:len(group)]] == [v for _, v in group]
    cs = archive.read("managed-full/reference.log").decode()
    assert "4.8.stable.mono.official.6b1d9928d" in cs and cs.strip().endswith("[exit 0]")
    assert "ERROR:" not in cs and "leaked" not in cs
    answers = reference_answers()
    assert len(answers) == 19 and re.findall("^WATCH_CS (.*)$", cs, re.M) == answers
    print("terminal suites", len(logs), "Watch responses", sum(map(len, expected)), ".NET answers", len(answers))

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
