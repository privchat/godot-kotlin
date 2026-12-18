from pathlib import Path
from zipfile import ZipFile
import hashlib
import json

folder = Path(__file__).resolve().parent
with ZipFile(folder / "runs.zip") as z:
    data = json.loads(z.read("touch-export3/report.json"))
    assert data["helper"] == hashlib.sha256((folder.parents[2] / "examples/touch/stretch_touch.gd").read_bytes()).hexdigest()
    for probe in ("subviewport-touch", "touch-resize"):
        for mode in ("stock", "mapped"):
            prefix = f"{probe}-{mode}-3/"
            pair = json.loads(z.read(prefix + "official.json"))["official_headless"]
            trace = pair["kotlin"]["trace"]
            for language in ("kotlin", "csharp"):
                row = pair[language]
                assert row["trace"] == trace and row["passed"] and row["exit"] == 0
                log = z.read(prefix + "official-" + language + ".log").decode()
                assert "--headless" in log and log.rstrip().endswith("[exit 0]")
                assert ("--mapped" in log.splitlines()[0]) == (mode == "mapped")
                assert [s for s in log.splitlines() if s.startswith(("RESIZE_UI", "TOUCH_PAIR"))] == trace
            for variant in ("debug", "release"):
                product = data["products"][variant]
                assert product["passed"] and product["signature_exit"] == 0 and product["artifact_matches"]
                entry = product["runs"][probe + "-" + mode]
                raw = z.read(f"touch-export3/{variant}-{probe}-{mode}.log")
                assert hashlib.sha256(raw).hexdigest() == entry["log_sha256"]
                assert entry["exit"] == 0 and trace == entry["trace"] and not any(entry["cleanup"]["cleanup"].values())
            print(probe, mode, "two official runtimes and both Kotlin packages agree")
