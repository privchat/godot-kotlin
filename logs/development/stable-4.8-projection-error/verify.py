import hashlib
import json
from pathlib import Path

if not __debug__:
    raise RuntimeError("Assertions required")
here = Path(__file__).resolve().parent
data = json.loads((here / "editor-dirty-property-navigation.json").read_text())
rows = data["records"]
assert data["passed"] and data["headless"] and len(rows) == len({r["case"] for r in rows}) == 27
expected = {"dirty-" + name: line for name, line in zip(
    "projected star inner-error inner-cycle alias shadow broken cycle diamond broad smart nested ambiguous private missing".split(), [4, 4, None, None, 4, 3, None, None, 4, 3, 4, 4, None, None, None])}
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
print("27 official editor sessions verified")
before = json.loads((here / "before/editor-dirty-property-navigation.json").read_text())
assert not before["passed"]
assert {r["case"] for r in before["records"] if not r["passed"]} == {"dirty-inner-cycle", "dirty-inner-error"}
for r in before["records"]:
    path = here / "before" / r["log"]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == r["sha256"]
    if not r["passed"]:
        assert "arrived=true exact=true refused=false" in path.read_text() and "line=4 expected=4" in path.read_text()
print("Both erroneous jumps reproduced in baseline")
