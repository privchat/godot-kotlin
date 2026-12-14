"""Recheck native resource drops against official editor writes and disk reloads."""
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image
from verify_scalars import log


def verify(z):
    result = json.loads(z.read("result.json"))
    assert "TOOL_BUILD " + result["binding"] in z.read("native-build.log").decode()
    expected = []
    for step in "loaded wrong self multiple replace undo redo saved".split():
        changed = step in ("replace", "redo", "saved")
        expected.append(f"SCALAR key=icon step={step} field={64 if changed else 32}x16 deep={str(changed).lower()} ok=true")
    for lang in ("csharp", "kotlin"):
        assert "codesign --verify" in log(z, lang + "-signature")
        for suffix in ("", "-window"):
            name = lang + suffix
            text = log(z, name)
            assert result[name]["passed"] and result[name]["exit"] == 0 and "SCALAR_RESULT failures=0" in text
            assert expected == result[name]["trace"] == [s for s in text.splitlines() if s.startswith("SCALAR ")]
            assert "DOMAIN copy=true shared=true source=96 assigned=64" in text
            drops = [s for s in text.splitlines() if s.startswith("DROP ")]
            if suffix:
                assert "Metal " in text and "kotlin_passive.6b1d9928d" in text and "--single-window" not in text
                assert "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0" in text
                assert drops == [f"DROP step={step} success=false changes=0 active=false" for step in
                                 ("wrong", "self", "multiple")] + ["DROP step=replace success=true changes=1 active=false"]
                for stage in ("replace", "undo", "redo"):
                    assert f"GPU step={stage} " in text
                    image = Image.open(BytesIO(z.read(f"{lang}-{stage}.png"))).convert("RGB")
                    assert image.size == (128, 16)
                    for y in range(16):
                        assert image.getpixel((0, y)) == ((0, 0, 0) if stage == "undo" else (255, 0, 0))
                        assert image.getpixel((64, y)) == (0, 0, 0)
                        assert image.getpixel((63, y)) == image.getpixel((127, y)) == (255, 255, 255)
            else:
                assert "official.6b1d9928d" in text and "--headless" in text and not drops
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
    for action in ("replace", "undo", "redo"):
        assert z.read(f"kotlin-{action}.png") == z.read(f"csharp-{action}.png")
    assert z.read("kotlin-replace.png") == z.read("kotlin-redo.png") != z.read("kotlin-undo.png")
    print("Verified 8 native drops, 32 property snapshots, 6 Metal frames and 8 scene reloads.")


if __name__ == "__main__":
    with ZipFile(Path(sys.argv[1]) / "drop.zip") as archive:
        verify(archive)
