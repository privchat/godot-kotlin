#!/usr/bin/env python3
"""Run the real beta3 importer with valid and malformed Error returns."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from parity import csharp_reference as ref
import dev


def check(engine, workspace, out, *, fixture, env):
    out.mkdir(parents=True, exist_ok=True)
    plugin = workspace / "addons/import_probe"
    plugin.mkdir(parents=True)
    probe = (ROOT / "parity/csharp-import/probe.gd").read_text()
    (plugin / "probe.gd").write_text(probe.replace("@SCRIPT@", f"res://scripts/{fixture}"))
    (plugin / "plugin.cfg").write_text('[plugin]\nname="Importer error probe"\nscript="probe.gd"\n')
    with (workspace / "project.godot").open("a") as settings:
        settings.write('\n[editor_plugins]\nenabled=PackedStringArray("res://addons/import_probe/plugin.cfg")\n')
    (workspace / "work.kimp").write_text("  hello\n")
    command = [str(engine), "--headless", "--editor", "--path", str(workspace), "--max-fps", "60", "--quit-after", "2100"]
    code, output, seconds = ref.run(command, out / "editor.log", env=env, timeout=45)
    trace = ref.prefixed(output, "CSHARP_IMPORT ")
    diagnostics = dev.engine_diagnostic_lines(output)
    widths = ref.prefixed(output, "EDITOR_IMPORT_WIDTHS ")
    expected_widths = [f"EDITOR_IMPORT_WIDTHS case={i} metadata=[true, true, true] direct=1 clean=true" for i in range(6)]
    typed = fixture.endswith(".cs")
    expected_diagnostics = [] if typed else [f"Error importing 'res://editor_import_wide_{i}.kimp'." for i in range(6)]
    diagnostic_ok = len(diagnostics) == len(expected_diagnostics) and all(
        any(expected in seen for seen in diagnostics) for expected in expected_diagnostics)
    cleanup = None if typed else ref.kotlin_instance_cleanup(output)
    artifacts = sorted((workspace / ".godot/imported").glob("work.kimp-*.res"))
    generated = sorted((workspace / ".godot/imported").glob("work.kimp-*.note.txt"))
    marker = ref.prefixed(output, "CSHARP_IMPORT_RESULT ")
    passed = (code == 0 and marker == ["CSHARP_IMPORT_RESULT failures=0"] and widths == ([] if typed else expected_widths)
              and diagnostic_ok and (typed or cleanup == ref.EXPECTED_KOTLIN_CLEANUP)
              and trace + marker == ref.IMPORT_EDITOR_TRACE and len(artifacts) == len(generated) == 1)
    summary = {"passed": passed, "exit": code, "seconds": seconds, "shared": trace,
               "widths": widths, "diagnostics": diagnostics, "cleanup": cleanup,
               "resource_sha256": ref.sha256(artifacts[0]) if artifacts else None,
               "generated_sha256": ref.sha256(generated[0]) if generated else None,
               "result": marker, "csharp": typed}
    (out / "result.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    options = parser.parse_args()
    out = options.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-import-error-domain-") as temp:
        work = Path(temp).resolve()
        (work / "project.godot").write_text(
            'config_version=5\n[application]\nconfig/name="Kotlin Import Error Domain"\n'
            '[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
        fixture = "kotlin_import_plugin.kt"
        ref.stage_kotlin_extension(work, fixture, dev)
        env = dict(os.environ, GODOT_KOTLIN_IMPORT_ERROR_WIDTHS="1")
        warmup = [str(dev.ENGINE), "--headless", "--path", str(work), "--import", "--quit-after", "120"]
        code, output, _ = ref.run(warmup, out / "warmup.log", env=env, timeout=120)
        if code or dev.engine_diagnostic_lines(output):
            raise RuntimeError("Importer editor warmup failed")
        result = check(dev.ENGINE, work, out, fixture=fixture, env=env)
    print("EDITOR_IMPORT_ERROR_DRIVER", json.dumps(result))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
