#!/usr/bin/env python3
"""Run the new control-name staging test against the fixed dylib (after-change green)."""
import sys, tempfile, shutil, traceback
from pathlib import Path
sys.path.insert(0, "/Users/brian/projects/MMORPG/godot-kotlin/parity")
import editor_vcs as ev

ROOT = ev.ROOT
ext = ROOT / "test-project/addons/godot-kotlin"
with tempfile.TemporaryDirectory(prefix="p5308-green-") as temp:
    scratch = Path(temp)
    (scratch / "home").mkdir()
    app = scratch / "Godot.app"
    shutil.copytree(ROOT / "tools/Godot.app", app, symlinks=True)
    engine = app / "Contents/MacOS/Godot"
    try:
        outcomes = ev.verify_untracked_control_name(engine, scratch, ext)
        print("GREEN_DRIVER pass outcomes=", outcomes, flush=True)
        sys.exit(0)
    except AssertionError:
        print("GREEN_DRIVER AssertionError:", flush=True)
        traceback.print_exc()
        sys.exit(3)