"""Offline integrity checks for the December 15, 2026 main headless run."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

here = Path(__file__).resolve().parent
root = here.parents[2]
ci = json.loads((here / "ci-results.json").read_text())
cs = json.loads((here / "csharp-reference.json").read_text())
lock = (root / "tools.lock.json").read_bytes()
assert hashlib.sha256(lock).hexdigest() == ci["tools_lock_sha256"] == cs["tools_lock_sha256"]
assert ci["engine_commit"] == json.loads(lock)["engine_commit"]
assert ci["state"] == "finished" and ci["passed"] and ci["mode"] == "headless"
assert len(ci["steps"]) == ci["planned_steps"] == 8
assert cs["provenance"]["published_digest"] == "sha256:" + cs["provenance"]["local_sha256"]
assert cs["passed"] and cs["kotlin_runtime"]["unchanged"] and cs["kotlin_runtime"]["deployed_matches_build"]
assert cs["editor"]["version"] == "4.8.stable.mono.official." + ci["engine_commit"][:9]
groups = {n for n, row in cs.items() if isinstance(row, dict) and "passed" in row}
assert len(groups) == 209 and all(cs[n]["passed"] for n in groups)
assert len(set(p["scene"] for p in cs["probes"])) == len(cs["probes"]) == 36
for probe in cs["probes"]:
    assert probe["comparison_passed"] and probe["trace_results_passed"] and not probe["unexpected_trace_difference"]
    assert probe["kotlin_passed"] and probe["csharp_passed"] and probe["csharp_exit"] == 0
with ZipFile(here / "logs.zip") as archive:
    assert archive.testzip() is None
    for step in ci["steps"]:
        assert step["exit"] == 0 and hashlib.sha256(archive.read(Path(step["log"]).name)).hexdigest() == step["log_sha256"]
    assert b"STRESS_RESULT failures=0" in archive.read("stress-probe.log")
    assert b"KOTLIN_COMPILER_COMPLETION_RESULT failures=0" in archive.read("kcompilercompletion.log")
    reports = [json.loads(archive.read(tag + "-export.json")) for tag in ("macos", "macos-release")]
    assert reports[0]["pck_sha256"] == reports[1]["pck_sha256"]
    assert reports[0]["project_state"] == reports[1]["project_state"]
    assert reports[0]["product_dylib_uuid"] != reports[1]["product_dylib_uuid"]
    for tag, report in zip(("macos", "macos-release"), reports):
        assert not report["packed_script_sources"]
        assert len(report["results"]) == len(set(report["scenes"])) == 65
        assert all(not r["failures"] and r["callables_balanced"] and not any(r["cleanup"].values()) for r in report["results"])
        for scene in report["scenes"]:
            assert archive.read(f"{tag}-product-{scene}.log").rstrip().endswith(b"DEVELOPMENT_EXIT_CODE=0")
        artifact = archive.read("artifacts.log").decode()
        assert report["product_dylib_uuid"] in artifact and report["product_dylib_sha256"] in artifact and report["pck_sha256"] in artifact
print("Verified 8 steps, 130 packaged probes, 36 shared probes and 209 comparison groups.")

assert ci["commit"] == "352b11c0b507e3579e5c4fb9fa9028e8e5bf06c1"
prior = json.loads((here.parent / "stable-4.8-inspector-unique/csharp-reference.json").read_text())
for p, previous in zip(cs["probes"], prior["probes"], strict=True):
    for field in ("scene", "csharp_only_lines", "kotlin_only_lines"):
        assert p[field] == previous[field]
assert [sum(len(p[k]) for p in cs["probes"]) for k in
        ("same_lines", "csharp_only_lines", "kotlin_only_lines")] == [342, 30, 30]
with ZipFile(here / "logs.zip") as archive:
    assert archive.read("first/exit").strip() == b"1"
    assert archive.read("second/exit").strip() == b"0"
    assert b"editor-vcs-protocols: timed out" in archive.read("first/ci-dev-check.log")
    for prefix, sessions in (("first/", 218), ("", 244)):
        assert archive.read(prefix + "editor-vcs-protocols.log").count(b"scene metadata released") == sessions
    for op in ("plus", "minus", "times", "div", "rem"):
        name = f"private-member-{op}assign"
        prior_log = archive.read(f"before/{name}-frames.out")
        assert (b"Wrong callback stack ownership" in prior_log) == (op != "plus")
        for mode in ("frames", "step", "negative"):
            case = name + "-" + mode
            result = archive.read(f"debugger-{case}.log")
            assert b"game_exit=0 receiver_exit=0" in result and ("case=" + case).encode() in result
            assert result.rstrip().endswith(b"DEVELOPMENT_EXIT_CODE=0")
print("Verified the timeout and rerun, 15 debugger cases and 30 unchanged pairs of differences.")
