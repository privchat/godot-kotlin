"""Check nullable scene slots in archived official, paired and exported runs."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image

folder = Path(sys.argv[1])
order = {"live": "-A-BA-", "text": "-A-BA-", "moved": "B-A-B-", "binary": "B-A-B-", "cleared": "---"}
quiet = "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0"


def check_trace(log, native):
    expected = []
    for name, slots in order.items():
        sizes = "+".join({"A": "16", "B": "24", "-": "-"}[s] for s in slots)
        expected.append(f"SLOT_UI step={name} looks={sizes} squad={'+'.join(slots)} identity=true")
    assert [s for s in log.splitlines() if s.startswith("SLOT_UI")] == expected + ["SLOT_UI_RESULT passed=true released=true"]
    assert "ERROR:" not in log and "leaked at exit" not in log
    if native:
        for key in ("instance_create=4 ", "instance_free=4 ", "instances_alive=0 ", "boundary=0 ", "owned_live=0]"):
            assert key in log, key


def check_images(z, prefix, hashes, size):
    result = []
    for index, name in enumerate(order):
        file = name + ".png"
        data = z.read(prefix + file)
        assert hashlib.sha256(data).hexdigest() == hashes[file]
        img = Image.open(BytesIO(data)).convert("RGB")
        assert img.size == size
        result.append(img.crop((0, 0, 480, 260)).tobytes())
        remaining = img.copy()
        for y, slots in enumerate(list(order.values())[:index + 1]):
            for x, slot in enumerate(slots):
                box = (12 + x * 76, 8 + y * 50, 80 + x * 76, 48 + y * 50)
                tile = img.crop(box)
                if slot == "-":
                    assert tile.getcolors() == [(68 * 40, (0, 0, 0))]
                else:
                    paper, ink = ((0, 0, 255), (0, 255, 0)) if slot == "A" else ((255, 255, 0), (255, 0, 0))
                    assert tile.getpixel((0, 0)) == paper and any(color == ink for _, color in tile.getcolors(68 * 40))
                remaining.paste((77, 77, 77), box)
            if y in (1, 3):
                assert img.crop((0, 8 + y * 50, 480, 48 + y * 50)).tobytes() == img.crop(
                    (0, 8 + (y - 1) * 50, 480, 48 + (y - 1) * 50)).tobytes()
        assert remaining.getcolors() == [(size[0] * size[1], (77, 77, 77))]
    return result


previous = folder.parent / "stable-4.8-method-callback"
with (ZipFile(folder / "pair.zip") as pair, ZipFile(folder / "apps.zip") as apps,
      ZipFile(previous / "headless.zip") as original):
    assert pair.testzip() is None and apps.testzip() is None
    ref, report = [json.loads(z.read("result.json")) for z in (pair, apps)]
    assert ref == json.loads((folder / "pair.json").read_text())
    assert report == json.loads((folder / "apps.json").read_text())
    assert ref["passed"] and ref["same_language_frames"] and ref["engine_commit"].startswith("6b1d9928d")
    assert report["passed"] and report["distinct_uuids"] and report["pck_matches"]
    for language in ("kotlin", "csharp"):
        log = pair.read("official-" + language + ".log").decode()
        assert "official.6b1d9928d" in log and log.rstrip().endswith("[exit 0]")
        check_trace(log, language == "kotlin")
    for method, renderer in (("mobile", "Forward Mobile"), ("forward_plus", "Forward+")):
        for thread in ("safe", "separate"):
            key = method + "-" + thread
            captures = []
            for language in ("csharp", "kotlin"):
                name = thread + "-" + language + "-" + method
                log = pair.read(name + "/engine.log").decode()
                assert quiet in log and f"--render-thread {thread}" in log
                assert "Metal " in log and f" - {renderer} - Using Device" in log
                check_trace(log, language == "kotlin")
                captures.append(check_images(pair, name + "/", ref["runs"][name]["screenshots"], (480, 260)))
            for variant, tag in (("debug", "macos"), ("release", "macos-release")):
                product = report["products"][variant]
                assert product["passed"] and product["signature_exit"] == product["export_exit"] == 0
                assert product["library_uuid"] == json.loads(original.read(tag + "-export.json"))["product_dylib_uuid"]
                prefix = variant + "-slots-" + key + "-"
                launcher = apps.read(prefix + "launcher.log").decode()
                assert quiet in launcher and "PASSIVE_LAUNCHSERVICES registered=true window=true" in launcher
                assert f"--render-thread {thread}" in launcher and f"--rendering-method {method}" in launcher
                log = apps.read(prefix + "app.log").decode()
                assert "Metal " in log and f" - {renderer} - Using Device" in log
                assert "PROBE_CLEANUP scene=slot_roundtrip_probe failures=0" in log
                check_trace(log, True)
                verdict = json.loads(apps.read(prefix + "probe-result.json"))
                assert verdict["callables_balanced"] and len(verdict["cleanup"]) == 7 and not any(verdict["cleanup"].values())
                captures.append(check_images(apps, prefix, product["slots"][key]["frames"], (960, 540)))
            assert all(images == captures[0] for images in captures)
print("Verified 2 official runs and 80 Metal frames, including serialized slot layout, colors and labels.")
