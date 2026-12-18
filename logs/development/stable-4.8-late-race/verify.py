import hashlib
import json
from pathlib import Path

root = Path(__file__).parent
for group in ("clean", "production", "fixed", "early", "official", "control"):
    folder = root / ("late-" + group)
    data = json.loads((folder / "editor-dirty-property-navigation.json").read_text())
    ok = group not in ("clean", "production")
    cases = {"closed"}
    if group == "control":
        cases.update(("dirty", "saved", "dirty-alias", "dirty-cycle"))
    assert data["headless"] and data["passed"] is ok
    assert len(data["records"]) == len(cases)
    for record in data["records"]:
        cases.remove(record["case"])
        log = (folder / record["log"]).read_bytes()
        assert hashlib.sha256(log).hexdigest() == record["sha256"]
        assert record["passed"] is ok and record["disk_preserved"]
        assert record["engine_exit"] == int(not ok)
        lines = log.decode().splitlines()
        if group in ("clean", "production", "fixed"):
            assert [s.split() for s in lines if s.startswith("LATE_")] == [["LATE_SWAP", "0"], ["LATE_OPEN", "29"]]
        if not ok:
            snapshot, = [s for s in lines if s.startswith("TAB_SNAPSHOT ")]
            hashes = dict(pair.split("=") for pair in snapshot.split()[1:])
            assert hashes["initial"] != hashes["disk"] == hashes["editor"] == hashes["resource"]
        if record["case"] == "closed":
            swapped = group not in ("official", "control")
            line = 0 if swapped and ok else 29
            assert f"KOTLIN_DIRTY_PROPERTY case=closed swap={str(swapped).lower()} line={line} preserved=true valid={str(ok).lower()}" in lines
    print(group, "verified")
