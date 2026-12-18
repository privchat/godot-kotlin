"""Check actual editor results, ownership and C# values on the captured run."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from zipfile import ZipFile

here = Path(__file__).resolve().parent
if not __debug__:
    raise RuntimeError("Assertions required")

with ZipFile(here / "logs.zip") as archive:
    def read(name):
        return archive.read(name).decode()

    with tempfile.TemporaryDirectory() as tmp:
        for name in archive.namelist():
            if name.startswith("lifetime/") and name.endswith(".log"):
                archive.extract(name, tmp)
        subprocess.run([sys.executable, "-B", here.parents[2] / "parity/lifetime-transfer/verify.py",
                        Path(tmp) / "lifetime", "--natural"], check=True)
    for owner, suffix in (("Node", ""), ("RefCounted", "-refcounted"), ("Object", "-object")):
        cs = read(f"{owner}/reference.log")
        assert "4.8.stable.mono.official.6b1d9928d" in cs and cs.strip().endswith("[exit 0]")
        assert "ERROR:" not in cs and "leaked" not in cs
        pairs = [json.loads(line) for line in re.findall("^WATCH_CS (.*)$", cs, re.M)]
        assert len(pairs) == 24 and pairs[14:19] == pairs[:5]
        assert pairs[-5:] == [["self.kotlin_inner(3)", "inner:3"], ["self.hits", 3],
                              ["self.kotlin_state()", "script=BreakStore label=breakstore hits=3"],
                              ["self.kotlin_inner(-3)", "inner:-3"], ["self.hits", 0]]
        text = read(f"editor-headless-breakpoints{suffix}.log")
        assert "4.8.stable.official.6b1d9928d" in text and text.strip().endswith("[exit 0]")
        assert "ERROR:" not in text and "leaked" not in text
        assert "HEADLESS_BREAKPOINT_RESULT failures=0" in text
        assert "HEADLESS_BREAKPOINT_CLEAN marks=[] panel=[]" in text
        assert re.findall(r"HEADLESS_BREAKPOINT_PLAY index=(\d) stops=(\d)", text) == [
            ("1", "2"), ("2", "1"), ("3", "0")]
        assert text.count(f'result=["outer:headless:4:true", "headless", 0, "{owner}", true] active=false frames_after=[]') == 3
        members = [json.loads(line) for line in re.findall("^HEADLESS_MEMBERS .* rows=(.*)$", text, re.M)]
        assert [m["hits"] for m in members] == [0, 12, 4, 0]
        assert all(m["transferAccessor"] == "<computed property>" and m["transferAccessorTrace"] == ""
                   for m in members)
        assert members[0]["self"] == members[2]["self"] != members[1]["self"]
        for m in members:
            oid = m["self"]
            assert type(oid) is int and oid != 0 and (oid < 0) == (owner == "RefCounted")
        rows = [json.loads(line) for line in re.findall("^HEADLESS_EVALUATOR .* result=(.*)$", text, re.M)]
        assert json.dumps(rows) == json.dumps(pairs)
        assert [value for q, value in rows if q == "self.label"] == ["breakstore", "nested", "breakstore", "breakstore"]
        print(owner, "24 answers, 2 distinct owners per session, 3 sessions closed")
    suites = [name for name in archive.namelist() if name.startswith("final/") and name.endswith(".log")]
    assert len(suites) == 11
    for name in suites:
        assert read(name).strip().endswith(("[exit 0]", "[engine_exit 0]"))
        assert "_CONTRACT " in read(name[:-4] + ".txt")
    assert "recursive_reads=0" in read("final/engine_accessors.txt")
    assert "watches=141" in read("final/string_watches.txt")
    traces = ["debug.log"] + [n for n in archive.namelist() if n.startswith("stops/") and n.endswith(".log")]
    assert len(traces) == 16
    for name in traces:
        assert {"game_exit=0", "receiver_exit=0"} <= set(read(name).splitlines())
        assert "ERROR:" not in read(name) and "leaked" not in read(name)
    assert sum(read(name).count("AUTHORED_CONDITIONS_REMOTE_STOP ") for name in traces) == 126
    results = [json.loads(line) for line in re.findall("^AUTHORED_CONDITIONS_REMOTE_EVALUATED (.*)$", read("debug.log"), re.M)]
    assert len(results) == 60
    answers = re.findall("^WATCH_CS (.*)$", read("strings/reference.log"), re.M)
    assert [v if isinstance(v, str) else json.dumps(v) for _, _, v in results[:27]] == answers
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

subprocess.run([sys.executable, "-B", here.parents[2] / "parity/clip-hover/verify_packed.py", here], check=True)
