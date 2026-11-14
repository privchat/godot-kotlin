#!/usr/bin/env python3
"""Observe current-dylib staging of control-char-named untracked files via the public editor entry."""
import sys, tempfile, shutil
from pathlib import Path
sys.path.insert(0, "/Users/brian/projects/MMORPG/godot-kotlin/parity")
import editor_vcs as ev

ROOT = ev.ROOT
ext = ROOT / "test-project/addons/godot-kotlin"
with tempfile.TemporaryDirectory(prefix="p5308-lf-") as temp:
    scratch = Path(temp)
    (scratch / "home").mkdir()
    app = scratch / "Godot.app"
    shutil.copytree(ROOT / "tools/Godot.app", app, symlinks=True)
    engine = app / "Contents/MacOS/Godot"
    git = ev.git
    project = scratch / "control-name"
    ev.prepare(project, ext, True)
    git(project, "reset", "--hard", "-q")
    (project / "addons/probe/probe.gd").write_text(ev.UNTRACKED_PROBE)
    (project / ".git/info/exclude").write_text("preview_case\npreview_path\n")
    canon = str(project.resolve())
    grants = {"GODOT_KOTLIN_VCS_SHOW_UNTRACKED_ROOT": canon,
              "GODOT_KOTLIN_VCS_STAGE_UNTRACKED_ROOT": canon}
    contents = b"preview line one\npreview line two\n"
    head = git(project, "rev-parse", "HEAD")
    for label, name in (("LF", "pre\npost.txt"), ("CR", "pre\rpost.txt"), ("TAB", "pre\tpost.txt")):
        target = project / name
        target.write_bytes(contents)
        (project / "preview_path").write_text(name)
        (project / "preview_case").write_text("stage")
        idx_before = (project / ".git/index").read_bytes()
        print(f"\n========== shape={label} name={name!r} ==========", flush=True)
        try:
            result = ev.run(engine, project, "--editor", write=True, launch_options=grants)
            out = result["output"]
            staged = git(project, "diff", "--cached", "--name-only", "-z")
            print(f"OBSERVE {label} exit={result['exit']} staged_name={staged!r} "
                  f"refused_stage={'KotlinGitStatus refused stage:' in out} "
                  f"index_changed={(project / '.git/index').read_bytes() != idx_before} "
                  f"head_same={git(project, 'rev-parse', 'HEAD') == head} "
                  f"worktree_same={target.read_bytes() == contents}", flush=True)
        except RuntimeError as e:
            print(f"OBSERVE {label} RUNTIME_ERROR: {e}", flush=True)
        # constructive cleanup: unstage if staged, then remove the file
        git(project, "reset", "-q", "--", name)
        target.unlink()