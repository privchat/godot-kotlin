"""Recheck the scheduled video frame evidence without starting an engine."""
from pathlib import Path
from zipfile import ZipFile
import json
import sys
import tempfile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity"))
from video_canvas import clip_events, verify_video, CLIP, sha256

with tempfile.TemporaryDirectory() as tmp, ZipFile(here / "runs.zip") as z:
    z.extractall(tmp)
    base = Path(tmp) / "video-cross1"
    report = json.loads((base / "report.json").read_text())
    assert sha256(CLIP) == report["clip"]
    events = report["video_reference"]["stock"]["events"]
    for name in ("ordinary.log", "csharp-stock/engine.log"):
        log = (base / name).read_text()
        assert "official.6b1d9928d" in log and "[exit 0]" in log and "VIDEO_STREAM_VIRTUALS_RESULT failures=0" in log
        assert clip_events(log) == events
    assert events[0:6:2] == [f"VIDEO_TEXTURE phase={i} updates={v}" for i, v in enumerate((5, 17, 29))]
    for i in range(6):
        swapped = events.copy()
        swapped[i], swapped[i+1] = swapped[i+1], swapped[i]
        try:
            clip_events("\n".join(swapped))
        except ValueError:
            continue
        raise AssertionError("out of order events accepted")
    print("official engines matched; six event swaps refused")
    count = rejected = 0
    for method in ("mobile", "forward_plus"):
        for thread in ("safe", "separate"):
            profile = method + "-" + thread
            reference = report["video_reference"][profile]
            for build in ("csharp", "debug", "release"):
                managed = build == "csharp"
                key = "video-canvas-" + profile
                out = base / ("csharp-" + profile if managed else build + "-" + key)
                output = (out / "engine.log" if managed else out.with_suffix(".log")).read_text()
                assert clip_events(output) == events
                result = verify_video(out, output, method, thread, managed, file_clip=True)
                assert result["frames"] == reference["frames"] and result["trace"] == reference["trace"]
                assert reference["exit"] == 0
                if not managed:
                    product = report["products"][build]
                    row = product["runs"][key]
                    assert product["passed"] and row["exit"] == 0 and row["frames"] == result["frames"]
                    assert row["cleanup"]["callables_balanced"] and not any(row["cleanup"]["cleanup"].values())
                count += len(result["frames"])
                for i in range(3):
                    row = next(line for line in output.splitlines() if line.startswith(f"VIDEO_FILE phase={i} "))
                    bad = [output.replace(row, f"VIDEO_FILE phase={i} position={v} held=3")
                           for v in (i + 0.34, i + 0.8, "nan")]
                    path = out / f"clip{i}.png"
                    data = path.read_bytes()
                    try:
                        for n, text in enumerate([*bad, output]):
                            if n == len(bad):
                                path.write_bytes((out / f"clip{(i+1)%3}.png").read_bytes())
                            try:
                                verify_video(out, text, method, thread, managed, native=True, file_clip=True)
                            except ValueError as err:
                                if n < len(bad):
                                    assert "timestamp" in str(err)
                                else:
                                    assert str(path) in str(err)
                                rejected += 1
                            else:
                                raise AssertionError("invalid capture accepted")
                    finally:
                        path.write_bytes(data)
    assert count == 156
    assert rejected == 144
    print(count, "frames verified,", rejected, "invalid captures rejected")
