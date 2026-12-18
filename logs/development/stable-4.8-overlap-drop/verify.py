"""Recheck signed headless reports, both engine traces and offscreen geometry."""
from pathlib import Path
from zipfile import ZipFile
import json
import sys
import tempfile

if not __debug__:
    raise RuntimeError("Assertions required")
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity/clip-hover"))
from window_pair import check_embedded, official_rows
from mask import verify

report = json.loads((here / "official.json").read_text())
assert report["native_run"] is False
with ZipFile(here / "editor.zip") as z:
    for name in ("ordinary-signature", "sdk-signature"):
        assert z.read(name + ".log").rstrip().endswith(b"[exit 0]")
    for lang in ("kotlin", "csharp"):
        result = report["official_headless"][lang]
        text = z.read(f"official-{lang}.log").decode()
        assert result["passed"] and result["exit"] == 0
        assert result["trace"] == official_rows(mirror=True) + ["WINDOW_DROP_RESULT passed=true released=true"]
        check_embedded(text, stock=True, kotlin=lang=="kotlin", mirror=True)
        for build in ("stock", "patched"):
            for mode in ("safe", "separate"):
                data = z.read(f"{lang}-{build}-{mode}-virtual.log").decode()
                assert data.rstrip().endswith(" exit=0") and "ERROR:" not in data and "leaked" not in data
                if build == "stock":
                    assert "engine=" + result["sha256"] + " exit=0" in data
                check_embedded(data, stock=build=="stock", kotlin=lang=="kotlin", mirror=True)
print("22 embedded cases, two signed references and eight editor runs")
with ZipFile(here / "reference.zip") as z, tempfile.TemporaryDirectory() as tmp:
    z.extractall(tmp)
    for backend in ("metal", "vulkan"):
        verify(Path(tmp) / backend, backend, routes=True, restored=True, mirror=True, stacked=True)

from window_pair import check_routes
with ZipFile(here / "reference.zip") as z:
    for backend in ("metal", "vulkan"):
        for lang in ("kotlin", "csharp"):
            for mode in ("safe", "separate"):
                text = z.read(f"{backend}/{lang}-{mode}/engine.log").decode()
                for old, new in (("local=(30, 30)", "local=(35, 35)"),
                                 ("OVERLAY_FRAME retarget", "OTHER retarget"),
                                 ("ALTERNATE overlay drag=0 checks=0", "ALTERNATE overlay drag=0 checks=2"),
                                 ("WINDOW_DROP hide_window", "OTHER hide_window")):
                    assert old in text
                    try:
                        check_routes(text.replace(old, new), kotlin=lang == "kotlin", native=False,
                                     stock=True, restored=True, mirror=True, stacked=True)
                    except ValueError:
                        continue
                    raise AssertionError((backend, lang, mode, old))
print("32 incorrect overlay and window event traces rejected")
