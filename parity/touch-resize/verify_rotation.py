"""Recompute all seven touch capture frames for both languages and three renderers."""
from pathlib import Path
import sys
import hashlib
import json
from io import BytesIO
from zipfile import ZipFile

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify_interaction_matrix import DEVICES, QUIET, expected, pixels, trace, verify

folder = Path(sys.argv[1])
steps = "down cross cancel reuse finish rotate retarget".split()
commit = json.loads((Path(__file__).resolve().parents[2] / "tools.lock.json").read_text())["engine_commit"]
with ZipFile(folder / "pair.zip") as archive:
    report = json.loads(archive.read("result.json"))
    assert report["passed"] and report["same_language_frames"] and report["engine_commit"] == commit
    assert len(report["runs"]) == 12
    for lang in ("kotlin", "csharp"):
        log = archive.read(f"official-{lang}.log").decode()
        assert "--headless" in log and ".official." + commit[:9] in log and log.rstrip().endswith("[exit 0]")
        trace(log, "RESIZE_UI", expected("touch", "RESIZE_UI", steps, True))
        for method, renderer in DEVICES.items():
            for thread in ("safe", "separate"):
                key = f"{thread}-{lang}-{method}"
                run = report["runs"][key]
                log = archive.read(key + "/engine.log").decode()
                assert QUIET in log and f"--render-thread {thread}" in log and f" - {renderer} - Using Device" in log
                assert run["passed"] and run["exit"] == 0
                trace(log, "RESIZE_UI", expected("touch", "RESIZE_UI", steps, False))
                for i, step in enumerate(steps):
                    name = step + ".png"
                    data = archive.read(key + "/" + name)
                    assert hashlib.sha256(data).hexdigest() == run["screenshots"][name]
                    im = Image.open(BytesIO(data))
                    assert im.size == (480, 260) and im.mode == ("RGBA" if method == "gl_compatibility" else "RGB")
                    pixels("touch", i, im)
print("Verified 2 official headless runs, 12 passive windows, 84 frames, 10483200 pixels.")

if "--apps" in sys.argv:
    assert verify(folder, rotation_only=True) == {"touch": 168}
    with ZipFile(folder / "apps.zip") as apps, ZipFile(folder.parent / "stable-4.8-main-refresh/logs.zip") as baseline:
        products = json.loads(apps.read("result.json"))["products"]
        for variant, tag in (("debug", "macos"), ("release", "macos-release")):
            report = json.loads(baseline.read(tag + "-export.json"))
            assert products[variant]["library_uuid"] == report["product_dylib_uuid"]
            for row in products[variant]["touch"].values():
                assert len(set(row["frames"].values())) == 7 and not row["frame_mismatches"]
    print("Verified both product UUIDs and 84 additional packaged frames across 12 runs.")
