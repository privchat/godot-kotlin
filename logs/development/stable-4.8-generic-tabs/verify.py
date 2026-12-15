"""Check actual official editor target paths, overload declarations and clean shutdown."""
import json
from pathlib import Path

here = Path(__file__).resolve().parent
report = json.loads((here / "result.json").read_text())
assert report["passed"] and len(report["results"]) == 2
narrow = {"body", "declared_when", "inherited", "inherited_when", "dirty_narrow", "superseded"}
wide = {"qualified_body", "qualified_wide", "inherited_wide", "inherited_qualified", "dirty_wide"}
for result, count in zip(report["results"], (10, 790), strict=True):
    assert result["source_count"] == count and result["disk_preserved"] and result["passed"]
    log = (here / result["log"]).read_text()
    assert "4.8.stable.official.6b1d9928d" in log and "--headless --editor" in log
    assert result["engine_exit"] == 0 and log.rstrip().endswith("[exit 0]")
    assert "ERROR:" not in log and "leaked at exit" not in log
    rows = [line for line in log.splitlines() if line.startswith("WHEN_ELVIS_NAVIGATION_")]
    assert rows == result["trace"]
    cases = [line for line in rows if "CASE case=" in line]
    assert len(cases) == len(narrow | wide)
    for name in narrow | wide:
        target = ("ZTryNarrowAim.kt line=fun PreferredTarget.aimPoint(value: Int): Int = value" if name in narrow
                  else "ATryBroadAim.kt line=fun FallbackBase.aimPoint(value: Int): Int = 0")
        assert f"WHEN_ELVIS_NAVIGATION_CASE case={name} exact=true refused=false preserved=true target=res://scripts/{target}" in cases
    if count > 768:
        assert "WHEN_ELVIS_NAVIGATION_OMITTED refused=true preserved=true" in rows
    assert rows[-1].endswith("buffers_preserved=true closed=true failures=0")
print("Verified 22 exact overload destinations and refusal after omitting the required factory.")
