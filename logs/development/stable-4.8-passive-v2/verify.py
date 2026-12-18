from pathlib import Path
from zipfile import ZipFile
import re

here = Path(__file__).resolve().parent
rows = (here / 'preflight.txt').read_text().splitlines()
assert len(rows) == 32
refused = "78 PASSIVE_REFUSED startup_guard_missing_or_disabled child_started=false"
allowed = "0 PASSIVE_PREFLIGHT child_started=false"
assert rows[:4] == [f"missing-marker-{i} {refused}" for i in range(4)]
with ZipFile(here / "logs.zip") as z:
    assert z.testzip() is None
    assert "CLIP_UI_RESULT" not in z.read("frame-cutoff.log").decode()
    for i, target in enumerate(("editor", "mono", "template_debug", "template_release")):
        assert b"scons: done building targets." in z.read(target + ".log")
        start = 4 + 7 * i
        suffix = "editor.arm64.mono" if i == 1 else target + ".arm64"
        assert re.fullmatch(re.escape("godot.macos." + suffix) + " [0-9a-f]{64}", rows[start])
        for j, case in enumerate(("disabled", "direct", "missing", "duplicate", "disabled-bundle", "bundle")):
            assert rows[start + j + 1] == case + " " + (allowed if case in ("direct", "bundle") else refused)
    versions = (here / "versions.txt").read_text().splitlines()
    assert len(versions) == 4
    for lang in ("kotlin", "csharp"):
        for variant in ("stock", "patched"):
            for mode in ("safe", "separate"):
                text = z.read(f"clip/{lang}-{variant}-{mode}.log").decode()
                assert text.rstrip().endswith("exit=0") and "ERROR:" not in text and "leaked" not in text
                build = "official" if variant == "stock" else "kotlin_passive"
                version = "4.8.stable." + ("mono." if lang == "csharp" else "") + build + ".6b1d9928d"
                assert version in text
                if variant == "patched":
                    assert versions[int(lang == "csharp")] == version
                    assert "engine=" + rows[4 + 7 * int(lang == "csharp")].split()[1] in text
                assert [s for s in text.splitlines() if s.startswith("CLIP_UI")] == [
                    f"CLIP_UI {step} hit=true" for step in ("inside", "outside", "unclipped", "hidden", "restored")
                ] + ["CLIP_UI_RESULT passed=true released=true"]
    assert versions[2:] == [versions[0]] * 2
print("28 launch preflights and 8 headless clip runs passed")
