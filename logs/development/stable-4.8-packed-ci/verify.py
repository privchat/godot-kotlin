"""Offline integrity checks for the December 18, 2026 main headless run."""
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

assert ci["commit"] == "623f624f550b42e74b7c91ec35764ad929d3bd42"
prior = json.loads((here.parent / "stable-4.8-dec18-full/csharp-reference.json").read_text())
for old, new in zip(prior["probes"], cs["probes"], strict=True):
    for field in ("scene", "same_lines", "kotlin_only_lines", "csharp_only_lines"):
        assert old[field] == new[field], (old["scene"], field)
with ZipFile(here / "logs.zip") as archive:
    rows = archive.read("packed-byte-boundary.log").decode().splitlines()
    expected = [f"BYTE_BOUNDARY size={n} exact=true independent=true" for n in (0, 1, 255, 256, 257, 65536)]
    expected.append("BYTE_BOUNDARY size=65537 refused=true preserved=true")
    assert [row for row in rows if row.startswith("BYTE_BOUNDARY ")] == expected
    editor = archive.read("editor-packed-byte-rows.log").decode()
    for kind in ("MAP", "ROWS"):
        assert f"EDITOR_PACKED_BYTE_{kind} metadata=true edited=true undo_redo=true cleaned=true" in editor
    assert "ERROR:" not in editor and "EDITOR_PACKED_BYTE_ROWS_RESULT failures=0" in editor
print("Packed byte checks passed and shared trace groups match the preceding baseline")
