import json
from pathlib import Path
from zipfile import ZipFile

with ZipFile(Path(__file__).with_name("runs.zip")) as z:
    engines = {}
    for name in ("subviewport-touch", "touch-resize"):
        for mode in ("stock", "mapped"):
            folder = f"{name}-{mode}-2/"
            report = json.loads(z.read(folder + "official.json"))
            assert not report["native_run"] and report["engine_commit"].startswith("6b1d9928d")
            pair = report["official_headless"]
            assert pair["kotlin"]["trace"] == pair["csharp"]["trace"]
            for lang in ("kotlin", "csharp"):
                row = pair[lang]
                assert row["passed"] and not row["diagnostics"] and row["exit"] == 0
                assert engines.setdefault(lang, row["sha256"]) == row["sha256"]
                log = z.read(folder + f"official-{lang}.log").decode()
                assert "--headless" in log and ("--mapped" in log) == (mode == "mapped")
                assert log.rstrip().endswith("[exit 0]")
                trace = row["trace"]
                assert trace == [s for s in log.splitlines() if s.startswith(("TOUCH_PAIR", "RESIZE_UI"))]
                assert trace[-1].endswith("passed=true released=true")
                if name == "subviewport-touch":
                    assert len(trace) == 6
                    missed = [s.split()[1] for s in trace[:-1] if "edge=false" in s]
                    assert missed == (["both", "right", "bottom"] if mode == "stock" else [])
                    assert all(s.endswith("start=true drag=true finish=true") for s in trace[:-1])
                else:
                    assert [s.split()[1][5:] for s in trace[:-1]] == "down cross cancel reuse finish rotate retarget".split()
            print(name, mode, "verified")
    assert len(set(engines.values())) == 2
