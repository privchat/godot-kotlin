"""Replay the archived 4.8-stable shared-script comparison and export checks offline."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

here = Path(__file__).resolve().parent
cs = json.loads((here / "csharp-reference.json").read_text())
assert cs["provenance"]["published_digest"] == "sha256:" + cs["provenance"]["local_sha256"]
assert cs["editor"]["version"] == "4.8.stable.mono.official.6b1d9928d"
assert cs["passed"] and cs["kotlin_runtime"]["unchanged"] and cs["kotlin_runtime"]["deployed_matches_build"]
groups = [r for r in cs.values() if isinstance(r, dict) and "passed" in r]
assert len(groups) == 209 and all(r["passed"] for r in groups)
probes = {p["scene"]: p for p in cs["probes"]}
assert len(probes) == len(cs["probes"]) == 36
with ZipFile(here / "logs.zip") as archive:
    assert archive.testzip() is None
    contract = archive.read("csharp_trace_contracts.json")
    assert hashlib.sha256(contract).hexdigest() == cs["trace_contracts_sha256"]
    contracts = json.loads(contract)
    assert set(contracts) <= probes.keys()
    assert len(contracts) == 14 and sum(map(len, contracts.values())) == 34
    for scene, log, prefix, _ in json.loads(archive.read("probes.json")):
        probe = probes.pop(scene)
        assert probe["comparison_passed"] and probe["trace_results_passed"] and not probe["unexpected_trace_difference"]
        assert probe["kotlin_passed"] and probe["csharp_passed"] and probe["csharp_exit"] == 0
        def lines(name):
            return [s for s in archive.read(name).decode().splitlines() if s.startswith(prefix)]
        pairs = list(zip(lines("csharp-reference-" + scene + ".log"), lines(log + ".log"), strict=True))
        assert pairs and pairs[-1] == (prefix.rstrip("_") + "_RESULT failures=0",) * 2
        assert [x for x, y in pairs if x == y] == probe["same_lines"]
        assert [x for x, y in pairs if x != y] == probe["csharp_only_lines"]
        assert [y for x, y in pairs if x != y] == probe["kotlin_only_lines"]
        expected = contracts.get(scene, [])
        markers = {x.split()[0] for x, _ in expected}
        assert [[x, y] for x, y in pairs if x != y or x.split()[0] in markers] == expected, scene
    assert not probes
    assert b"none JVM" in archive.read("native-only.json")
    reports = [json.loads(archive.read(tag + "-export.json")) for tag in ("macos", "macos-release")]
    assert reports[0]["pck_sha256"] == reports[1]["pck_sha256"]
    assert reports[0]["product_dylib_uuid"] != reports[1]["product_dylib_uuid"]
    for tag, report in zip(("macos", "macos-release"), reports):
        assert not report["packed_script_sources"]
        assert len(report["results"]) == len(set(report["scenes"])) == 65
        assert all(not r["failures"] and r["callables_balanced"] and not any(r["cleanup"].values()) for r in report["results"])
        for scene in report["scenes"]:
            assert archive.read(f"{tag}-product-{scene}.log").rstrip().endswith(b"DEVELOPMENT_EXIT_CODE=0")
        cross = archive.read(tag + "-product-cross_script_probe.log").decode().splitlines()
        assert all(cross.count(kt) == 1 for _, kt in contracts["cross_script_probe"])
        artifact = archive.read("artifacts.log").decode()
        assert report["product_dylib_uuid"] in artifact and report["product_dylib_sha256"] in artifact and report["pck_sha256"] in artifact
print("Verified 36 shared probes, 209 comparison groups and 130 packaged probes.")
