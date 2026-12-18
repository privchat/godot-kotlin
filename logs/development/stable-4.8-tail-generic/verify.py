"""Replay the editor outcomes, shutdown checks and paired deployment records."""
import json
from pathlib import Path

if not __debug__:
    raise RuntimeError("Assertions required")
here = Path(__file__).resolve().parent
data = json.loads((here / "editor-source-root-completion.json").read_text())
assert data["passed"] and len(data["records"]) == 5
for row, profile, size in zip(data["records"], ("script-tail", "script-keys", "script-template", "helper-self", "stock"), (26, 11, 10, 18, 4)):
    assert row["profile"] == profile and row["passed"] and row["disk_preserved"] and row["editor_exit"] == 0
    text = (here / row["log"]).read_text()
    assert "4.8.stable.official.6b1d9928d" in text and "ERROR:" not in text and "leaked at exit" not in text
    assert text.rstrip().endswith("[exit 0]")
    results = [json.loads(line.partition(" ")[2]) for line in text.splitlines() if line.startswith("SOURCE_ROOT_COMPLETION ")]
    assert results == row["workflows"] and len(results) == 1 and len(results[0]) == size and all(results[0].values())
    print(profile, size, "passed")
assert {"generic", "nullable", "multi_raw"} <= data["records"][0]["workflows"][0].keys()
lines = (here / "classes.log").read_text().splitlines()
assert "BASE exists=true constructible=false" in lines and lines[-1] == "exit=0"
assert not any(line.startswith(("TAB ", "ERROR:")) or "leaked" in line for line in lines)
assert "METHOD get_open_script_editors" in lines
