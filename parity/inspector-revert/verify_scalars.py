"""Replay native Inspector clicks, typed fields, the two scene revisions and icon masks."""
from io import BytesIO
import json
from pathlib import Path
import sys
import subprocess
from zipfile import ZipFile

from PIL import Image, ImageChops

from verify_products import verify_products


EDITED = dict(lives="27", count="4294967296", ratio="2.5", pace="4.25", armed="true",
              speed="41", stance="2", label='"edited"', tag='&"changed"')
ZERO = dict(lives="0", count="0", ratio="0.0", pace="0.0", armed="false",
            speed="0", stance="0", label='""', tag='&""')


def field(key, value, kt):
    if key == "stance":
        return {"2": "CHARGE", "0": "IDLE"}[value]
    if key == "pace" and value == "0.0" and not kt:
        return "0"
    return value.strip('&"')


def log(z, name):
    text = z.read(name + ".log").decode()
    assert text.rstrip().endswith("[exit 0]") and "ERROR:" not in text and "leaked at exit" not in text, name
    return text


def replay(z, lang, window):
    name = lang + ("-window" if window else "")
    kt = lang == "kotlin"
    text = log(z, name)
    report = json.loads(z.read("result.json"))[name]
    assert report["passed"] and report["exit"] == 0 and "SCALAR_RESULT failures=0" in text
    if kt:
        assert "instances_alive=0 " in text and "prop_set_fail=0 " in text
    if window:
        assert "kotlin_passive.6b1d9928d" in text and "Metal " in text
        assert "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0" in text
        assert [s.split()[1] for s in text.splitlines() if s.startswith("REVERT ")] == list(EDITED)
    else:
        assert "official.6b1d9928d" in text and "--headless" in text and "REVERT " not in text
    expected = []
    for key in EDITED:
        for step, row in (("loaded", EDITED), ("clicked", ZERO), ("undo", EDITED), ("redo", ZERO)):
            value = row[key]
            answer = ZERO[key] if kt else "null"
            expected.append(f"SCALAR key={key} step={step} value={value} field={field(key, value, kt)} revert={answer} ok=true")
    assert report["trace"] == [s for s in text.splitlines() if s.startswith("SCALAR ")] == expected, name
    saved = z.read(name + "-saved.tscn").decode()
    assert 'path="res://base.tscn"' in saved and saved.count("instance=ExtResource(") == 2
    root, unit = saved.split('[node name="Unit"')
    assert set(s for s in root.splitlines() if " = " in s) == {f"{k} = {v}" for k, v in ZERO.items()}
    assert unit.splitlines()[1:] == ["lives = 27", "speed = 42", "stance = 0"]
    for revision, parent in ((1, "lives = 12\nstance = 2"), (2, "lives = 19\nstance = 0")):
        assert parent in z.read(f"{name}-base{revision}.tscn").decode()
        game = log(z, f"{name}-reload{revision}")
        assert "official.6b1d9928d" in game and "--headless" in game and "INHERIT_RESULT passed=true" in game
        assert [s for s in game.splitlines() if s.startswith("INHERIT ")] == [
            f"INHERIT {k} {v} field={field(k, v, kt)} ok=true" for k, v in ZERO.items()]


def verify(root):
    with ZipFile(root / "before.zip") as old, ZipFile(root / "after.zip") as new:
        assert old.testzip() is None and new.testzip() is None
        for source in ("ExportScalarStore.cs", "export_scalar_store.kt"):
            assert old.read(source) == new.read(source)
        failures = old.read("kotlin-window.log").decode()
        assert failures.rstrip().endswith("[exit 1]") and "SCALAR_RESULT failures=16" in failures
        assert [s.split()[1] for s in failures.splitlines() if "step=clicked" in s and "ok=false" in s] == [
            "key=" + k for k in list(EDITED)[2:]]
        for lang in ("csharp", "kotlin"):
            for window in (False, True):
                replay(new, lang, window)
        for key in EDITED:
            for stage in ("override", "base"):
                masks = []
                for lang in ("csharp", "kotlin"):
                    image = Image.open(BytesIO(new.read(f"{lang}-Derived-{key}-{stage}.png"))).convert("L")
                    w, h = image.size
                    assert w >= 300 and h >= 30
                    icon = image.crop((w // 2 - 43, 1, w // 2 - 4, h - 1)).point(lambda v: 255 if v >= 155 else 0)
                    count = icon.histogram()[255]
                    assert (count > 60 if stage == "override" or lang == "csharp" else count == 0)
                    masks.append(icon)
                assert bool(ImageChops.difference(*masks).getbbox()) == (stage == "base")
    print("Verified seven regressions, 144 editor states, 36 Metal rows and 72 gameplay reads.")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    verify(root)
    subprocess.run([sys.executable, "-B", Path(__file__).with_name("verify_inheritance.py"),
                    root / "limited.zip"], check=True)
    with ZipFile(root / "headless.zip") as archive:
        for case, build in (("after", "after"), ("before", "before"), ("limited", "predicate")):
            with ZipFile(root / (case + ".zip")) as z:
                binding = json.loads(z.read("result.json"))["binding"]
                assert "TOOL_BUILD " + binding in archive.read(build + ".log").decode()
        for variant, suffix in (("debug", ""), ("release", "-release")):
            deploy = json.loads(archive.read(f"deployment{suffix}.json"))
            product = json.loads(archive.read(f"macos{suffix}-export.json"))
            assert deploy["dylib_sha256"] == product["deployed_dylib_sha256"]
            assert deploy[variant + "_uuid"] == product["product_dylib_uuid"]
        debug = json.loads(archive.read("macos-export.json"))
    verify_products(root, debug["deployed_dylib_sha256"])
