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
        assert [a for a,b in pairs if a == b] == probe["same_lines"]
        assert [a for a,b in pairs if a != b] == probe["csharp_only_lines"]
        assert [b for a,b in pairs if a != b] == probe["kotlin_only_lines"]
assert diagnostics == report["diagnostics"] == json.loads((root / "parity/shared_scene_diagnostics.json").read_text())
assert report["differences"] == reference.shared_deltas(report["probes"])
print(Counter(row["group"] for row in report["differences"]))

editor = (here / "editor.log").read_text()
assert "NAMED_READ cycles=3 passed=true" in editor and "ERROR:" not in editor
assert "instance_create=3" in editor and "instance_free=3" in editor
with zipfile.ZipFile(here / 'logs.zip') as logs:
    def read(name):
        return logs.read(name).decode()
    debug = read("read-debug.log")
    assert debug.count("derived: <computed property>") == 3
    assert debug.count("Debugger Break, Reason: 'Breakpoint'") == 5
    assert "ENGINE_ACCESSOR_RESULT 10:8:8:hp=100 writes=1 title=KNIGHT doubled=8:3" in debug
    for kind in ("private", "mutable", "export", "nullable", "stored", "unsigned"):
        assert "@GodotRead requires" in read("generator-godot-read-" + kind + ".log")
    for mode in ("macos", "macos-release"):
        assert read("read-sim/" + mode + "-product-smoke.log").count("!is_ancestor_of(p_node)") == 2
        for leg in ("product", "reference"):
            trace = read(mode + "-" + leg + "-smoke.log")
            assert "SIMULATOR_RESULT failures=0" in trace and "ERROR:" not in trace
        probe = read(mode + "-product-accessor_meta_probe.log")
        assert "derived_listed=false derived_get=100" in probe and "ACCESSOR_META_RESULT failures=0" in probe
        assert sum(line.endswith(": passed") for line in read("ro-final-export-" + mode + ".log").splitlines()) == 65
        print(mode, "65 passed")
