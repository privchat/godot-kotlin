"""Replay app evidence against independent .NET frames and official export UUIDs."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image

folder = Path(sys.argv[1])
combined = sys.argv[2:] == ["--method-callback"]
report = json.loads((folder / ("apps.json" if combined else "result.json")).read_text())
assert report["passed"] and report["distinct_uuids"] and report["pck_matches"]
products = report["products"]
assert products["debug"]["pck_sha256"] == products["release"]["pck_sha256"]
assert report["engine_sha256"] == json.loads(
    (folder.parent / "stable-4.8-button-shortcut-tooltip/apps.json").read_text())["engine_sha256"]
clean = dict.fromkeys(("cb_held_live", "conn_handout_live", "conn_live", "instances_alive",
                       "owned_live", "pending_release", "script_refs_held"), 0)
with (ZipFile(folder / ("apps.zip" if combined else "evidence.zip")) as bundle,
      ZipFile(folder / "rebind.zip" if combined else folder.parent / "stable-4.8-script-rebind/evidence.zip") as pair,
      ZipFile(folder / "headless.zip" if combined else folder.parent / "stable-4.8-cross-script/logs.zip") as official):
    assert bundle.testzip() is None and json.loads(bundle.read("result.json")) == report
    reference = json.loads(pair.read("result.json"))
    assert reference["passed"]

    def window(key, scene):
        launcher = bundle.read(key + "-launcher.log").decode()
        assert "PASSIVE_LAUNCHSERVICES registered=true window=true" in launcher
        assert "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0" in launcher
        assert launcher.rstrip().endswith("[exit 0]")
        log = bundle.read(key + "-app.log").decode()
        assert f"PROBE_REQUEST channel=argv scene={scene}" in log
        assert f"PROBE_CLEANUP scene={scene} failures=0" in log
        verdict = json.loads(bundle.read(key + "-probe-result.json"))
        assert verdict["scene"] == scene and verdict["failures"] == 0 and verdict["callables_balanced"]
        assert verdict["arm64"] and verdict["platform"] == "macOS" and verdict["cleanup"] == clean
        return launcher, log

    for variant, name in (("debug", "macos"), ("release", "macos-release")):
        product = products[variant]
        assert product["passed"] and product["export_exit"] == product["signature_exit"] == 0
        assert product["library_uuid"] == json.loads(official.read(name + "-export.json"))["product_dylib_uuid"]
        assert product["skipped_kt_sources"] == 429
        assert bundle.read(variant + "-codesign.log").rstrip().endswith(b"[exit 0]")
        _, mouse = window(variant, "mouse_probe")
        assert "focused=false" in mouse and "clicks=1" in mouse and "dropped=payload@20,30->50,40" in mouse
        for method, renderer in (("mobile", "Forward Mobile"), ("forward_plus", "Forward+")):
            for thread in ("safe", "separate"):
                mode = method + "-" + thread
                key = variant + "-rebind-" + mode
                run = product["rebind"][mode]
                assert run["passed"] and not run["frame_mismatches"]
                launcher, log = window(key, "rebind_probe")
                assert f"--render-thread {thread} " in launcher and f"--rendering-method {method} " in launcher
                assert "Metal " in log and f" - {renderer} - Using Device" in log
                assert "instance_create=4 instance_create_fail=0 base_refused=0 instance_free=4 " in log
                cs = thread + "-csharp-" + method
                expected = reference["runs"][cs]
                assert [s for s in log.splitlines() if s.startswith("BORROW_UI")] == expected["trace"]
                for step in ("derived", "repeat", "wrong", "rebound", "freed"):
                    png = step + ".png"
                    source = pair.read(cs + "/" + png)
                    data = bundle.read(key + "-" + png)
                    assert hashlib.sha256(source).hexdigest() == expected["screenshots"][png]
                    assert hashlib.sha256(data).hexdigest() == run["frames"][png]
                    ref = Image.open(BytesIO(source)).convert("RGB")
                    frame = Image.open(BytesIO(data)).convert("RGB")
                    assert frame.size == (960, 540) and ref.size == (480, 260)
                    assert frame.crop((0, 0, 480, 260)).tobytes() == ref.tobytes()
                    for box in ((480, 0, 960, 260), (0, 260, 960, 540)):
                        area = frame.crop(box)
                        assert area.getcolors() == [(area.width * area.height, ref.getpixel((479, 259)))]
print("Verified 10 app windows, 40 Metal frames and 20,736,000 pixels against the paired baseline.")
