"""Check archived native tooltip pixels, callback positions and pre-fix exits."""
import hashlib
import json
import re
import sys
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

folder = Path(sys.argv[1])
fixed = json.loads((folder.parent / "stable-4.8-shortcut-routing/inputs.json").read_text())["engines"]
steps = ["inside", "outside", "unclipped", "hidden", "restored"]
positions = {"inside": (10, 10), "unclipped": (75, 15), "restored": (20, 20)}


def check(log):
    assert re.findall(r"^CLIP_UI (\w+) hit=true$", log, re.M) == steps
    assert "CLIP_UI_RESULT passed=true released=true" in log and log.rstrip().endswith("[exit 0]")
    for step, point in positions.items():
        x, y = re.search(rf"LOCAL {step} at=\(([^,]+), ([^)]+)\)", log).groups()
        assert abs(float(x) - point[0]) < 0.001 and abs(float(y) - point[1]) < 0.001
        assert f"DETAIL {step} text=custom:{step} hint" in log


with ZipFile(folder / "windows.zip") as z:
    assert z.testzip() is None
    for phase in ("before", "after"):
        report = json.loads(z.read(phase + "/result.json"))
        assert not report["passed"] and len(report["runs"]) == 12
        for language in ("kotlin", "csharp"):
            log = z.read(f"{phase}/official-{language}.log").decode()
            assert ".official.6b1d9928d" in log and "--headless" in log
            check(log)
        for thread in ("safe", "separate"):
            for backend in ("mobile", "forward_plus", "gl_compatibility"):
                for lang in ("kotlin", "csharp"):
                    name = f"{thread}-{lang}-{backend}"
                    row = report["runs"][name]
                    log = z.read(f"{phase}/{name}/engine.log").decode()
                    failed = phase == "before" and thread == "separate" and backend != "gl_compatibility"
                    assert f"--render-thread {thread}" in log and f"--rendering-method {backend}" in log
                    if phase == "after" and name == "safe-kotlin-mobile":
                        assert not row["passed"] and "activated=true front_unchanged=false pointer_unchanged=true timeout=false child_exit=15" in log
                        continue
                    assert "activated=false front_unchanged=true pointer_unchanged=true timeout=false" in log
                    if failed:
                        assert row["exit"] == 11 and "child_exit=11" in log and not row["passed"]
                        continue
                    check(log)
                    assert row["passed"] and row["exit"] == 0
                    if phase == "after":
                        assert report["binaries"][f"{thread}-{lang}"] == fixed["mono" if lang == "csharp" else "ordinary"]
                    for step in positions:
                        png = f"{step}.png"
                        data = z.read(f"{phase}/{name}/{png}")
                        assert hashlib.sha256(data).hexdigest() == row["screenshots"][png]
                        im = Image.open(BytesIO(data)).convert("RGB")
                        assert im.width > 40 and im.height > 10 and im.getcolors(16) is None
                        assert data == z.read(f"{phase}/{thread}-csharp-{backend}/{png}")
print("Verified 4 baseline exits, 11 fixed windows, 33 fixed captures and 1 activation failure. Matrix NOT passed.")
