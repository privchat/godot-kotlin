from itertools import product
from pathlib import Path
from zipfile import ZipFile

if not __debug__:
    raise RuntimeError("Run without -O")
with ZipFile(Path(__file__).with_name("logs.zip")) as z:
    for lang, variant, mode, fixed in product(("kotlin", "csharp"), ("stock", "patched"),
                                               ("safe", "separate"), (False, True)):
        name = f"{lang}-{variant}-{mode}" + ("-fixed" if fixed else "")
        text = z.read(f"final/{name}.log").decode()
        assert "6b1d9928d" in text and "ERROR:" not in text and "leaked" not in text
        assert ("mono." in text.splitlines()[0]) == (lang == "csharp")
        assert ("kotlin_passive" in text.splitlines()[0]) == (variant == "patched")
        failure = fixed and variant == "stock"
        flag = str(not failure).lower()
        assert text.strip().endswith(f"exit={int(failure)}"), name
        rows = [line for line in text.splitlines() if line.startswith("CLIP_")]
        expected = [f"CLIP_UI {state} hit=true" for state in ("inside", "outside", "unclipped", "hidden", "restored")]
        if fixed:
            expected.insert(3, f"CLIP_FIXED acquired=true freed={flag} exited={flag} restored=true left=true")
        assert rows == expected + [f"CLIP_UI_RESULT passed={flag} released=true"], name
        print(name, "reproduced" if failure else "passed")
