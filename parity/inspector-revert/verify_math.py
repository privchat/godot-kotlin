"""Replay the EditorProperty regression, paired windows and official game loads."""
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image, ImageChops

from math_fields import FIELDS, parent_fields
from verify_products import verify_products
from verify_scalars import log, replay


def verify_route(z, lang, window):
    name = lang + ("-window" if window else "")
    text = log(z, name)
    result = json.loads(z.read("result.json"))[name]
    assert result["passed"] and result["exit"] == 0 and "SCALAR_RESULT failures=0" in text
    kotlin = lang == "kotlin"
    if kotlin:
        assert "instances_alive=0 " in text and "prop_set_fail=0 " in text
    if window:
        assert "kotlin_passive.6b1d9928d" in text and "Metal " in text
        assert "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0" in text
        assert [s.split()[1] for s in text.splitlines() if s.startswith("REVERT ")] == list(FIELDS)
    else:
        assert "--headless" in text and "official.6b1d9928d" in text and "REVERT " not in text
    runtime = log(z, name + "-runtime")
    assert "MATH_RUNTIME_RESULT passed=true" in runtime and "official.6b1d9928d" in runtime
    assert "--headless" in runtime
    if kotlin:
        assert "instances_alive=0 " in runtime and "prop_set_fail=16 " in runtime
    trace, queries, saved = [], [], []
    for key, (kind, edited, default) in FIELDS.items():
        start, end = f"{kind}({edited})", f"{kind}({default})"
        answer = end if kotlin else "null"
        for step, value in (("loaded", start), ("clicked", end), ("undo", start), ("redo", end)):
            trace.append(f"SCALAR key={key} step={step} value={value} field={value} revert={answer} ok=true")
        query, actual = (start, start) if kotlin else ("null", end)
        queries.append(f"MATH_RUNTIME key={key} initial={start} can=true query={query} after_nil={actual} ok=true")
        saved.append(f"{key} = {end}")
    assert [s for s in text.splitlines() if s.startswith("SCALAR ")] == result["trace"] == trace, name
    assert [s for s in runtime.splitlines() if s.startswith("MATH_RUNTIME ")] == queries, name
    scene = z.read(name + "-saved.tscn").decode()
    assert 'path="res://base.tscn"' in scene and scene.count("instance=ExtResource(") == 2
    root, unit = scene.split('[node name="Unit"')
    assert [s for s in root.splitlines() if " = " in s] == ["lives = 27", "speed = 41", "stance = 0", *saved]
    assert unit.splitlines()[1:] == ["lives = 27", "speed = 42", "stance = 0"]
    for revision in (1, 2):
        assert parent_fields(revision) in z.read(f"{name}-base{revision}.tscn").decode()
        game = log(z, f"{name}-reload{revision}")
        assert "official.6b1d9928d" in game and "--headless" in game and "INHERIT_RESULT passed=true" in game
        rows = [s for s in game.splitlines() if s.startswith("INHERIT ")]
        for record, row in zip(saved, rows, strict=True):
            assert row.startswith("INHERIT " + record.replace(" = ", " ") + " field=") and row.endswith(" ok=true")


def verify(root):
    with ZipFile(root / "control.zip") as controls:
        assert controls.testzip() is None
        for lang in ("csharp", "kotlin"):
            for window in (False, True):
                replay(controls, lang, window)
    with ZipFile(root / "before.zip") as old, ZipFile(root / "after.zip") as new:
        assert old.testzip() is None and new.testzip() is None
        for source in ("ExportScalarStore.cs", "export_scalar_store.kt"):
            assert old.read(source) == new.read(source)
        failed = old.read("kotlin-window.log").decode()
        assert "SCALAR_RESULT failures=64" in failed and failed.rstrip().endswith("[exit 1]")
        assert "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=1" in failed
        assert [s for s in failed.splitlines() if s.startswith("SCALAR_FAIL ")] == [
            f"SCALAR_FAIL {k}{step}" for k in FIELDS for step in ("/clicked", " undo", " redo", "/redo")]
        for lang in ("csharp", "kotlin"):
            log(new, lang + "-signature")
            for window in (False, True):
                verify_route(new, lang, window)
        # Compare the icon within the label rather than the type-specific editors.
        for key in FIELDS:
            for stage in ("override", "base"):
                masks = []
                for lang in ("csharp", "kotlin"):
                    image = Image.open(BytesIO(new.read(f"{lang}-Derived-{key}-{stage}.png"))).convert("L")
                    w, h = image.size
                    assert w == 520 and h >= 50
                    x = w // 2 if key in ("delta", "cell", "tint") else w
                    mask = image.crop((x - 43, 1, x - 4, h - 1 if key in ("delta", "cell") else 52)).point(lambda v: 255 if v >= 155 else 0)
                    count = mask.histogram()[255]
                    assert (count > 60 if stage == "override" or lang == "csharp" else count == 0), (key, stage, count)
                    masks.append(mask)
                assert bool(ImageChops.difference(*masks).getbbox()) == (stage == "base")
    print("Verified 16 math properties, 256 editor states, 64 Metal rows, 128 reloads by field and 64 NIL checks.")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    verify(root)
    with ZipFile(root / "headless.zip") as archive:
        assert archive.read("first-reference.exit").strip() == b"1"
        assert b"libNOT_BUILT" in archive.read("first-batch.log")
        assert b"Scan thread aborted" in archive.read("first-csharp-reference-loader-packing-csharp.log")
        for lang in ("kotlin", "csharp"):
            assert b"Scan thread aborted" not in archive.read(f"csharp-reference-loader-packing-{lang}.log")
            assert b"libNOT_BUILT" not in archive.read(f"csharp-reference-inspector-property-batch-{lang}-warmup.log")
        baseline = None
        for action in ("verify_native_only", "export_macos", "export_macos_release"):
            lines = archive.read(action + ".out").decode().splitlines()
            assert lines[0].startswith("inputs ") and lines[-1] == "unchanged " + lines[0][7:]
            if baseline is None:
                baseline = lines[0]
            assert baseline == lines[0]
        for tag, build in (("before", "raw"), ("after", "patched"), ("control", "scalars")):
            with ZipFile(root / (tag + ".zip")) as z:
                binding = json.loads(z.read("result.json"))["binding"]
                assert "TOOL_BUILD " + binding in archive.read(build + ".log").decode()
        for variant, suffix in (("debug", ""), ("release", "-release")):
            deploy = json.loads(archive.read(f"deployment{suffix}.json"))
            product = json.loads(archive.read(f"macos{suffix}-export.json"))
            negative = archive.read(f"macos{suffix}-export-without-library.log").decode()
            assert any("Can't open" in line and "/godot-kotlin-missing-library-" in line and
                       f"/project/addons/godot-kotlin/bin/{variant}/libNOT_BUILT" in line
                       for line in negative.splitlines())
            assert deploy["dylib_sha256"] in baseline
            assert deploy["dylib_sha256"] == product["deployed_dylib_sha256"]
            assert deploy[variant + "_uuid"] == product["product_dylib_uuid"]
        debug = json.loads(archive.read("macos-export.json"))
    verify_products(root, debug["deployed_dylib_sha256"])
