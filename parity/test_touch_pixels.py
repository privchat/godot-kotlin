"""Replay archived macOS window captures without activating any window."""
import hashlib
import json
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from PIL import Image
from touch_pixels import PAIR, RESIZE, check

logs = Path(__file__).resolve().parents[1] / "logs/development"
counts = {"accepted": 0, "rejected": 0}


def replay(image, marker, step, mapped, gl, packaged=False):
    check(image, marker, step, mapped, gl, packaged=packaged)
    counts["accepted"] += 1
    # Corrupt the far background and one edge pixel of each actual control.
    rgb = image.convert("RGB")
    green = rgb.getchannel("G").point(lambda n: 255 if n > 200 else 0).getbbox()
    blue = rgb.getchannel("B").point(lambda n: 255 if n > 200 else 0).getbbox()
    if not blue:
        # Red second tile. Exclude the yellow first tile.
        from PIL import ImageChops
        blue = ImageChops.subtract(rgb.getchannel("R"), rgb.getchannel("G")).getbbox()
    assert green and blue
    for point in ((image.width - 1, image.height - 1), (green[2] - 1, green[3] - 1), blue[:2]):
        wrong = image.copy()
        wrong.putpixel(point, (255, 0, 255, 255) if gl else (255, 0, 255))
        try:
            check(wrong, marker, step, mapped, gl, packaged=packaged)
        except ValueError:
            counts["rejected"] += 1
        else:
            raise AssertionError((marker, step, point))


def load_image(archive, key, digest):
    data = archive.read(key)
    assert hashlib.sha256(data).hexdigest() == digest
    return Image.open(BytesIO(data))


for name, prefix, marker, steps, expected_runs in (
        ("subviewport-touch/raw-logs", "matrix-final/", "TOUCH_PAIR", PAIR, 8),
        ("touch-rotation/pair", "", "RESIZE_UI", RESIZE, 12)):
    with ZipFile(logs / f"stable-4.8-{name}.zip") as archive:
        report = json.loads(archive.read(prefix + "result.json"))
        assert report["passed"] and len(report["runs"]) == expected_runs
        for run, row in report["runs"].items():
            assert row["passed"] and row["exit"] == 0 and "desktop-change" not in run
            for step in steps:
                file = step + ".png"
                image = load_image(archive, prefix + run + "/" + file, row["screenshots"][file])
                replay(image, marker, step, False, "gl_compatibility" in run)
                if step == "both":
                    # Same 323x163 layout as the mapped resize starting frame.
                    replay(image, "RESIZE_UI", "down", True, False)

with ZipFile(logs / "stable-4.8-touch-rotation/apps.zip") as archive:
    report = json.loads(archive.read("result.json"))
    assert report["passed"]
    for variant in ("debug", "release"):
        runs = report["products"][variant]["touch"]
        assert len(runs) == 6
        for run, row in runs.items():
            assert row["passed"] and row["launcher_exit"] == 0
            for step in RESIZE:
                file = step + ".png"
                image = load_image(archive, f"{variant}-touch-{run}-{file}", row["frames"][file])
                replay(image, "RESIZE_UI", step, False, "gl_compatibility" in run, True)
print(counts)
assert counts == {"accepted": 216, "rejected": 648}
