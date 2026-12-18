import hashlib
import json
from pathlib import Path

if not __debug__:
    raise RuntimeError("Assertions required")
here = Path(__file__).resolve().parent
data = json.loads((here / "editor-dirty-property-navigation.json").read_text())
rows = data["records"]
assert data["passed"] and data["headless"] and len(rows) == len({r["case"] for r in rows}) == 19
expected = {"dirty-" + name: line for name, line in zip(
    "diamond broad smart nested ambiguous private missing".split(), [4, 3, 4, 4, None, None, None])}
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
print("19 official editor sessions verified")
