"""Replay Metal pair, reuse, mip and disabled-device records."""
from pathlib import Path
import json
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity"))
from mip_contract import verify_transfers, full_mip_rows

if not __debug__:
    raise RuntimeError("Enable assertions")
rejected = 0
with ZipFile(here / "logs.zip") as z:
    parse = z.read("parse.log")
    assert b"4.8.stable.official.6b1d9928d" in parse and b"ERROR:" not in parse and parse.strip().endswith(b"exit=0")
    for variant in ["before", "after"]:
        fixed = variant == "after"
        runs = json.loads(z.read(variant + "/runs.json"))
        reference = None
        assert len(runs) == 8
        for lang in ["kotlin", "csharp"]:
            for mode in ["safe", "separate", "official", "disabled"]:
                key = lang + "-" + mode
                assert runs[key]["exit"] == 0 and "--headless" in runs[key]["args"]
                text = z.read(variant + "/" + key + ".log").decode()
                assert "6b1d9928d" in text and "ERROR:" not in text and "leaked" not in text
                rows = [s for s in text.splitlines() if s.startswith(("PAIR ", "REUSE "))]
                if mode in ("official", "disabled"):
                    assert not rows and "OFFSCREEN display=headless rd=false" in text
                    assert "TEXTURE_MIPS " not in text and "FORMAT_MIPS " not in text
                    continue
                assert "HEADLESS_LOCAL_METAL device= Apple M3 Max" in text
                verify_transfers(text, fixed)
                mips = full_mip_rows(text, not fixed, lang == "kotlin")
                assert len(mips) == 46 and (reference is None or reference == mips)
                reference = mips
                for row in rows:
                    for replacement in ("", row + "\n" + row, row.replace("closed=true", "closed=false")):
                        try:
                            verify_transfers(text.replace(row, replacement), fixed)
                        except ValueError:
                            rejected += 1
                        else:
                            raise ValueError(row)
assert rejected == 216
print("8 GPU runs, 8 controls, 368 mip rows, 64 pairs, 96 reuse callbacks, 216 mutations rejected")
