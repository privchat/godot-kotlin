"""Offline replay of the scalar Inspector and packaged runtime evidence."""
from io import BytesIO
from verify_products import verify_products
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image

root = Path(sys.argv[1])
defaults = dict(lives=3, speed=10, stance=1, count=4)
inputs = dict(lives=4294967296, speed=101, stance=3, count=4294967296)
corrected = dict(lives=-2147483648, speed=100, stance=2, count=4294967296)
quiet = "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0"


def clean(z, name):
    log = z.read(name + ".log").decode()
    assert log.rstrip().endswith("[exit 0]") and "ERROR:" not in log and "leaked at exit" not in log
    return log


def edits(key, window):
    for step in ("initial", "write", "undo", "redo"):
        yield step, key, (inputs if step in ("write", "redo") else defaults)[key]
    if window:
        for step in ("revert", "revert_undo", "revert_redo"):
            yield step, key, (inputs if step == "revert_undo" else defaults)[key]


def overrides(scene):
    return {k: int(v) for k, _, v in (line.partition(" = ") for line in scene.splitlines()) if k in defaults}


with ZipFile(root / "inspector.zip") as z:
    assert z.testzip() is None
    for prefix in ("prior/", "current/"):
        report = json.loads(z.read(prefix + "result.json"))
        current = prefix == "current/"
        for lang in ("csharp", "kotlin"):
            kt = lang == "kotlin"
            for window in ([False, True] if current else [False]):
                name = lang + ("-window" if window else "")
                log = clean(z, prefix + name)
                assert report[name]["passed"] and report[name]["exit"] == 0 and "SCALAR_RESULT failures=0" in log
                steps = [item for key in defaults for item in edits(key, window)]
                if window:
                    assert quiet in log and "Metal " in log
                    assert not overrides(z.read(prefix + name + "-reverted.tscn").decode())
                    steps.extend(("before_save", k, v) for k, v in defaults.items())
                if current and kt:
                    for domain in ("flags -128:127", "tier -32768:32767", "mask 0:4294967295", "big 0:9223372036854775807"):
                        assert "DOMAIN " + domain in log
                steps.extend(("corrected", k, v) for k, v in corrected.items())
                expected = []
                for step, k, v in steps:
                    warn = current and kt and k in ("lives", "stance") and v == inputs[k]
                    expected.append(f"SCALAR key={k} step={step} value={v} warning={str(warn).lower()} ok=true")
                assert expected == report[name]["trace"] == [s for s in log.splitlines() if s.startswith("SCALAR ")]
            reload_log = clean(z, prefix + lang + "-reload")
            assert "SCALAR_RELOAD_RESULT passed=true" in reload_log
            if kt:
                assert "prop_set_fail=2 " in reload_log and "instances_alive=0 " in reload_log
            expected = []
            for scene, values in (("invalid", inputs), ("corrected", corrected)):
                assert overrides(z.read(prefix + lang + "-" + scene + ".tscn").decode()) == values
                actual = values if scene == "corrected" else dict(inputs, lives=3 if kt else 0, stance=1 if kt else 3)
                for key in ("lives", "speed", "count", "stance"):
                    v = actual[key]
                    field = ("IDLE", "GUARD", "CHARGE", "3")[v] if key == "stance" else str(v)
                    expected.append(f"SCALAR_RELOAD scene={scene} key={key} value={v} field={field} ok=true")
            assert expected == [s for s in reload_log.splitlines() if s.startswith("SCALAR_RELOAD ")]
    for key in ("lives", "stance"):
        data = z.read("current/" + key + ".png")
        image = Image.open(BytesIO(data)).convert("RGB")
        assert image.width > 100 and image.height > 20 and image.getextrema()[0][1] > 128
        assert "SCALAR_RECT " + key in z.read("current/kotlin-window.log").decode()
    print("Inspector, native revert and runtime reloads verified.")

verify_products(root, report["binding"])
