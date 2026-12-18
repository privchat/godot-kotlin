"""Offline review of actual EditorProperty menu events, saved overrides and runtime values."""
import json
from pathlib import Path
import re
import sys

if not __debug__:
    raise SystemExit("Assertions must be enabled")


def verify(out):
    keys = "hp title lives count ratio pace armed speed stance label tag".split()
    before = '67 "CAPTAIN" 27 4294967296 2.5 4.25 false 41 2 "edited" &"changed"'.split()
    for case in ("plain", "inherited"):
        folder = out / case
        for lang in ("kotlin", "csharp"):
            seed = '"Knight"' if lang == "kotlin" else '""'
            default = (f'10 {seed} 3 4 0.5 1.5 true 10 1 "scalarstore" &"idle"' if case == "plain"
                       else '49 "PARENT" 9 8589934592 0.25 2.25 true 52 0 "base" &"base"').split()

            def log(name):
                text = (folder / f"{name}.log").read_text()
                assert text.strip().endswith("[exit 0]") and "ERROR:" not in text, name
                assert "leaked" not in text and "still in use" not in text, name
                return text

            log("build")
            log(lang + "-signature")
            inputs = json.loads((folder / f"{lang}-inputs.json").read_text())
            assert all(len(inputs[key]) == 64 for key in ("engine", "library"))
            editor, game = log(lang), log(lang + "-reload")
            version = "4.8.stable." + ("mono." if lang == "csharp" else "") + "official.6b1d9928d"
            assert all(version in text for text in (editor, game))
            expected = [f"ACC {key} menu=true default={value} after={value} undo={old} redo={value} ok=true"
                        for key, old, value in zip(keys, before, default, strict=True)]
            assert [s for s in editor.splitlines() if s.startswith("ACC")] == expected + ["ACC_RESULT failures=0"], (case, lang)
            saved = (folder / f"{lang}-reverted.tscn").read_text()
            assert ('path="res://parent.tscn"' in saved) == (case == "inherited")
            assert not any(re.search("^" + key + " = ", saved, re.M) for key in keys)
            default[1] = '"KNIGHT"' if case == "plain" else '"PARENT"'
            assert [s for s in game.splitlines() if s.startswith("RELOAD ")] == [
                f"RELOAD {name} hp={values[0]} title={values[1]} doubled=8 stats=[{', '.join(values[2:])}]"
                for name, values in (("level", before), ("reverted", default))]
            if lang == "kotlin":
                assert {"instance_create=4", "instance_free=4", "instances_alive=0"} <= set(game.split())
            print(case, lang, "11 native menu reverts, undo/redo and runtime reload verified")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
