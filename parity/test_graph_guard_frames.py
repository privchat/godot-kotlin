"""Replay the captured Metal frames and challenge every expected port and wire state."""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from PIL import Image

from graph_guard_frames import GROUPS, check_frame
from passive_tooltip_matrix import frame_matches, ROOT


def verify():
    count = rejected = 0
    with ZipFile(ROOT / "logs/development/stable-4.8-graph-guard-frames/runs.zip") as archive:
        for entry in archive.namelist():
            if not entry.endswith(".png"):
                continue
            name = Path(entry).name
            image = Image.open(BytesIO(archive.read(entry))).convert("RGB")
            check_frame(image, name)
            count += 1
            for x in (24, 124, 215, 340, 440, None):
                bad = image.copy() if x is not None else Image.new("RGB", image.size)
                if x is not None:
                    bad.putpixel((x, 109), (255, 0, 0))
                try:
                    check_frame(bad, name)
                except ValueError:
                    rejected += 1
                else:
                    raise ValueError((entry, x))
    if count != 232 or rejected != 1392:
        raise ValueError((count, rejected))
    if (not frame_matches(GROUPS, set(GROUPS), GROUPS)
            or frame_matches(dict.fromkeys(GROUPS, "same"), set(GROUPS), GROUPS)
            or frame_matches({**GROUPS, "valid-end.png": "other"}, set(GROUPS), GROUPS)):
        raise ValueError("state grouping error")
    print(count, "frames accepted,", rejected, "mutations rejected, five state groups checked")


if __name__ == "__main__":
    verify()
