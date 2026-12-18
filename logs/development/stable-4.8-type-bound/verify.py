import hashlib
import json
from pathlib import Path

if not __debug__:
    raise RuntimeError("Assertions required")
here = Path(__file__).resolve().parent
data = json.loads((here / "editor-dirty-property-navigation.json").read_text())
rows = data["records"]
assert data["passed"] and data["headless"] and len(rows) == len({r["case"] for r in rows}) == 31
expected = {"dirty-" + name: line for name, line in zip(
    "limit over wide wide-cycle projected star inner-error inner-cycle alias shadow broken cycle diamond broad smart nested ambiguous private missing".split(), [4, None, 4, None, 4, 4, None, None, 4, 3, None, None, 4, 3, 4, 4, None, None, None])}
for r in rows:
    path = here / r["log"]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == r["sha256"]
    text = path.read_text()
    assert "4.8.stable.official.6b1d9928d" in text and "ERROR:" not in text and "leaked at exit" not in text
    assert r["engine_exit"] == 0 and r["disk_preserved"] and r["passed"] and text.rstrip().endswith("[exit 0]")
    assert "KOTLIN_DIRTY_PROPERTY_RESULT failures=0" in text
    witness, = r["witness"]
    assert witness in text.splitlines()
    if r["case"] in expected:
        line = expected.pop(r["case"])
        fields = dict(item.split("=") for item in witness.split()[1:])
        assert fields["case"] == r["case"] and fields["dirty"] == fields["caller_preserved"] == fields["target_preserved"] == "true"
        assert fields["arrived"] == fields["exact"] == str(bool(line)).lower()
        assert fields["refused"] == str(not line).lower() and int(fields["line"]) == (line or 1)
assert not expected
print("31 official editor sessions verified")
assert (here / "types.log").read_text().splitlines() == [f"visited={i} error=false" for i in (4096,4096,4097)]
probe = json.loads((here / "runs/editor-dirty-property-navigation.json").read_text())
assert probe["passed"] and [r["case"] for r in probe["records"]] == ["dirty-limit", "dirty-over"]
for r in probe["records"]:
    assert r["witness"] == next(item["witness"] for item in rows if item["case"] == r["case"])
    assert hashlib.sha256((here / "runs" / r["log"]).read_bytes()).hexdigest() == r["sha256"]
print("4096 accepted, 4097 refused, both match production")
