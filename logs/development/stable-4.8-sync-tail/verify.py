from pathlib import Path
import sys
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity/texture-async-mip-readback"))
from tail_control import verify_sync

for mode in ("safe", "separate"):
    log = (here / (mode + ".log")).read_text()
    assert "4.8.stable.official.6b1d9928d" in log and log.endswith("exit=2\n")
    assert not any(x in log for x in ("ERROR:", "SYNC ", "TAIL "))

rows = ["SYNC initial=true"] + [f"SYNC round={i} updated=true stable=true" for i in range(8)]
verify_sync("\n".join(rows))
for bad in [rows[::-1], rows + rows[:1], []] + [rows[:i]+rows[i+1:] for i in range(9)] + [
        [s.replace(key + "=true", key + "=false") for s in rows] for key in ("initial", "updated", "stable")]:
    try:
        verify_sync("\n".join(bad))
    except ValueError:
        continue
    raise AssertionError(bad)
print("2 unavailable devices, parser accepted 1 synthetic sequence and rejected 15 invalid sequences")
