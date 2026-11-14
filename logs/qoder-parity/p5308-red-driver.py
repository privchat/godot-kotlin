#!/usr/bin/env python3
"""Run the new control-name staging test against the current dylib (before-change red)."""
import sys, tempfile, shutil, traceback
from pathlib import Path
sys.path.insert(0, "/Users/brian/projects/MMORPG/godot-kotlin/parity")
import editor_vcs as ev

ROOT = ev.ROOT
ext = ROOT / "test-project/addons/godot-kotlin"
with tempfile.TemporaryDirectory(prefix="p5308-red-") as temp:
    scratch = Path(temp)
    (scratch / "home").mkdir()
    app = scratch / "Godot.app"
    shutil.copytree(ROOT / "tools/Godot.app", app, symlinks=True)
    engine = app / "Contents/MacOS/Godot"
    try:
        outcomes = ev.verify_untracked_control_name(engine, scratch, ext)
        print("RED_DRIVER unexpected_pass outcomes=", outcomes, flush=True)
        sys.exit(0)
    except AssertionError:
        print("RED_DRIVER AssertionError (intended staging refusal):", flush=True)
        traceback.print_exc()
        sys.exit(3)