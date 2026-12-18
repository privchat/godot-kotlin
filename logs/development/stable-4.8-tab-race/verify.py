import hashlib
import json
from pathlib import Path

if not __debug__:
    raise RuntimeError("Assertions required")
here = Path(__file__).resolve().parent
assert len({r.split()[0] for r in (here / "hosts.txt").read_text().splitlines()}) == 3
for name in ("red", "final", "clean-control"):
    folder = here / name
    data = json.loads((folder / "editor-dirty-property-navigation.json").read_text())
    assert data["passed"] == (name != "red")
    assert [r["case"] for r in data["records"]] == (["dirty", "saved", "dirty-smart", "dirty-alias", "dirty-cycle"] if name == "clean-control" else ["dirty"])
    for r in data["records"]:
        log = folder / r["log"]
        assert hashlib.sha256(log.read_bytes()).hexdigest() == r["sha256"]
        text = log.read_text()
        assert "4.8.stable.kotlin_passive.6b1d9928d" in text and "ERROR:" not in text and "leaked at exit" not in text
        assert r["disk_preserved"] and r["engine_exit"] == int(name == "red")
        assert "caller_preserved=true target_preserved=true" in text
        events = [x for x in text.splitlines() if x.startswith(("TEST_TAB_WRITE ", "TAB_DECISION "))]
        assert events == {"red":["TEST_TAB_WRITE after_load"], "final":["TEST_TAB_WRITE after_load","TAB_DECISION reject 43","TAB_DECISION open 44"], "clean-control":[]}[name]
        if name == "red":
            assert "arrived=true exact=false" in text and "line=43 " in text
        elif name == "final":
            assert "arrived=true exact=true" in text and "line=44 expected=44 " in text
        else:
            assert r["passed"]
    print(name, len(data["records"]))
