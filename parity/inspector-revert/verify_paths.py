"""Check object identity traces and saved overrides across same-name branches."""
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image, ImageChops
from verify_scalars import log


def verify(z):
    result = json.loads(z.read("result.json"))
    assert "TOOL_BUILD " + result["binding"] in z.read("native-build.log").decode()
    steps = dict(loaded="First/Anchor", rebound="Second/Anchor", clicked="none",
                 undo="Second/Anchor", redo="none", cross="Unit/Third/Anchor")
    trace = [f"SCALAR key=body step={k} path={v} ok=true" for k, v in steps.items()]
    images = []
    for stage in ("override", "base"):
        pair = [Image.open(BytesIO(z.read(f"{lang}-Derived-body-{stage}.png"))).convert("RGB")
                for lang in ("csharp", "kotlin")]
        assert pair[0].size == pair[1].size and not ImageChops.difference(*pair).getbbox()
        images.append(pair[0])
    assert ImageChops.difference(*images).getbbox()
    for lang in ("csharp", "kotlin"):
        assert "codesign --verify" in log(z, lang + "-signature")
        for suffix in ("", "-window"):
            name = lang + suffix
            text = log(z, name)
            assert result[name]["passed"] and result[name]["exit"] == 0 and "SCALAR_RESULT failures=0" in text
            assert trace == result[name]["trace"] == [s for s in text.splitlines() if s.startswith("SCALAR ")]
            if suffix:
                assert "Metal " in text and "kotlin_passive.6b1d9928d" in text and "REVERT body " in text
                assert "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0" in text
            else:
                assert "official.6b1d9928d" in text and "--headless" in text and "REVERT " not in text
            scene = z.read(name + "-saved.tscn").decode()
            root, unit, pinned = scene.split("[node ")[1:]
            assert 'body = NodePath("Unit/Third/Anchor")' in root and 'name="Derived"' in root
            assert "body" not in unit and 'name="Unit"' in unit
            assert 'body = NodePath("Third/Anchor")' in pinned and 'name="Pinned"' in pinned
            for revision, branch in enumerate(("First", "Second"), 1):
                base = z.read(f"{name}-base{revision}.tscn").decode()
                assert f'body = NodePath("{branch}/Anchor")' in base and base.count('name="Anchor"') == 3
                game = log(z, f"{name}-reload{revision}")
                assert "official.6b1d9928d" in game and "--headless" in game and "INHERIT_RESULT passed=true" in game
                paths = {".": steps["cross"], "Unit": branch + "/Anchor", "Pinned": "Third/Anchor"}
                assert [s for s in game.splitlines() if s.startswith("INHERIT ")] == [
                    f"INHERIT owner={k} path={v} ok=true" for k, v in paths.items()]
                if lang == "kotlin":
                    for output in (text, game):
                        assert "instances_alive=0 " in output and "prop_set_fail=0 " in output
    print("Verified 24 edit states, 4 Metal rows and 24 exact instance paths after reload.")


if __name__ == "__main__":
    with ZipFile(Path(sys.argv[1]) / "paths.zip") as archive:
        verify(archive)
