"""Replay packaged GPU pixels, control cases and C# correspondence."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image

folder = Path(__file__).resolve().parent
sys.path.insert(0, str(folder.parents[2] / "parity"))
from touch_pixels import PAIR, RESIZE, check

count = matched = 0
with ZipFile(folder / "resize.zip") as resize, ZipFile(folder / "products.zip") as z, ZipFile(folder.parent / "stable-4.8-touch-metal/runs.zip") as cs, \
        ZipFile(folder.parent / "stable-4.8-touch-mapped/runs.zip") as stock:
    report = json.loads(z.read("report.json"))
    assert report["canvas"]["official_tpz_sha256"] == report["tpz"]
    assert len({p["library_uuid"] for p in report["products"].values()}) == 2
    assert len({p["pck_sha256"] for p in report["products"].values()}) == 1
    for variant in ("debug", "release"):
        product = report["products"][variant]
        assert product["passed"] and product["artifact_matches"] and product["skipped_kt_sources"] == 429
        assert product["signature_exit"] == product["export_exit"] == 0
        for action in ("codesign", "export"):
            assert z.read(f"{variant}-{action}.log").rstrip().endswith(b"[exit 0]")
        assert len(product["runs"]) == 16
        for scene, marker, steps in (("subviewport-touch", "TOUCH_PAIR", PAIR), ("touch-resize", "RESIZE_UI", RESIZE)):
            for mode in ("stock", "mapped"):
                mapped = mode == "mapped"
                language = json.loads(stock.read(f"{scene}-{mode}-2/official.json"))["official_headless"]["csharp"]
                assert language["passed"]
                for method in ("mobile", "forward_plus"):
                    for thread in ("safe", "separate"):
                        name = f"{scene}-{mode}-{method}-{thread}"
                        key = variant + "-" + name
                        row = product["runs"][name]
                        raw = z.read(key + ".log")
                        assert hashlib.sha256(raw).hexdigest() == row["log_sha256"]
                        log = raw.decode()
                        assert "ERROR:" not in log and "leaked" not in log and log.rstrip().endswith("[exit 0]")
                        assert "HEADLESS_LOCAL_METAL device= Apple M3 Max" in log and "--headless" in log
                        assert "OFFSCREEN_CANVAS method= " + method in log
                        assert [s for s in log.splitlines() if s.startswith("CANVAS_RENDER_MAIN=")] == [
                            "CANVAS_RENDER_MAIN=" + str(thread == "safe").lower()]
                        assert row["exit"] == row["cleanup"]["failures"] == 0 and row["cleanup"]["callables_balanced"]
                        assert len(row["cleanup"]["cleanup"]) == 7 and not any(row["cleanup"]["cleanup"].values())
                        assert row["trace"] == [s for s in log.splitlines() if s.startswith(marker)]
                        assert row["trace"] == [s.replace("drawn=false", "drawn=true") for s in language["trace"]]
                        assert row["frames"] == report["products"]["debug"]["runs"][name]["frames"]
                        for step in steps:
                            data = z.read(f"{key}/{step}.png")
                            assert row["frames"][step] == hashlib.sha256(data).hexdigest()
                            image = Image.open(BytesIO(data))
                            check(image, marker, step, mapped, False, packaged=True)
                            count += 1
                            group = 3 if mapped else (2 if scene == "subviewport-touch" else 4)
                            path = f"canvas-test{group}/{scene}-csharp-{method}-{thread}/{step}.png"
                            source = resize if group == 4 else cs
                            pair = json.loads(source.read(f"canvas-test{group}/report.json"))["runs"]
                            raw_image = source.read(path)
                            assert hashlib.sha256(raw_image).hexdigest() == pair[f"{scene}-csharp-{method}-{thread}"]["frames"][step]
                            assert pair[f"{scene}-csharp-{method}-{thread}"]["trace"] == row["trace"]
                            other = Image.open(BytesIO(raw_image))
                            assert image.crop((0, 0, 480, 260)).tobytes() == other.tobytes()
                            matched += 1
assert (count, matched) == (192, 192)
print("Verified 32 runs,", count, "frames,", count * 960 * 540, "pixels,", matched, "C# frame comparisons")
with ZipFile(folder / "official.zip") as archive:
    stock = json.loads(archive.read("report.json"))
    assert "canvas" not in stock and stock["tpz"] == report["tpz"]
    for variant in ("debug", "release"):
        product = stock["products"][variant]
        assert product["passed"] and product["library_uuid"] == report["products"][variant]["library_uuid"]
        assert product["engine_uuid"] != report["products"][variant]["engine_uuid"]
        assert len(product["runs"]) == 4
        for name, row in product["runs"].items():
            raw = archive.read(variant + "-" + name + ".log")
            assert hashlib.sha256(raw).hexdigest() == row["log_sha256"]
            assert b"4.8.stable.official.6b1d9928d" in raw and raw.rstrip().endswith(b"[exit 0]")
            assert row["exit"] == row["cleanup"]["failures"] == 0 and not any(row["cleanup"]["cleanup"].values())
            assert [line.replace("drawn=false", "drawn=true") for line in row["trace"]] == report[
                "products"][variant]["runs"][name + "-mobile-safe"]["trace"]
print("Verified 8 stock application controls")
