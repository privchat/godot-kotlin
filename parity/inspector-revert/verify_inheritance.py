"""Audit the native Inspector traces, scene inheritance, and fresh runtime reads."""
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image, ImageChops


def states(kt):
    for node in ("Derived", "Unit"):
        for key, override, invalid, base in (("lives", 27, 4294967296, 12), ("stance", 0, 3, 2)):
            for step, v in (("loaded", override), ("invalid", invalid), ("undo", override), ("redo", invalid),
                            ("base", base), ("restore_undo", invalid), ("restore_redo", base)):
                warning = str(kt and v == invalid).lower()
                yield f"SCALAR key={key} step={node}_{step} value={v} warning={warning} ok=true"


def clean(z, name):
    log = z.read(name + ".log").decode()
    assert log.rstrip().endswith("[exit 0]") and "ERROR:" not in log and "leaked at exit" not in log, name
    return log


def verify(z, name, kt, window):
    log = clean(z, name)
    assert "SCALAR_RESULT failures=0" in log
    assert [s for s in log.splitlines() if s.startswith("SCALAR ")] == list(states(kt))
    scene = z.read(name + "-saved.tscn").decode()
    assert 'path="res://base.tscn"' in scene and scene.count("instance=ExtResource(") == 2
    assert [s for s in scene.splitlines() if s.startswith(("speed = ", "lives = ", "stance = "))] == ["speed = 41", "speed = 42"]
    for revision, lives, stance, label in ((1, 12, 2, "CHARGE"), (2, 19, 0, "IDLE")):
        base = z.read(f"{name}-base{revision}.tscn").decode()
        assert f"lives = {lives}\nstance = {stance}\n" in base
        runtime = clean(z, f"{name}-reload{revision}")
        assert "official.6b1d9928d" in runtime and "INHERIT_RESULT passed=true" in runtime
        if kt:
            assert "instances_alive=0 " in runtime and "prop_set_fail=0 " in runtime
        expected = [f"INHERIT {node} {key} {v} {field} ok=true"
                    for node, speed in (("Derived", 41), ("Unit", 42))
                    for key, v, field in (("lives", lives, lives), ("stance", stance, label), ("speed", speed, speed))]
        assert [s for s in runtime.splitlines() if s.startswith("INHERIT ")] == expected
    if window:
        assert "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0" in log
        assert "Metal " in log and "kotlin_passive.6b1d9928d" in log
        assert [s.split()[1] for s in log.splitlines() if s.startswith("REVERT ")] == ["lives", "stance"] * 2
    else:
        assert "official.6b1d9928d" in log and "REVERT " not in log


with ZipFile(Path(sys.argv[1])) as z:
    assert z.testzip() is None
    results = json.loads(z.read("result.json"))
    for lang in ("csharp", "kotlin"):
        for suffix in ("", "-window"):
            name = lang + suffix
            assert results[name]["passed"] and results[name]["exit"] == 0
            verify(z, name, lang == "kotlin", bool(suffix))
    for node in ("Derived", "Unit"):
        for key in ("lives", "stance"):
            for stage in ("override", "base"):
                masks = []
                for lang in ("csharp", "kotlin"):
                    image = Image.open(BytesIO(z.read(f"{lang}-{node}-{key}-{stage}.png"))).convert("L")
                    w, h = image.size
                    # Default editor split at half width, Reload hit target just to its left.
                    assert w >= 300 and h >= 30
                    area = image.crop((w // 2 - 43, 1, w // 2 - 4, h - 1))
                    mask = area.point(lambda v: 255 if v >= 155 else 0)
                    count = mask.histogram()[255]
                    assert count > 60 if stage == "override" else count == 0
                    masks.append(mask)
                assert masks[0].size == masks[1].size and ImageChops.difference(*masks).getbbox() is None
    print("Verified 112 editor states, 16 Metal row captures and 48 runtime reads across two parent revisions.")
