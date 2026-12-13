"""Audit the native Inspector traces, scene inheritance, and fresh runtime reads."""
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image, ImageChops


def states(kt, live, custom):
    for node in ("Derived", "Unit"):
        for key, override, invalid, base in (("lives", 27, 4294967296, 12), ("stance", 0, 3, 2)):
            if live:
                invalid = override if kt else (0 if key == "lives" else 3)
            if key == "lives":
                base = {"both": 17, "predicate": 0}.get(custom, base)
            restore = override if key == "lives" and custom == "predicate" else invalid
            for step, v in (("loaded", override), ("invalid", invalid), ("undo", override), ("redo", invalid),
                            ("base", base), ("restore_undo", restore), ("restore_redo", base)):
                warning = str(not live and kt and v == invalid).lower()
                yield f"SCALAR key={key} step={node}_{step} value={v} warning={warning} ok=true"


def clean(z, name):
    log = z.read(name + ".log").decode()
    assert log.rstrip().endswith("[exit 0]") and "ERROR:" not in log and "leaked at exit" not in log, name
    return log


def verify(z, name, kt, window, live, custom, schema):
    log = clean(z, name)
    assert "SCALAR_RESULT failures=0" in log
    assert [s for s in log.splitlines() if s.startswith("SCALAR ")] == list(states(kt, live, custom))
    if live:
        if kt:
            assert "prop_set_fail=12 " in log and "instances_alive=0 " in log
        direct = []
        for node in ("Derived", "Unit"):
            for key in ("lives", "stance"):
                raw, field = ((27, "27") if kt else (0, "0")) if key == "lives" else ((0, "IDLE") if kt else (3, "3"))
                can = custom in ("both", "predicate") and key == "lives"
                default = "<null>"
                if custom in ("both", "getter") and key == "lives":
                    default = "17"
                elif kt and custom in ("both", "predicate"):
                    # Predicate-only tools also expose typed zero for script enums
                    # on direct queries. A false predicate still inherits its parent.
                    typed = custom == "predicate" and schema >= 2
                    default = "0" if key == "lives" or typed else "1"
                direct.append(f"DIRECT {node}_{key} value={raw} field={field} can={str(can).lower()} default={default}")
        assert [s for s in log.splitlines() if s.startswith("DIRECT ")] == direct, name
    scene = z.read(name + "-saved.tscn").decode()
    assert 'path="res://base.tscn"' in scene and scene.count("instance=ExtResource(") == 2
    assert [s for s in scene.splitlines() if s.startswith("speed = ")] == ["speed = 41", "speed = 42"]
    assert [s for s in scene.splitlines() if s.startswith(("lives = ", "stance = "))] == {"both": ["lives = 17"] * 2, "predicate": ["lives = 0"] * 2}.get(custom, [])
    for revision, lives, stance, label in ((1, 12, 2, "CHARGE"), (2, 19, 0, "IDLE")):
        base = z.read(f"{name}-base{revision}.tscn").decode()
        assert f"lives = {lives}\nstance = {stance}\n" in base
        runtime = clean(z, f"{name}-reload{revision}")
        assert "official.6b1d9928d" in runtime and "INHERIT_RESULT passed=true" in runtime
        if kt:
            assert "instances_alive=0 " in runtime and "prop_set_fail=0 " in runtime
        if live:
            queries = []
            for node in ("Derived", "Unit"):
                for key, initial in (("lives", 3), ("stance", 1)):
                    can = key == "lives" if custom in ("both", "predicate") else kt
                    default = 17 if custom in ("getter", "both") and key == "lives" else initial if kt else "<null>"
                    queries.append(f"GAME_QUERY {node} {key} {str(can).lower()} {default}")
            assert [s for s in runtime.splitlines() if s.startswith("GAME_QUERY ")] == queries
        lives = {"both": 17, "predicate": 0}.get(custom, lives)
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
    live = "ExportScalarStore.cs" in z.namelist()
    custom = "none"
    if live:
        assert b"[Tool]" in z.read("ExportScalarStore.cs") and b"@Tool" in z.read("export_scalar_store.kt")
        predicate = b"_PropertyCanRevert" in z.read("ExportScalarStore.cs")
        getter = b"_PropertyGetRevert" in z.read("ExportScalarStore.cs")
        assert predicate == (b"fun _property_can_revert" in z.read("export_scalar_store.kt"))
        assert getter == (b"fun _property_get_revert" in z.read("export_scalar_store.kt"))
        custom = "both" if predicate and getter else "getter" if getter else "predicate" if predicate else "none"
    results = json.loads(z.read("result.json"))
    for lang in ("csharp", "kotlin"):
        for suffix in ("", "-window"):
            name = lang + suffix
            assert results[name]["passed"] and results[name]["exit"] == 0
            verify(z, name, lang == "kotlin", bool(suffix), live, custom, results.get("scalar_revert_schema", 1))
    for node in ("Derived", "Unit"):
        for key in ("lives", "stance"):
            for stage in ("override", "base"):
                # With no getter, C# compares the typed zero against NIL and still
                # offers a revert. Kotlin compares against its typed integer zero.
                different = custom == "predicate" and key == "lives" and stage == "base"
                masks = []
                for lang in ("csharp", "kotlin"):
                    image = Image.open(BytesIO(z.read(f"{lang}-{node}-{key}-{stage}.png"))).convert("L")
                    w, h = image.size
                    # Default editor split at half width, Reload hit target just to its left.
                    assert w >= 300 and h >= 30
                    area = image.crop((w // 2 - 43, 1, w // 2 - 4, h - 1))
                    mask = area.point(lambda v: 255 if v >= 155 else 0)
                    count = mask.histogram()[255]
                    visible = stage == "override" or (different and lang == "csharp")
                    assert (count > 60 if visible else count == 0), (node, key, stage, lang, count)
                    masks.append(mask)
                assert masks[0].size == masks[1].size
                assert bool(ImageChops.difference(*masks).getbbox()) == different
    print("Verified 112 editor states, 16 Metal row captures and 48 runtime reads across two parent revisions.")
