"""Recheck the scheduled video frame evidence without starting an engine."""
from pathlib import Path
from zipfile import ZipFile
import json
import sys
import tempfile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity"))
from video_canvas import verify_video, CLIP, sha256

with tempfile.TemporaryDirectory() as tmp, ZipFile(here / "runs.zip") as z:
    z.extractall(tmp)
    base = Path(tmp) / "theora1"
    report = json.loads((base / "report.json").read_text())
    assert sha256(CLIP) == report["clip"]
    count = 0
    for method in ("mobile", "forward_plus"):
        for thread in ("safe", "separate"):
            profile = method + "-" + thread
            reference = report["video_reference"][profile]
            for build in ("csharp", "debug", "release"):
                managed = build == "csharp"
                key = "video-canvas-" + profile
                out = base / ("csharp-" + profile if managed else build + "-" + key)
                output = (out / "engine.log" if managed else out.with_suffix(".log")).read_text()
                result = verify_video(out, output, method, thread, managed, file_clip=True)
                assert result["frames"] == reference["frames"] and result["trace"] == reference["trace"]
                assert reference["exit"] == 0
                if not managed:
                    product = report["products"][build]
                    row = product["runs"][key]
                    assert product["passed"] and row["exit"] == 0 and row["frames"] == result["frames"]
                    assert row["cleanup"]["callables_balanced"] and not any(row["cleanup"]["cleanup"].values())
                count += len(result["frames"])
    assert count == 156
    print(count, "frames verified")
