"""Run the ordinary official engine side of the window baseline without a window."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "parity"))
from macos_video_reference import ROOT, SCENE, LOCK, version, run
from video_canvas import CLIP, clip_events

logs = Path(sys.argv[1]).resolve()
engine = ROOT / "tools/Godot.app/Contents/MacOS/Godot"
version(engine, LOCK["godot_release"].replace("-", ".") + ".official." + LOCK["engine_commit"][:9])
with tempfile.TemporaryDirectory() as tmp:
    project = Path(tmp) / "project"
    subprocess.run(["cp", "-cR", ROOT / "test-project", project], check=True)
    shutil.copy2(CLIP, project)
    env = dict(os.environ, HOME=tmp, CFFIXED_USER_HOME=tmp)
    for key in ("GODOT_KOTLIN_PROBE", "GODOT_KOTLIN_MANUAL_LOADER"):
        env.pop(key, None)
    code, text, _ = run([engine, "--headless", "--path", project, "--disable-crash-handler", "--audio-driver", "Dummy",
                         "--quit-after", "2400", f"res://scene/{SCENE}.tscn", "--fixed-fps", "60", "--",
                         f"--probe={SCENE}", "--video-file"], logs / "ordinary.log", env=env, timeout=90)
    assert not code and "ERROR:" not in text and f"PROBE_CLEANUP scene={SCENE} failures=0" in text
    assert clip_events(text) == clip_events((logs / "csharp-stock/engine.log").read_text())
    print("official ordinary and .NET matched")
