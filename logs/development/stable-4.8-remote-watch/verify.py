"""Cross-check the official receiver transcript against the .NET reference."""
import json
from pathlib import Path
from zipfile import ZipFile

here = Path(__file__).resolve().parent
with ZipFile(here / "logs.zip") as logs:
    for name, stops in [("debug.log", 5), ("engine-call-fixed-float.log", 3), ("authored-conditions.log", 8)]:
        text = logs.read(name).decode()
        lines = text.splitlines()
        if not {"game_exit=0", "receiver_exit=0"}.issubset(lines) or "ERROR:" in text or "leaked" in text:
            raise ValueError(name)
        if "4.8.stable.official.6b1d9928d" not in text or text.count("AUTHORED_CONDITIONS_REMOTE_STOP ") != stops:
            raise ValueError(name)
    rows = [json.loads(line.split(" ", 1)[1]) for line in logs.read("debug.log").decode().splitlines()
            if line.startswith("AUTHORED_CONDITIONS_REMOTE_EVALUATED ")]
with ZipFile(here.parent / "stable-4.8-watch-arguments/logs.zip") as archive:
    cs = archive.read("managed-full/reference.log").decode()
    answers = [line[9:] for line in cs.splitlines() if line.startswith("WATCH_CS ")]
    if "4.8.stable.mono.official.6b1d9928d" not in cs or not cs.strip().endswith("[exit 0]"):
        raise ValueError("reference engine")
values = [v if isinstance(v, str) else json.dumps(v) for _, _, v in rows[:19]]
if len(rows) != 44 or len(answers) != 19 or values != answers:
    raise ValueError((values, answers))
print("remote replies=44 matching .NET values=19 processes=6 exits=0")
