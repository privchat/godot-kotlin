"""Verify stock GraphEdit signal routing with and without the optional guard."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from passive_tooltip_matrix import DOTNET, LOCK, ROOT, run, sha256, stage, version


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", type=Path, required=True)
    parser.add_argument("--logs", type=Path, required=True)
    args = parser.parse_args()
    app = args.app.resolve()
    logs = args.logs.resolve()
    logs.mkdir(parents=True)
    records = {}
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        home = base / "home"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), CFFIXED_USER_HOME=str(home), DOTNET_ROOT=str(DOTNET.parent),
                   DOTNET_CLI_HOME=str(home), DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1",
                   NUGET_PACKAGES=str(base / "packages"), DOTNET_GENERATE_ASPNET_CERTIFICATE="false")
        projects = stage(base, app / "Contents/Resources/GodotSharp", HERE / "stock.gd",
                         "kotlin_graph_drag_targets.kt", "GraphDragTargetsReference.cs", "GraphStock")
        for language, package in (("kotlin", ROOT / "tools/Godot.app"), ("csharp", app)):
            if run(["codesign", "--verify", "--deep", "--strict", package], logs / f"{language}-signature.log")[0]:
                raise RuntimeError(language)
            engine = package / "Contents/MacOS/Godot"
            suffix = "mono.official" if language == "csharp" else "official"
            release = LOCK["godot_release"].replace("-", ".")
            version(engine, f"{release}.{suffix}.{LOCK['engine_commit'][:9]}")
            project = projects[language]
            shutil.copy2(ROOT / "examples/graph/drag_guard.gd", project)
            drag = (HERE / "drag.gd").read_text().replace("Input.parse_input_event(event)", "root.push_input(event)")
            (project / "drag.gd").write_text(drag.replace("await RenderingServer.frame_post_draw", "await root.get_tree().process_frame"))
            if language == "csharp" and run([DOTNET, "build"], logs / "build.log", cwd=project, env=env)[0]:
                raise RuntimeError("managed build failed")
            for mode in ("stock", "guard"):
                key = language + "-" + mode
                code, output, _ = run([engine, "--headless", "--path", project, "--quit-after", "600",
                                       "--script", "res://probe.gd", "--", "--" + mode], logs / (key + ".log"), env=env, timeout=90)
                rows = [s for s in output.splitlines() if s.startswith("GRAPH_STOCK ")]
                errors = [line for line in output.splitlines() if "ERROR:" in line]
                # Only the negative control renders an invalid port for a frame.
                expected_errors = ["ERROR: Index p_port_idx = 0 is out of bounds (left_port_cache.size() = 0)."] * 2
                passed = (not code and errors == (expected_errors if mode == "stock" else [])
                          and "leaked" not in output and len(rows) == 10
                          and rows[-1] == "GRAPH_STOCK passed=true")
                records[key] = dict(engine=sha256(engine), exit=code, trace=rows, errors=errors, expected_behavior=passed)
                print(key, passed)
    (logs / "report.json").write_text(json.dumps(records, indent=2))
    if not all(r["expected_behavior"] for r in records.values()) or any(
            records["kotlin-" + m]["trace"] != records["csharp-" + m]["trace"] for m in ("stock", "guard")):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
