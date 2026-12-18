import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parents[2]
sys.path.insert(0, str(root / "parity"))
import csharp_reference as reference

reference.TRACE_PATH = here / "csharp_trace_contracts.json"
reference.TRACE_CONTRACTS = json.loads(reference.TRACE_PATH.read_text())
report = json.loads((here / "report.json").read_text())
assert report["passed"] and report["kotlin_runtime"]["unchanged"]
assert report["kotlin_runtime"]["deployed_matches_build"]
assert report["trace_contracts_sha256"] == reference.sha256(reference.TRACE_PATH)
assert report["tools_lock_sha256"] == reference.sha256(root / "tools.lock.json")
assert len(report["probes"]) == len(reference.PROBES) == 36
diagnostics = {}
with zipfile.ZipFile(here / "logs.zip") as logs:
    for (scene, name, prefix, _), probe in zip(reference.PROBES, report["probes"], strict=True):
        assert probe["scene"] == scene and probe["csharp_exit"] == 0 and probe["kotlin_passed"]
        traces = []
        for lang, log, end in (("csharp", "csharp-reference-" + scene, "[exit 0]"),
                               ("kotlin", name, "DEVELOPMENT_EXIT_CODE=0")):
            text = logs.read(log + ".log").decode()
            assert text.rstrip().endswith(end)
            errors = [s for s in text.splitlines() if s.startswith(("ERROR:", "USER ERROR:", "SCRIPT ERROR:"))]
            if errors:
                diagnostics[scene + "/" + lang] = errors
            rows = reference.prefixed(text, prefix)
            assert rows[-1] == prefix.rstrip("_") + "_RESULT failures=0"
            traces.append(rows)
        assert reference.unexpected_trace_difference(scene, *traces) is None
        pairs = list(zip(*traces, strict=True))
        assert probe["different_rows"] == [i for i, (a, b) in enumerate(pairs, 1) if a != b]
        assert [a for a,b in pairs if a == b] == probe["same_lines"]
        assert [a for a,b in pairs if a != b] == probe["csharp_only_lines"]
        assert [b for a,b in pairs if a != b] == probe["kotlin_only_lines"]
assert diagnostics == report["diagnostics"] == json.loads((here / "shared_scene_diagnostics.json").read_text())
assert report["differences"] == reference.shared_deltas(report["probes"])
print(Counter(row["group"] for row in report["differences"]))

assert report["diagnostics_sha256"] == reference.sha256(here / "shared_scene_diagnostics.json")
assert report["diagnostics_match"] and not report["diagnostic_mismatches"]
assert sum(len(p["same_lines"]) for p in report["probes"]) == 343
assert len(report["differences"]) == 30
assert len({r["scene"] for r in report["differences"]}) == 13
print("72 exits, 343 identical, 30 classified differences in 13 scenes")

assert "METHOD_META_PACKED values=[8, 0, -2, 6, 4294967296]" in next(
    row["same_lines"] for row in report["probes"] if row["scene"] == "method_meta_probe")
with zipfile.ZipFile(here / "logs.zip") as z:
    def read(name):
        return z.read(name).decode()
    assert "PACKED_SUM <null>" in read("before.log") and read("before.log").strip().endswith("exit=1")
    assert "PACKED_SUM 6" in read("packed.gd.log") and read("packed.gd.log").strip().endswith("exit=0")
    refusal = read("refuse.gd.log")
    assert refusal.strip().endswith("exit=0") and "REST_RECOVERY value=42 failures=0" in refusal
    assert [line for line in refusal.splitlines() if line.startswith("REST_REJECT")] == [
        f"REST_REJECT {label} nil=true" for label in
        ("wrong_width", "mixed_first", "mixed_last", "fixed_default", "signed_byte", "wrong_vector", "nil")]
    assert [line.partition("Cannot convert ")[2] for line in refusal.splitlines() if "ERROR:" in line] == [
        "argument 2 from PackedInt32Array to int.", "argument 2 from PackedInt64Array to int.",
        "argument 3 from PackedInt64Array to int.", "argument 3 from PackedInt64Array to int.",
        "argument 2 from PackedByteArray to int.", "argument 2 from PackedVector3Array to Vector2.",
        "argument 2 from Nil to int."]
    packs = set()
    uuids = set()
    for variant in ("macos", "macos-release"):
        data = json.loads(read(variant + "-export.json"))
        packs.add(data["pck_sha256"])
        uuids.add(data["product_dylib_uuid"])
        assert len(data["results"]) == 65
        for row in data["results"]:
            assert row["failures"] == 0 and row["callables_balanced"] and not any(row["cleanup"].values())
        for scene, marker in (("arity_probe", "ARITY_PACKED results="), ("method_meta_probe", "METHOD_META_PACKED values=")):
            text = read(f"{variant}-product-{scene}.log")
            assert marker in text and "DEVELOPMENT_EXIT_CODE=0" in text
    assert len(packs) == 1 and len(uuids) == 2
print("Packed rest, refusal, recovery and both exports verified")
