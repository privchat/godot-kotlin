from pathlib import Path
import json
import hashlib

if not __debug__:
    raise RuntimeError("Assertions required")
here = Path(__file__).resolve().parent
assert len({r.split()[0] for r in (here / "hosts.txt").read_text().splitlines()}) == 3
for name in ("official", "red", "final", "clean"):
    root = here / ("disk-" + name)
    data = json.loads((root / "editor-dirty-property-navigation.json").read_text())
    assert data["passed"] == (name != "red")
    assert [r["case"] for r in data["records"]] == (["closed", "dirty", "saved", "dirty-alias", "dirty-cycle"] if name == "clean" else ["closed"])
    for row in data["records"]:
        path = root / row["log"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"]
        text = path.read_text()
        assert ("4.8.stable." + ("official" if name == "official" else "kotlin_passive") + ".6b1d9928d") in text
        assert row["disk_preserved"] and row["engine_exit"] == int(name == "red")
        assert "ERROR:" not in text and "leaked at exit" not in text
        events = [" ".join(r.split()) for r in text.splitlines() if r.startswith("DISK_")]
        assert events == {"red":["DISK_SWAP 0","DISK_DECISION open 29"],"final":["DISK_SWAP 0","DISK_DECISION reject 29"]}.get(name, [])
        if row["case"] == "closed":
            assert ("line=0 " if name == "final" else "line=29 ") + "preserved=true valid=" + str(name != "red").lower() in text
        print(name, row["case"], events)
