"""Recompute both game controls' complete painted areas, independent of the captured C# image."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image

folder = Path(sys.argv[1])
green, blue, yellow, red = (0, 255, 0), (0, 0, 255), (255, 255, 0), (255, 0, 0)
# Screen coordinates derived from container offset plus child position times shrink.
layout = {
    "down": (4, (304, 142), green, (56, 42), blue, "1:2:down", "1:7:down"),
    "cross": (3, (342, 162), green, (42, 33), blue, "2:2:drag", "2:7:drag"),
    "cancel": (3, (342, 162), green, (42, 33), red, "2:2:drag", "3:7:cancel"),
    "reuse": (3, (342, 162), yellow, (42, 33), red, "4:2:up", "3:7:cancel"),
    "finish": (2, (356, 174), yellow, (36, 28), red, "6:7:up", "3:7:cancel"),
}
expected = [f"RESIZE_UI step={step} a={v[-2]} b={v[-1]}" for step, v in layout.items()]
expected.append("RESIZE_UI_RESULT passed=true released=true")
quiet = "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0"


def trace(log):
    assert "ERROR:" not in log and "leaked at exit" not in log and "Mismatch" not in log
    assert [line for line in log.splitlines() if line.startswith("RESIZE_UI")] == expected


def frames(bundle, prefix, size, hashes):
    assert set(hashes) == {name + ".png" for name in layout}
    for step, (scale, a, color_a, b, color_b, *_) in layout.items():
        name = step + ".png"
        data = bundle.read(prefix + name)
        assert hashlib.sha256(data).hexdigest() == hashes[name]
        image = Image.open(BytesIO(data)).convert("RGB")
        assert image.size == size
        ideal = Image.new("RGB", size, (77, 77, 77))
        for (x, y), color in [(a, color_a), (b, color_b)]:
            ideal.paste(color, (x, y, x + 14 * scale, y + 12 * scale))
        assert image.tobytes() == ideal.tobytes(), prefix + name


previous = folder.parent / "stable-4.8-method-callback"
with (ZipFile(folder / "pair.zip") as pair, ZipFile(folder / "apps.zip") as apps,
      ZipFile(previous / "headless.zip") as original):
    assert pair.testzip() is None and apps.testzip() is None
    ref, report = [json.loads(z.read("result.json")) for z in (pair, apps)]
    assert ref == json.loads((folder / "pair.json").read_text())
    assert report == json.loads((folder / "apps.json").read_text())
    assert ref["passed"] and ref["same_language_frames"] and ref["engine_commit"].startswith("6b1d9928d")
    assert report["passed"] and report["distinct_uuids"] and report["pck_matches"]
    assert ref["kotlin_dylib_sha256"] == json.loads((previous / "csharp-reference.json").read_text())["kotlin_runtime"]["begin"]["deployed_library_sha256"]
    for language in ("kotlin", "csharp"):
        official = pair.read("official-" + language + ".log").decode()
        assert "official.6b1d9928d" in official and official.rstrip().endswith("[exit 0]")
        trace(official)
    for variant, tag in (("debug", "macos"), ("release", "macos-release")):
        product = report["products"][variant]
        assert product["passed"] and product["signature_exit"] == product["export_exit"] == 0
        assert product["library_uuid"] == json.loads(original.read(tag + "-export.json"))["product_dylib_uuid"]
        assert quiet in apps.read(variant + "-launcher.log").decode()
        mouse = apps.read(variant + "-app.log").decode()
        assert "focused=false" in mouse and "clicks=1" in mouse and "dropped=payload@20,30->50,40" in mouse
    for method, renderer in (("mobile", "Forward Mobile"), ("forward_plus", "Forward+")):
        for thread in ("safe", "separate"):
            key = method + "-" + thread
            for language in ("kotlin", "csharp"):
                name = thread + "-" + language + "-" + method
                log = pair.read(name + "/engine.log").decode()
                assert quiet in log and f"--render-thread {thread}" in log
                assert "Metal " in log and f" - {renderer} - Using Device" in log
                trace(log)
                frames(pair, name + "/", (480, 260), ref["runs"][name]["screenshots"])
            for variant in ("debug", "release"):
                prefix = variant + "-touch-" + key + "-"
                launcher = apps.read(prefix + "launcher.log").decode()
                assert quiet in launcher and "PASSIVE_LAUNCHSERVICES registered=true window=true" in launcher
                assert f"--render-thread {thread}" in launcher and f"--rendering-method {method}" in launcher
                log = apps.read(prefix + "app.log").decode()
                assert "Metal " in log and f" - {renderer} - Using Device" in log
                assert "PROBE_CLEANUP scene=touch_resize_probe failures=0" in log
                trace(log)
                verdict = json.loads(apps.read(prefix + "probe-result.json"))
                assert verdict["callables_balanced"] and len(verdict["cleanup"]) == 7 and not any(verdict["cleanup"].values())
                frames(apps, prefix, (960, 540), report["products"][variant]["touch"][key]["frames"])
print("Verified 2 headless runs, 18 window launches, 80 frames and 25,728,000 RGB pixels.")
