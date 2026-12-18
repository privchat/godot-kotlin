"""Replay offscreen traces in window report slots. Does not claim native window coverage."""
from pathlib import Path
from zipfile import ZipFile
import sys
import unittest

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity"))
from mip_contract import check_window_engines, check_window_pairs, full_mip_rows


class Audit(unittest.TestCase):
    def test_engine_identity(self):
        hashes = {}
        for line in (here / "engines.sha256").read_text().splitlines():
            digest, path = line.split()
            name = Path(path).name
            key = name.replace("-mono", "-csharp") if name.endswith("-mono") else name + "-kotlin"
            hashes[key] = digest
        initial = check_window_engines(hashes)
        check_window_engines(hashes, initial)
        for key in hashes:
            with self.assertRaises(ValueError):
                check_window_engines({**hashes, key: "0" * 64}, initial)
            with self.assertRaises(ValueError):
                check_window_engines({**hashes, key: next(v for k, v in hashes.items() if k != key)})
            with self.assertRaises(ValueError):
                check_window_engines({k:v for k,v in hashes.items() if k != key})

    def test_pair_integrity(self):
        with ZipFile(here.parent / "stable-4.8-window-dispatch/logs.zip") as z:
            for mode in ("safe", "separate"):
                runs = {}
                for phase in ("before", "after"):
                    for lang in ("kotlin", "csharp"):
                        text = z.read(f"dispatch106-{phase}/{lang}-{mode}.log").decode()
                        rows = full_mip_rows(text, phase == "before", lang == "kotlin", integers=True, normalized=True)
                        for method in ("mobile", "forward_plus"):
                            runs[f"{phase}-{lang}-{method}"] = dict(trace=rows, passed=True, exit=0)
                check_window_pairs(runs)
                for key, record in runs.items():
                    for change in (dict(passed=False), dict(exit=1), dict(trace=record["trace"][:-1]),
                                   dict(trace=record["trace"][:-1] + ["wrong"])):
                        with self.assertRaises(ValueError):
                            check_window_pairs({**runs, key: {**record, **change}})
                    with self.assertRaises(ValueError):
                        check_window_pairs({k:v for k,v in runs.items() if k != key})


if __name__ == "__main__":
    unittest.main()
