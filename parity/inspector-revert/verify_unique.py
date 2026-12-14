"""Audit native texture duplication, shared subresources, history and Metal pixels."""
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

from PIL import Image
from verify_scalars import log
from verify_products import verify_products


def verify(z):
    before = z.read("initial4/kotlin-window.log").decode()
    assert "step=clear field=64x16 deep=false ok=false" in before and "prop_set_fail=1 " in before
    assert "step=clear field=none deep=false ok=true" in log(z, "initial4/csharp-window")
    verify_fixed(z)


def verify_fixed(z):
    result = json.loads(z.read("result.json"))
    assert "TOOL_BUILD " + result["binding"] in z.read("native-build.log").decode()
    expected = []
    for step in "loaded merged shallow undo redo cancel recursive edited clear restored saved".split():
        field = "none" if step == "clear" else "64x16" if step in ("edited", "restored", "saved") else "32x16"
        deep = str(step in ("recursive", "edited", "restored", "saved")).lower()
        expected.append(f"SCALAR key=icon step={step} field={field} deep={deep} ok=true")
    pixels = set()
    for lang in ("kotlin", "csharp"):
        assert "codesign --verify" in log(z, lang + "-signature")
        for suffix in ("", "-window"):
            name = lang + suffix
            text = log(z, name)
            assert result[name]["passed"] and result[name]["exit"] == 0 and "SCALAR_RESULT failures=0" in text
            assert expected == result[name]["trace"] == [s for s in text.splitlines() if s.startswith("SCALAR ")]
            assert int(re.search(r"RAPID elapsed_ms=(\d+) actions=1\b", text)[1]) < 800
            assert int(re.search(r"DISTINCT elapsed_ms=(\d+) actions_added=1\b", text)[1]) >= 900
            if suffix:
                assert "Metal " in text and "kotlin_passive.6b1d9928d" in text and "--single-window" not in text
                assert "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0" in text
                assert [s for s in text.splitlines() if s.startswith("UNIQUE ")] == [
                    "UNIQUE menu=Make Unique cancel=false closed=true",
                    "UNIQUE menu=Make Unique (Recursive) cancel=true closed=true",
                    "UNIQUE menu=Make Unique (Recursive) cancel=false closed=true",
                    "UNIQUE menu=Clear cancel=false closed=true"]
                for stage in ("edited", "restored"):
                    assert f"GPU step={stage} " in text
                    image = Image.open(BytesIO(z.read(f"{lang}-{stage}.png"))).convert("RGB")
                    assert image.size == (128, 16)
                    for y in range(16):
                        assert image.getpixel((0, y)) == (255, 0, 0)
                        assert image.getpixel((64, y)) == (0, 0, 0)
                        assert image.getpixel((63, y)) == image.getpixel((127, y)) == (255, 255, 255)
                    pixels.add(image.tobytes())
            else:
                assert "official.6b1d9928d" in text and "--headless" in text and "UNIQUE menu=" not in text
            saved = z.read(name + "-saved.tscn").decode()
            assert 'colors = PackedColorArray(1, 0, 0, 1, 1, 1, 1, 1)' in saved
            assert saved.count("icon = SubResource(") == 1 and "gradient = SubResource(" in saved
            for revision, width in enumerate((32, 48), 1):
                game = log(z, f"{name}-reload{revision}")
                assert "official.6b1d9928d" in game and "--headless" in game and "INHERIT_RESULT passed=true" in game
                assert "INHERIT unique width=64 red=true" in game
                assert f"INHERIT parent width={width} black=true" in game
                if lang == "kotlin":
                    for output in (text, game):
                        assert "instances_alive=0 " in output and "prop_set_fail=0 " in output and "owned_live=0]" in output
    assert len(pixels) == 1
    for action in ("cancel", "confirm"):
        assert z.read(f"kotlin-{action}.png") == z.read(f"csharp-{action}.png")
    print("Verified 44 states, 8 native menu actions, 4 GPU frames, 4 dialogs and 8 reloads.")


def products(root):
    with ZipFile(root / "headless.zip") as z:
        for lang in ("csharp", "kotlin"):
            typed = log(z, "typed-" + lang)
            assert "official.6b1d9928d" in typed and "NULL_OBJECT_RESULT passed=true" in typed
            assert "NULL_OBJECT typed=true valid=true cleared=true" in typed
            if lang == "kotlin":
                assert "refs=2/1" in typed and "NULL_OBJECT stale_refused=true" in typed
                for counter in ("obj_gone=1 ", "prop_set_fail=1 ", "prop_write_release=1 ", "instances_alive=0 "):
                    assert counter in typed
        probe = z.read("export-object-probe.log")
        assert b"EXPORT_OBJECT_WRONG_CLASS icon_after=8x4 same=true" in probe
        assert b"EXPORT_OBJECT_NULL icon=none body=none settings=none" in probe
        native = json.loads(z.read("native-only.json"))
        assert native["clean"] == native["isolated"] and set(native["linked"]) == {"debug", "release"}
        refusals = set(native) - {"clean", "isolated", "linked"}
        assert len(refusals) == 9
        for label in refusals:
            output = z.read(f"isolation/native-only-{label}.log").decode()
            assert native[label] in output and output.rstrip().endswith("EXIT=1")
        for label in ("clean", "isolated", "restored"):
            assert z.read(f"isolation/native-only-{label}.log").strip().endswith(b"EXIT=0")
        for step in ("verify_native_only", "export_macos", "export_macos_release"):
            lines = z.read(step + ".out").decode().splitlines()
            assert lines[-1] == "unchanged " + lines[0].removeprefix("inputs ")
        for suffix, kind in (("", "debug"), ("-release", "release")):
            deploy = json.loads(z.read(f"deployment{suffix}.json"))
            product = json.loads(z.read(f"macos{suffix}-export.json"))
            assert deploy["dylib_sha256"] == product["deployed_dylib_sha256"]
            assert deploy[kind + "_uuid"] == product["product_dylib_uuid"]
        binding = json.loads(z.read("deployment.json"))["dylib_sha256"]
    verify_products(root, binding)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    with ZipFile(root / "unique.zip") as archive:
        verify(archive)
    products(root)
