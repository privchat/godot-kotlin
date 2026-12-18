"""Parse the injected LaunchServices fixture without opening any OS windows."""
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from macos_launchservices import ROOT, stage_input_probe


def main():
    with tempfile.TemporaryDirectory() as scratch:
        project = Path(scratch) / "project"
        subprocess.run(["cp", "-cR", ROOT / "test-project", project], check=True)
        stage_input_probe(project, menu=True, gpu=True, graph=True, compute=True)
        script = (project / "scene/mouse_probe.gd").read_text()
        if script.count('preload("res://scene/mips.gd")') != 2:
            raise RuntimeError("Expected both basic and extended mip probes")
        cmd = [ROOT / "tools/Godot.app/Contents/MacOS/Godot", "--headless", "--path", project,
               "--check-only", "--script", "res://scene/mouse_probe.gd"]
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120, text=True)
        print(p.stdout, f"exit={p.returncode}")
        p.check_returncode()
        if "ERROR:" in p.stdout or "Godot Engine v4.8.stable.official.6b1d9928d" not in p.stdout:
            raise RuntimeError("Unexpected package script diagnostic or engine")


if __name__ == "__main__":
    main()
