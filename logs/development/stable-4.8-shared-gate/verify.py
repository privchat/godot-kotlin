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
assert sum(len(p["same_lines"]) for p in report["probes"]) == 342
assert len(report["differences"]) == 30
assert len({r["scene"] for r in report["differences"]}) == 13
print("72 exits, 342 identical, 30 classified differences in 13 scenes")
