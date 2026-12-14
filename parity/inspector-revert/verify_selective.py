"""Check selective resource duplication, dependency sharing and GPU readback."""
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

from PIL import Image
from verify_scalars import log
from verify_unique import verify_fixed


def verify(z):
    result = json.loads(z.read("result.json"))
    assert "TOOL_BUILD " + result["binding"] in z.read("native-build.log").decode()
    expected = []
    for step in "loaded cancel copy resize undo redo saved reloaded isolated".split():
        field = "32x16" if step in ("loaded", "cancel", "copy", "undo") else "64x16"
        expected.append(f"SCALAR key=icon step={step} field={field} deep={str(step == 'isolated').lower()} ok=true")
    black, red, green = (0, 0, 0), (255, 0, 0), (0, 255, 0)
    frames = dict(shared=(red, red), undo=(black, black), reloaded=(green, green), isolated=(green, black))
    for lang in ("kotlin", "csharp"):
        assert "codesign --verify" in log(z, lang + "-signature")
        for suffix in ("", "-window"):
            name = lang + suffix
            text = log(z, name)
            assert result[name]["passed"] and result[name]["exit"] == 0 and "SCALAR_RESULT failures=0" in text
            assert expected == result[name]["trace"] == [s for s in text.splitlines() if s.startswith("SCALAR ")]
            if suffix:
                assert "Metal " in text and "kotlin_passive.6b1d9928d" in text and "--single-window" not in text
                assert "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0" in text
                assert [s for s in text.splitlines() if s.startswith(("UNIQUE ", "SELECTIVE "))] == [
                    "UNIQUE menu=Make Unique (Recursive) cancel=true closed=true",
                    "SELECTIVE root=true gradient=false focused=false",
                    "UNIQUE menu=Make Unique (Recursive) cancel=false closed=true",
                    "SELECTIVE root=true gradient=false focused=false"]
                for stage, (left, right) in frames.items():
                    assert f"GPU step={stage} " in text
                    image = Image.open(BytesIO(z.read(f"{lang}-{stage}.png"))).convert("RGB")
                    assert image.size == (128, 16)
                    for y in range(16):
                        assert image.getpixel((0, y)) == left and image.getpixel((64, y)) == right
                        assert image.getpixel((63, y)) == image.getpixel((127, y)) == (255, 255, 255)
            else:
                assert "official.6b1d9928d" in text and "--headless" in text and "UNIQUE menu=" not in text
            saved = z.read(name + "-saved.tscn").decode()
            ramp_id = re.search(r'type="Gradient" path="res://ramp.tres" id="([^"]+)"', saved)[1]
            assert f'gradient = ExtResource("{ramp_id}")' in saved and '[sub_resource type="Gradient"' not in saved
            assert saved.count("icon = SubResource(") == 1
            for rev, width, color in ((1, 32, "000000"), (2, 48, "00ff00")):
                game = log(z, f"{name}-reload{rev}")
                assert "official.6b1d9928d" in game and "--headless" in game and "INHERIT_RESULT passed=true" in game
                assert f"INHERIT texture=64 peer={width} ok=true" in game
                assert f"INHERIT shared=true color={color}" in game
                assert f"width = {width}" in z.read(f"{name}-base{rev}.tscn").decode()
                assert f"PackedColorArray(0, {rev-1}, 0," in z.read(f"{name}-ramp{rev}.tres").decode()
                if lang == "kotlin":
                    for output in (text, game):
                        assert "instances_alive=0 " in output and "prop_set_fail=0 " in output and "owned_live=0]" in output
    for action in ["cancel", "confirm", *frames]:
        assert z.read(f"kotlin-{action}.png") == z.read(f"csharp-{action}.png")
    print("Verified 36 states, 4 native dialogs, 8 Metal frames and 8 external dependency reloads.")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    with ZipFile(root / "selective.zip") as archive:
        verify(archive)
    with ZipFile(root / "control.zip") as archive:
        verify_fixed(archive)
