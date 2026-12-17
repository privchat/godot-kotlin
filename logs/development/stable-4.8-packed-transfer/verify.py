from pathlib import Path
import re
import sys
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity/texture-async-mip-readback"))
from tail_pair import verify

engines = {}
for variant in ("before", "after"):
    for mode in ("safe", "separate"):
        rows = []
        for lang in ("kotlin", "csharp"):
            text = (here / f"{lang}-{variant}-{mode}.log").read_text()
            assert ("4.8.stable." + ("mono." if lang == "csharp" else "") + "kotlin_passive.6b1d9928d") in text
            verify(text, variant == "after")
            digest = re.search(r"engine=([a-f0-9]{64}) exit=0\n\Z", text)[1]
            assert engines.setdefault((variant, lang), digest) == digest
            rows.append([s for s in text.splitlines() if s.startswith("PAIR ")])
        assert rows[0] == rows[1]
assert len(set(engines.values())) == 4
print("64 rounds, 32 matching pairs, 4 distinct builds")

for mode in ("debug", "release"):
    for tag in ("base", "fast"):
        text = (here / f"{tag}-{mode}.log").read_text()
        verify(text, True)
        assert "exit=0 " in text and f"engine={engines['after', 'kotlin']}" in text
        print(mode, tag, re.search(r"seconds=([0-9.]+)", text)[1])
for i in range(1, 4):
    text = (here / f"inspector-{i}.log").read_text()
    assert "ERROR:" not in text and "DEVELOPMENT_EXIT_CODE=0" in text
    for marker in ("MAP", "ROWS"):
        assert "EDITOR_PACKED_BYTE_" + marker + " metadata=true edited=true undo_redo=true cleaned=true" in text
