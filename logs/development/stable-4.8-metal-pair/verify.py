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
