from pathlib import Path
import re
import subprocess
import sys

root = Path(sys.argv[1]).resolve()
deployed = (root / "project/scripts/break_store.kt").read_text().splitlines()
sites = [next(index for index, text in enumerate(deployed, 1)
         if text.strip() == f"continuation{kind}ReifiedScalar(count + calls + delta),")
         for kind in ("Star", "Nested", "Opaque")]
command = [str(Path(sys.argv[2]).resolve()), "--headless", "-d", "-b",
           ",".join(f"res://scripts/break_store.kt:{line}" for line in sites),
           "--path", str(root / "project"), "res://scene/break_probe.tscn"]
result = subprocess.run(command, input="lv\nc\n" * 21, text=True, stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT, timeout=120)
(root / "targeted-engine.log").write_text("\n".join(line.rstrip() for line in result.stdout.splitlines()) + "\n")
assert result.returncode == 0, result.returncode
stops = re.findall(r"^\*Frame 0 - res://scripts/break_store.kt:(\d+) in function 'kotlin_continuation_parameterized_reified_locals'$",
                   result.stdout, re.M)
snapshots = re.findall(r'^Enter "help" for assistance\.\ndebug> (.*?)\ndebug>', result.stdout, re.M | re.S)
assert list(map(int, stops)) == sites * 7, stops
assert len(snapshots) == 21 and all("n: 1\n" in s and "payload: <collection unavailable>" in s for s in snapshots[12:15])
assert "BREAK_CONTINUATION_PARAMETERIZED_REIFIED_LOCALS [182, 183, 176, 185, 178, 203, 199]" in result.stdout
assert "BREAK_RESULT failures=0" in result.stdout
assert result.stdout.count("<collection unavailable>") == 3
ledger = next(line for line in result.stdout.splitlines() if " script counters:" in line)
for field in ("instance_create=1", "instance_free=1", "instances_alive=0", "owned_live=0"):
    assert re.search(r"\b" + re.escape(field) + r"\b", ledger), field
allocated, destroyed = re.search(r"slot_alloc=(\d+) slot_destroyed=(\d+)", ledger).groups()
assert int(allocated) > 0 and allocated == destroyed
print("REIFIED_DEBUG_BOUNDARY engine_exit=0 stops=21 unavailable=3 released=true")
