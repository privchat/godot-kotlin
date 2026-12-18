"""Replay terminal responses, stock .NET values and both product manifests."""
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity"))
from debugger_string_watches import groups, ARITHMETIC, STRING_SUMS
from debugger_string_reference import reference_answers

if not __debug__:
    raise RuntimeError("Assertions required")

with ZipFile(here / "logs.zip") as archive:
    logs = [p for p in archive.namelist() if p.startswith("final/") and p.endswith(".log")]
    assert len(logs) == 11
    for path in logs:
        assert archive.read(path).strip().endswith((b"[exit 0]", b"[engine_exit 0]")), path

    assert b"recursive_reads=0" in archive.read("regression.log")
    baseline = archive.read("baseline.log").decode()
    assert "AUTHOR_WATCH_READ_DONE 33:7:33:" + "ag" * 15 + "r |" in baseline
    assert "ERROR:" not in baseline and baseline.rstrip().endswith("[exit 0]")
    text = archive.read("final/string_watches.log").decode()
    assert text.splitlines().count("debug> WATCH_RESUMED hits=5") == 1
    assert "instances_alive=0" in text and "ERROR:" not in text and "leaked" not in text
    assert "AUTHOR_WATCH_READ_DONE 33:7:33:agagagagagagr | -1:7:33:atatr | fired=true note=local-note times=4" in text
    stops = text.split("Debugger Break, Reason: 'Breakpoint'")[1:]
    expected = groups(arithmetic=True, sums=True, typed=True)
    for stop, group in zip(stops, expected, strict=True):
        rows = re.findall(r"^debug> (.*)$", stop, re.M)
        assert [v.rstrip() for v in rows[:len(group)]] == [v for _, v in group]
    cs = archive.read("managed2/reference.log").decode()
    assert "4.8.stable.mono.official.6b1d9928d" in cs and cs.strip().endswith("[exit 0]")
    assert "ERROR:" not in cs and "leaked" not in cs
    answers = reference_answers() + [v for _, v in ARITHMETIC + STRING_SUMS]
    assert len(answers) == 39 and re.findall("^WATCH_CS (.*)$", cs, re.M) == answers
    print("terminal suites", len(logs), "Watch responses", sum(map(len, expected)), ".NET answers", len(answers))

    remote = archive.read("remote.log").decode()
    logs = [name for name in archive.namelist() if name.startswith("stops/") and name.endswith(".log")]
    assert len(logs) == 15
    stops = 0
    for trace in [remote, *(archive.read(name).decode() for name in logs)]:
        assert {"game_exit=0", "receiver_exit=0"} <= set(trace.splitlines())
        assert "4.8.stable.official.6b1d9928d" in trace
        assert "ERROR:" not in trace and "leaked" not in trace
        count = trace.count("AUTHORED_CONDITIONS_REMOTE_STOP ")
        assert count > 0
        stops += count
    evaluations = [json.loads(line.split(" ", 1)[1]) for line in remote.splitlines()
                   if line.startswith("AUTHORED_CONDITIONS_REMOTE_EVALUATED ")]
    assert len(evaluations) == 84
    assert [v if isinstance(v, str) else json.dumps(v) for _, _, v in evaluations[:39]] == answers
    assert [v for _, _, v in evaluations[-22:-14]] == ["甲乙丙丁戊", "庚辛壬癸", "壬癸", "甲乙丙", "壬癸", "庚辛壬癸", -1, "甲乙丙"]
    assert [v for _, _, v in evaluations[-14:-2]] == [-1, -1, -1, -1, -1, True, True, False, -1, -1, -1, 0]
    assert 'AUTHORED_CONDITIONS_REMOTE_DONE [[121,111,121],"headless",0]' in remote
    print("Remote stops", stops, "across", len(logs) + 1, "runs")

debug, release = [json.loads((here / name).read_text()) for name in
                  ("macos-export.json", "macos-release-export.json")]
assert debug["pck_sha256"] == release["pck_sha256"]
assert debug["product_dylib_uuid"] != release["product_dylib_uuid"]
assert debug["scenes"] == release["scenes"]
for report, other in ((debug, release), (release, debug)):
    assert report["cross_variant_checks"] == "both variants exported from the current build and the current project"
    assert report["other_variant_uuid"] == other["product_dylib_uuid"]
    assert report["other_variant_pck_sha256"] == other["pck_sha256"]
    assert len(report["results"]) == 65
    assert {r["scene"] for r in report["results"]} == set(report["scenes"])
    for row in report["results"]:
        assert row["failures"] == 0 and row["callables_balanced"] and row["arm64"]
        assert not any(row["cleanup"].values()), row
    print(report["preset"], len(report["results"]), report["product_dylib_uuid"])
