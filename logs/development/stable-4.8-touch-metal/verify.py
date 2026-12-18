from io import BytesIO
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image

folder = Path(__file__).resolve().parent
sys.path.insert(0, str(folder.parents[2] / "parity"))
from touch_pixels import check, PAIR, RESIZE
from verify_interaction_matrix import expected

frames = 0
with ZipFile(folder / "runs.zip") as z:
    groups = {}
    for mapped, prefix in ((False, "canvas-test2/"), (True, "canvas-test3/")):
        report = json.loads(z.read(prefix + "report.json"))
        assert report["stock_control"] != mapped
        engines = (report["editor"], report["mono"])
        if not mapped:
            original = engines
        assert engines == original
        for scene in (("subviewport-touch", "touch-resize") if mapped else ("subviewport-touch",)):
            pair = scene == "subviewport-touch"
            marker, steps = ("TOUCH_PAIR", PAIR) if pair else ("RESIZE_UI", RESIZE)
            for lang in ("kotlin", "csharp"):
                for method in ("mobile", "forward_plus"):
                    for thread in ("safe", "separate"):
                        key = "-".join((scene, lang, method, thread))
                        run = report["runs"][key]
                        log = z.read(prefix + key + "/engine.log").decode()
                        assert run["exit"] == 0 and log.rstrip().endswith("[exit 0]")
                        assert "ERROR:" not in log and "leaked" not in log
                        assert "--headless" in log and ("--mapped" in log.splitlines()[0]) == mapped
                        assert "HEADLESS_LOCAL_METAL device= Apple M3 Max" in log
                        assert f"OFFSCREEN_CANVAS method= {method}" in log
                        assert [s for s in log.splitlines() if s.startswith("CANVAS_RENDER_MAIN=")] == [
                            "CANVAS_RENDER_MAIN=" + str(thread == "safe").lower()]
                        trace = [s for s in log.splitlines() if s.startswith(marker)]
                        if pair:
                            wanted = [f"TOUCH_PAIR {s} drawn=true edge={str(mapped or s in ('exact','unit')).lower()} start=true drag=true finish=true" for s in steps]
                            wanted.append("TOUCH_PAIR_RESULT passed=true released=true")
                        else:
                            wanted = expected("touch", marker, steps, False)
                        assert trace == run["trace"] == wanted
                        if lang == "kotlin":
                            count = 10 if pair else 2
                            for field in (f"instance_create={count}", f"instance_free={count}", "instances_alive=0"):
                                assert field in log.split()
                        for step in steps:
                            data = z.read(prefix + key + "/" + step + ".png")
                            digest = hashlib.sha256(data).hexdigest()
                            assert digest == run["frames"][step] == groups.setdefault((scene, step), digest)
                            check(Image.open(BytesIO(data)), marker, step, mapped, False)
                            frames += 1
print("Verified", frames, "Metal frames,", frames * 480 * 260, "pixels across 24 runs")
