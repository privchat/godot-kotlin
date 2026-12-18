"""Recheck the scheduled video frame evidence without starting an engine."""
from pathlib import Path
from zipfile import ZipFile
import json
import sys
import tempfile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity"))
from video_canvas import check_clip, verify_video, CLIP, sha256

with tempfile.TemporaryDirectory() as tmp, ZipFile(here / "runs.zip") as z:
    z.extractall(tmp)
    stock = Path(tmp) / "video-stock3"
    official = json.loads((stock / "report.json").read_text())
    assert official["clip"] == sha256(CLIP)
    ref = official["video_reference"]["stock"]
    assert ref["exit"] == 0 and ref["frames"] == {}
    for variant in ("csharp", "debug", "release"):
        log = stock / ("csharp-stock/engine.log" if variant == "csharp" else variant + "-video-stock.log")
        text = log.read_text()
        assert "official.6b1d9928d" in text and "VIDEO_STREAM_VIRTUALS_RESULT failures=0" in text
        assert check_clip(None, text, None) == ref["trace"]
        assert [line for line in ref["trace"] if line.startswith("VIDEO_TEXTURE")] == [
            f"VIDEO_TEXTURE phase={n} updates={count}" for n, count in enumerate((5, 17, 29))]
        if variant != "csharp":
            product = official["products"][variant]
            row = product["runs"]["video-stock"]
            assert product["passed"] and product["export_exit"] == row["exit"] == 0
            assert row["log_sha256"] == sha256(log) and row["trace"] == ref["trace"]
            assert row["cleanup"]["callables_balanced"] and not any(row["cleanup"]["cleanup"].values())
    print("Official C# and both stock exports matched")
    base = Path(tmp) / "theora4"
    report = json.loads((base / "report.json").read_text())
    assert sha256(CLIP) == report["clip"]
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
