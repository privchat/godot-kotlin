"""Replay Godot 4.8 alias, overlapping-mask, pixel and per-instance checks."""
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image, ImageChops
from verify_scalars import log

MASKS = {
    "layoutBits": {"fill": 1, "expand": 2, "expandfill": 3},
    "usageBits": {"storage": 2, "noeditor": 2, "editor": 4, "default": 6},
}
STEPS = ("loaded", "remove", "undo", "redo", "add", "clear", "final")


def verify(z, lang):
    assert "codesign --verify" in log(z, lang + "-signature")
    results = json.loads(z.read("result.json"))
    assert "TOOL_BUILD " + results["binding"] in z.read("native-build.log").decode()
    alias = "APPLICATION_LOCALE, LOCALE" if lang == "kotlin" else "ApplicationLocale, Locale"
    expected = [
        f"SCALAR key=directionMode step={step} value={value} alias={alias} choices=[0, 1, 2, 3, 4, 5] ok=true"
        for step, value in zip(("loaded", "clicked", "undo", "redo"), (1, 0, 1, 0), strict=True)
    ]
    for key, masks in MASKS.items():
        full, part = (3, 2) if key == "layoutBits" else (6, 4)
        for step, value in zip(STEPS, (full, part, full, part, full, 0, part), strict=True):
            checked = ",".join(label for label, bits in masks.items() if value & bits == bits)
            expected.append(f"SCALAR key={key} step={step} value={value} field={value} checked={checked} ok=true")
        for step in ("remove", "add", "clear", "final"):
            img = Image.open(BytesIO(z.read(f"{lang}-{key}-{step}.png"))).convert("RGB")
            # Archived macOS default theme, 2x scale. Test only the checkbox, not translated labels.
            assert img.size == (260, 53)
            colors = img.crop((13, 10, 44, 44)).getcolors(31 * 34)
            blue = sum(n for n, (r, g, b) in colors if b > 185 and b - r > 60)
            white = sum(n for n, rgb in colors if min(rgb) > 220)
            assert (blue > 500 and white > 60) if step in ("remove", "clear") else (blue == white == 0)
    images = [Image.open(BytesIO(z.read(f"{lang}-Derived-directionMode-{s}.png"))).convert("RGB")
              for s in ("override", "base")]
    assert ImageChops.difference(*images).getbbox()
    for suffix in ("", "-window"):
        name = lang + suffix
        text = log(z, name)
        assert results[name]["passed"] and results[name]["exit"] == 0 and "SCALAR_RESULT failures=0" in text
        assert expected == results[name]["trace"] == [s for s in text.splitlines() if s.startswith("SCALAR ")]
        if suffix:
            assert "Metal " in text and "kotlin_passive.6b1d9928d" in text
            assert "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0" in text
            assert "REVERT directionMode " in text
            assert [s.split()[2] for s in text.splitlines() if s.startswith("CLICK ")] == [
                "fill", "expandfill", "expandfill", "expand", "noeditor", "default", "default", "editor"]
        else:
            assert "--headless" in text and "official.6b1d9928d" in text and "CLICK " not in text
        root, unit = z.read(name + "-saved.tscn").decode().split('[node name="Unit"')
        assert root.splitlines()[-4:-1] == ["directionMode = 0", "layoutBits = 2", "usageBits = 4"]
        assert unit.splitlines()[1:] == ["lives = 27", "speed = 42", "stance = 0"]
        for revision, parents in ((1, (1, 3, 6)), (2, (2, 8, 16))):
            game = log(z, f"{name}-reload{revision}")
            assert "official.6b1d9928d" in game and "--headless" in game and "INHERIT_RESULT passed=true" in game
            for key, value, parent in zip(("directionMode", *MASKS), (0, 2, 4), parents, strict=True):
                assert f"INHERIT {key} value={value} parent={parent} ok=true" in game
            if lang == "kotlin":
                for output in (game, text):
                    assert "instances_alive=0 " in output and "prop_set_fail=0 " in output


if __name__ == "__main__":
    with ZipFile(Path(sys.argv[1]) / "composite.zip") as archive:
        for language in ("kotlin", "csharp"):
            verify(archive, language)
    print("Verified 72 editor states, 20 Metal images, 24 inherited property checks.")
