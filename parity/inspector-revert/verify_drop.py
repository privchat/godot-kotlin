"""Recheck native resource drops against official editor writes and disk reloads."""
from io import BytesIO
import json
import re
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image
from verify_scalars import log


def verify(z, external=False):
    result = json.loads(z.read("result.json"))
    assert "TOOL_BUILD " + result["binding"] in z.read("native-build.log").decode()
    expected = []
    steps = "loaded wrong replace undo redo saved" if external else "loaded wrong self multiple replace undo redo saved"
    actions = (['FILE_DROP files=["res://wrong.tres"] success=false changes=0 active=false',
                'FILE_DROP files=["res://icon.tres"] success=true changes=1 active=false'] if external else
               [f"DROP step={step} success=false changes=0 active=false" for step in ("wrong", "self", "multiple")]
               + ["DROP step=replace success=true changes=1 active=false"])
    for step in steps.split():
        changed = step in ("replace", "redo", "saved")
        expected.append(f"SCALAR key=icon step={step} field={64 if changed else 32}x16 deep={str(changed).lower()} ok=true")
    for lang in ("csharp", "kotlin"):
        assert "codesign --verify" in log(z, lang + "-signature")
        for suffix in ("", "-window"):
            name = lang + suffix
            text = log(z, name)
            assert result[name]["passed"] and result[name]["exit"] == 0 and "SCALAR_RESULT failures=0" in text
            assert expected == result[name]["trace"] == [s for s in text.splitlines() if s.startswith("SCALAR ")]
            if not external:
                assert "DOMAIN copy=true shared=true source=96 assigned=64" in text
            drops = [s for s in text.splitlines() if s.startswith(("DROP ", "FILE_DROP "))]
            if suffix:
                assert "Metal " in text and "kotlin_passive.6b1d9928d" in text and "--single-window" not in text
                assert "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0" in text
                assert drops == actions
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
            if external:
                ids = re.findall(r'type="Texture2D" [^\]]*path="res://icon\.tres" id="([^"]+)"', saved)
                assert len(ids) == 1 and saved.count("icon = ") == 1 and f'icon = ExtResource("{ids[0]}")' in saved
                assert "wrong.tres" not in saved and "GradientTexture2D" not in saved
            else:
                assert 'colors = PackedColorArray(1, 0, 0, 1, 1, 1, 1, 1)' in saved
                assert saved.count("icon = SubResource(") == 1 and "gradient = SubResource(" in saved
            for revision, width in enumerate((32, 48), 1):
                game = log(z, f"{name}-reload{revision}")
                assert "official.6b1d9928d" in game and "--headless" in game and "INHERIT_RESULT passed=true" in game
                if external:
                    rgb, color = ("1, 0, 0", "ff0000") if revision == 1 else ("0, 1, 0", "00ff00")
                    icon = z.read(f"{name}-icon{revision}.tres").decode()
                    assert f"colors = PackedColorArray({rgb}, 1, 1, 1, 1, 1)" in icon and "width = 64" in icon
                    assert f"width = {width}" in z.read(f"{name}-base{revision}.tscn").decode()
                    assert f"INHERIT external=res://icon.tres color={color} ok=true" in game
                else:
                    assert "INHERIT unique width=64 red=true" in game
                assert f"INHERIT parent width={width} black=true" in game
                if lang == "kotlin":
                    for output in (text, game):
                        assert "instances_alive=0 " in output and "prop_set_fail=0 " in output and "owned_live=0]" in output
    for action in ("replace", "undo", "redo"):
        assert z.read(f"kotlin-{action}.png") == z.read(f"csharp-{action}.png")
    assert z.read("kotlin-replace.png") == z.read("kotlin-redo.png") != z.read("kotlin-undo.png")
    print(f"Verified {2 * len(actions)} native drops, {4 * len(expected)} property snapshots, 6 Metal frames and 8 scene reloads.")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    external = root.name == "stable-4.8-inspector-file-drop"
    with ZipFile(root / ("file-drop.zip" if external else "drop.zip")) as archive:
        verify(archive, external)
