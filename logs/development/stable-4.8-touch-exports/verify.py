from pathlib import Path
from zipfile import ZipFile
import hashlib
import json

folder = Path(__file__).resolve().parent
report = json.loads((folder / "report.json").read_text())
root = folder.parents[2]
assert hashlib.sha256((root / "examples/touch/stretch_touch.gd").read_bytes()).hexdigest() == report["helper"]
assert report["tpz"] == json.loads((root / "tools.lock.json").read_text())["required"]["export_templates"]["sha256"]
assert len({p["library_uuid"] for p in report["products"].values()}) == 2
with ZipFile(folder / "logs.zip") as logs, ZipFile(folder.parent / "stable-4.8-touch-mapped/runs.zip") as reference:
    for variant in ("debug", "release"):
        product = report["products"][variant]
        assert product["passed"] and product["artifact_matches"] and product["skipped_kt_sources"] == 429
        assert product["signature_exit"] == product["export_exit"] == 0
        for step in ("codesign", "export"):
            text = logs.read(f"{variant}-{step}.log").decode()
            assert text.rstrip().endswith("[exit 0]")
        assert text.count("Storing File: res://stretch_touch.gd.remap") == 1
        for probe in ("subviewport-touch", "touch-resize"):
            for mode in ("stock", "mapped"):
                run = product["runs"][probe + "-" + mode]
                raw = logs.read(f"{variant}-{probe}-{mode}.log")
                assert hashlib.sha256(raw).hexdigest() == run["log_sha256"]
                text = raw.decode()
                assert "--headless" in text and ("--mapped" in text.splitlines()[0]) == (mode == "mapped")
                assert "v4.8.stable.official.6b1d9928d" in text and text.rstrip().endswith("[exit 0]")
                assert run["exit"] == run["cleanup"]["failures"] == 0 and run["cleanup"]["callables_balanced"]
                assert len(run["cleanup"]["cleanup"]) == 7 and not any(run["cleanup"]["cleanup"].values())
                pair = json.loads(reference.read(f"{probe}-{mode}-2/official.json"))["official_headless"]
                assert pair["csharp"]["trace"] == run["trace"] == [
                    s for s in text.splitlines() if s.startswith(("RESIZE_UI", "TOUCH_PAIR"))]
                print(variant, probe, mode, "verified")
