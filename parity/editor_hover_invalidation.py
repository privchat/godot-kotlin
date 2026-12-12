#!/usr/bin/env python3
"""Check a real CodeEdit hover after a source change or a same-widget script repath."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

import editor_tooling as probe


def prepare_indexed_hover_project(project):
    probe.prepare_analysis_project(project)
    scripts = project / "scripts"
    (scripts / "HoverMembers.kt").write_text(
        "package sdk.editor.hover\n"
        "class FirstReceiver { fun hoverTarget(): Int = 1 }\n"
        "class SecondReceiver { fun hoverTarget(): Int = 2 }\n"
        "fun currentReceiver(): ReceiverType = TODO()\n"
    )
    (scripts / "HoverTypes.kt").write_text("package sdk.editor.hover\ntypealias ReceiverType = FirstReceiver\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log-dir", type=Path, default=probe.ROOT / "logs/development")
    parser.add_argument("--mode", choices=("filesystem", "repath"), default="filesystem")
    args = parser.parse_args()
    args.log_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-indexed-hover-") as directory:
        scratch = Path(directory).resolve()
        app = scratch / "Godot.app"
        subprocess.run(["cp", "-cR", probe.ROOT / "tools/Godot.app", app], check=True)
        (scratch / "_sc_").touch()
        project = scratch / "project"
        prepare_indexed_hover_project(project)
        scripts = project / "scripts"
        declarations = scripts / "HoverMembers.kt"
        declarations_digest = hashlib.sha256(declarations.read_bytes()).hexdigest()
        dependency = scripts / "HoverTypes.kt"
        original_type = dependency.read_text()
        env = {key: value for key, value in os.environ.items() if not key.startswith("GODOT_KOTLIN_COMPLETION_")}
        env.update(GODOT_KOTLIN_EDITOR_PROBE="kindexedhoverinvalidation",
                   GODOT_KOTLIN_HOVER_INVALIDATION_MODE=args.mode,
                   GODOT_KOTLIN_COMPLETION_HOST=str(probe.ROOT / "binding/compiler-tools/editor-completion/host.py"))
        result = subprocess.run([app / "Contents/MacOS/Godot", "--headless", "--editor", "--path", project,
                                 "--log-file", args.log_dir.resolve() / "editor-hover-engine.log"],
                                capture_output=True, text=True, env=env, timeout=90)
        output = result.stdout + result.stderr
        restored = dependency.read_text() == original_type and hashlib.sha256(declarations.read_bytes()).hexdigest() == declarations_digest
    log = args.log_dir / "editor-hover-invalidation.log"
    log.write_text(output + f"\n[exit {result.returncode}]\n")
    markers = [line for line in output.splitlines() if line.startswith("KOTLIN_INDEXED_HOVER_INVALIDATION")]
    unexpected = any("ERROR:" in line or "leaked at exit" in line or "Leaked instance" in line
                     for line in output.splitlines())
    passed = (result.returncode == 0 and restored and not unexpected
              and "KOTLIN_INDEXED_HOVER_INVALIDATION_RESULT failures=0" in markers)
    report = {"passed": passed, "mode": args.mode, "engine_exit": result.returncode, "declared_source_and_dependency_restored": restored,
              "witness": markers, "sha256": hashlib.sha256(log.read_bytes()).hexdigest()}
    (args.log_dir / "editor-hover-invalidation.json").write_text(json.dumps(report, indent=2) + "\n")
    for marker in markers:
        print(marker)
    return not passed


if __name__ == "__main__":
    raise SystemExit(main())
