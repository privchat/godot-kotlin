"""Replay the editor outcomes, shutdown checks and paired deployment records."""
import json
from pathlib import Path

if not __debug__:
    raise RuntimeError("Assertions required")
here = Path(__file__).resolve().parent
initial = json.loads((here / "initial.json").read_text())
assert not initial["passed"] and initial["records"][0]["editor_exit"] == 1
assert not initial["records"][0]["workflows"][0]["apply"]
data = json.loads((here / "editor-source-root-completion.json").read_text())
assert data["passed"] and len(data["records"]) == 5
for row, profile, size in zip(data["records"], ("script-tail", "script-keys", "script-template", "helper-self", "stock"), (11, 11, 10, 18, 4)):
    assert row["profile"] == profile and row["passed"] and row["disk_preserved"] and row["editor_exit"] == 0
    text = (here / row["log"]).read_text()
    assert "4.8.stable.official.6b1d9928d" in text and "ERROR:" not in text and "leaked at exit" not in text
    assert text.rstrip().endswith("[exit 0]")
    results = [json.loads(line.partition(" ")[2]) for line in text.splitlines() if line.startswith("SOURCE_ROOT_COMPLETION ")]
    assert results == row["workflows"] and len(results) == 1 and len(results[0]) == size and all(results[0].values())
    print(profile, size, "passed")
reports = [json.loads((here / name).read_text()) for name in ("macos-export.json", "macos-release-export.json")]
for report, other in (reports, reports[::-1]):
    assert report["other_variant_uuid"] == other["product_dylib_uuid"] != report["product_dylib_uuid"]
    assert report["pck_sha256"] == other["pck_sha256"]
    assert len(report["results"]) == 65 and {r["scene"] for r in report["results"]} == set(report["scenes"])
    assert all(not r["failures"] and r["callables_balanced"] and r["arm64"] and not any(r["cleanup"].values()) for r in report["results"])
    print(report["preset"], len(report["results"]), report["product_dylib_uuid"])
