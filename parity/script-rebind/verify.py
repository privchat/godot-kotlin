"""Independently check the archived input, script lifetimes and Metal output (Pillow)."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image

directory = Path(sys.argv[1])
result = json.loads((directory / "result.json").read_text())
assert result["passed"] and result["same_language_frames"]
assert len(result["runs"]) == 8
rows = ["BORROW_UI step=derived answer=target attacks for 15 hits=1",
        "BORROW_UI step=repeat answer=target attacks for 15 hits=2",
        "BORROW_UI step=wrong answer=missing hits=-1",
        "BORROW_UI step=rebound answer=target attacks for 24 hits=1",
        "BORROW_UI step=freed answer=missing hits=-2"]
colors = {"derived": (0, 255, 0), "repeat": (255, 255, 0), "wrong": (255, 0, 0),
          "rebound": (0, 0, 255), "freed": (0, 0, 0)}
references = {}


def check(log, language, interaction):
    assert log.rstrip().endswith("[exit 0]")
    assert [s for s in log.splitlines() if s.startswith("BORROW_UI")] == [
        *rows, interaction, "BORROW_UI_RESULT passed=true released=true"]
    if language == "kotlin":
        assert "script counters: created=3 freed=3 recreated=0 instance_create=4 instance_create_fail=0 base_refused=0 instance_free=4 " in log


with ZipFile(directory / "evidence.zip") as archive:
    assert archive.testzip() is None
    assert json.loads(archive.read("result.json")) == result
    for language in ("kotlin", "csharp"):
        control = archive.read(f"official-{language}.log").decode()
        assert "--headless" in control and result["official_headless"][language]["passed"]
        check(control, language, "BORROW_UI_API signals=5")
        for thread in ("safe", "separate"):
            for backend, method in (("mobile", "Forward Mobile"), ("forward_plus", "Forward+")):
                key = f"{thread}-{language}-{backend}"
                run = result["runs"][key]
                assert run["passed"] and run["exit"] == 0
                log = archive.read(f"{key}/engine.log").decode()
                assert f"--render-thread {thread}" in log and f" - {method} - Using Device" in log and "Metal " in log
                assert "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0" in log
                check(log, language, "BORROW_UI_INPUT clicks=5 outside=0 pixels=true")
                for stage, color in colors.items():
                    data = archive.read(f"{key}/{stage}.png")
                    digest = hashlib.sha256(data).hexdigest()
                    assert digest == run["screenshots"][stage + ".png"] == references.setdefault((backend, stage), digest)
                    image = Image.open(BytesIO(data)).convert("RGB")
                    assert image.size == (480, 260)
                    assert image.crop((200, 32, 360, 160)).getcolors() == [(160 * 128, color)], (key, stage)
print("Verified 2 headless controls, 8 passive windows, 40 frames, 819200 status pixels.")
