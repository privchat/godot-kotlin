"""Check saved null overrides, original Resource identity traces and native Inspector rows."""
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image, ImageChops
from verify_scalars import log


def verify(z, nodes=False):
    result = json.loads(z.read("result.json"))
    assert "TOOL_BUILD " + result["binding"] in z.read("native-build.log").decode()
    traces = []
    fields = {"icon": "32x16", "settings": "21"}
    if nodes:
        fields["body"] = "First"
        assert b"INHERIT body cleared=false sibling=First ok=false" in z.read("initial/csharp-reload1.log")
    for key, field in fields.items():
        for step in ("loaded", "clicked", "undo", "redo", "cleared"):
            populated = step in ("loaded", "undo")
            value = field if populated else "none"
            traces.append(f'SCALAR key={key} step={step} value={str(populated).lower()} field="{value}" revert=null ok=true')
        states = []
        for stage in ("override", "base"):
            pair = [Image.open(BytesIO(z.read(f"{lang}-Derived-{key}-{stage}.png"))).convert("RGB")
                    for lang in ("csharp", "kotlin")]
            assert pair[0].size == pair[1].size and not ImageChops.difference(*pair).getbbox()
            states.append(pair[0])
        assert ImageChops.difference(*states).getbbox()
    for lang in ("csharp", "kotlin"):
        assert "codesign --verify" in log(z, lang + "-signature")
        for suffix in ("", "-window"):
            name = lang + suffix
            text = log(z, name)
            assert result[name]["passed"] and result[name]["exit"] == 0 and "SCALAR_RESULT failures=0" in text
            assert traces == result[name]["trace"] == [s for s in text.splitlines() if s.startswith("SCALAR ")]
            if suffix:
                assert "Metal " in text and "kotlin_passive.6b1d9928d" in text
                assert "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0" in text
                assert [s.split()[1] for s in text.splitlines() if s.startswith("REVERT ")] == list(fields)
            else:
                assert "official.6b1d9928d" in text and "--headless" in text and "REVERT " not in text
            root, unit = z.read(name + "-saved.tscn").decode().split('[node name="Unit"')
            if nodes:
                unit, pinned = unit.split('[node name="Pinned"')
                unit = unit.rstrip()
                assert 'node_paths=PackedStringArray("body")' in pinned
                assert pinned.splitlines()[1:] == ['body = NodePath("Third")']
                assert "body =" not in root
            assert root.count("instance=ExtResource(") == unit.count("instance=ExtResource(") == 1
            assert root.splitlines()[-3:-1] == ["icon = null", "settings = null"]
            assert unit.splitlines()[1:] == ["lives = 27", "speed = 42", "stance = 0"]
            for revision, width, size in ((1, 32, 21), (2, 48, 27)):
                base = z.read(f"{name}-base{revision}.tscn").decode()
                assert f"size = Vector2({width}, 16)" in base and f"font_size = {size}" in base
                game = log(z, f"{name}-reload{revision}")
                assert "official.6b1d9928d" in game and "--headless" in game and "INHERIT_RESULT passed=true" in game
                assert f"INHERIT icon cleared=true sibling={width}x16 ok=true" in game
                assert f"INHERIT settings cleared=true sibling={size} ok=true" in game
                if nodes:
                    child = "First" if revision == 1 else "Second"
                    assert f'body = NodePath("{child}")' in base
                    assert f"NODE_PATH root={child} pinned=Third ok=true" in game
                    assert f"INHERIT body cleared=false sibling={child} ok=true" in game
                if lang == "kotlin":
                    for output in (text, game):
                        assert "instances_alive=0 " in output and "prop_set_fail=0 " in output
    n = len(fields)
    print(f"Verified {20*n} states, {4*n} Metal images, {8*n} property reloads and both parent revisions.")


if __name__ == "__main__":
    path = Path(sys.argv[1])
    nodes = (path / "nodes.zip").exists()
    with ZipFile(path / ("nodes.zip" if nodes else "refs.zip")) as archive:
        verify(archive, nodes)
