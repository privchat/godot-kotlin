"""Require actual passive SceneTreeDialog selection on both language paths."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from verify_paths import verify
from verify_scalars import log


def verify_picker(z):
    verify(z)
    choices = [branch + name + "/Anchor" for branch in ("", "Unit/") for name in ("First", "Second", "Third")]
    clicks = ["Third/Anchor", "Second/Anchor", "Unit/Third/Anchor"]
    expected = []
    for path in clicks:
        expected.append("PICKER choices=" + json.dumps(choices))
        expected.append(f"PICKER path={path} cancel={'true' if path == clicks[0] else 'false'} closed=true")
    for lang in ("kotlin", "csharp"):
        text = log(z, lang + "-window")
        assert "--single-window" not in text and "SCALAR_FAIL" not in text
        assert [s for s in text.splitlines() if s.startswith("PICKER ")] == expected
        assert "PICKER " not in log(z, lang)
        for suffix in ("", "-window"):
            saved = z.read(lang + suffix + "-saved.tscn").decode().splitlines()
            assert [line for line in saved if line.startswith("[editable ")] == ['[editable path="Unit"]']
    frames = set()
    for path in clicks:
        suffix = "-picker-" + path.replace("/", "-") + ".png"
        frame = z.read("kotlin" + suffix)
        assert frame.startswith(b"\x89PNG") and frame == z.read("csharp" + suffix)
        frames.add(frame)
    assert len(frames) == len(clicks)
    print("Verified 6 native dialogs, cancellation and two selections per language, 3 identical image pairs.")


if __name__ == "__main__":
    with ZipFile(Path(sys.argv[1]) / "picker.zip") as archive:
        verify_picker(archive)
