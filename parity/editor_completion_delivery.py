#!/usr/bin/env python3
"""Hold a real exact FIR result while a closed type dependency changes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

import editor_tooling as probe


GATE = """#!/usr/bin/env python3
import json
import os
from pathlib import Path
import runpy
import sys
import time

host = runpy.run_path(os.environ["GODOT_KOTLIN_COMPLETION_DELIVERY_HOST"])
main = host["main"]
source = Path(sys.argv[1])
gate = Path(os.environ["GODOT_KOTLIN_COMPLETION_DELIVERY_GATE"])
if "--prefix=shared" in sys.argv and not gate.exists():
    infer = main.__globals__["infer"]

    def hold(*args, **kwargs):
        answer = infer(*args, **kwargs)
        candidate = any(row.startswith("4 sharedText ") for row in answer.splitlines())
        gate.write_text(json.dumps({"old_candidate": candidate}), encoding="utf-8")
        release = gate.with_suffix(".release")
        deadline = time.monotonic() + 5
        while source.is_file() and not release.exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        return answer

    main.__globals__["infer"] = hold
main()
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log-dir", type=Path, default=probe.ROOT / "logs/development")
    parser.add_argument("--host", type=Path, default=probe.ROOT / "binding/compiler-tools/editor-completion/host.py")
    args = parser.parse_args()
    args.log_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-completion-delivery-") as directory:
        scratch = Path(directory).resolve()
        app = scratch / "Godot.app"
        subprocess.run(["cp", "-cR", probe.ROOT / "tools/Godot.app", app], check=True)
        (scratch / "_sc_").touch()
        project = scratch / "project"
        probe.prepare_analysis_project(project)
        scripts = project / "scripts"
        declared = scripts / "BareImportedValues.kt"
        declared.write_text("package sdk.editor.values\nval importedChoice: PrimaryValue = TODO()\n"
                            "val wrongValue: SecondaryValue = TODO()\n")
        declared_digest = hashlib.sha256(declared.read_bytes()).hexdigest()
        dependency = scripts / "SourceTypes.kt"
        original_types = "package sdk.editor.values\ntypealias PrimaryValue = String\ntypealias SecondaryValue = Int\n"
        dependency.write_text(original_types)
        wrapper = scratch / "gated-host.py"
        wrapper.write_text(GATE)
        wrapper.chmod(0o755)
        gate = scratch / "completion-gate"
        env = {key: value for key, value in os.environ.items() if not key.startswith("GODOT_KOTLIN_COMPLETION_")}
        env.update(GODOT_KOTLIN_EDITOR_PROBE="kindexedcompletiondelivery",
                   GODOT_KOTLIN_COMPLETION_DELIVERY_GATE=str(gate),
                   GODOT_KOTLIN_COMPLETION_DELIVERY_HOST=str(args.host.resolve()),
                   GODOT_KOTLIN_COMPLETION_HOST=str(wrapper))
        engine = app / "Contents/MacOS/Godot"
        result = subprocess.run([engine, "--headless", "--editor", "--path", project], capture_output=True,
                                text=True, env=env, timeout=90)
        output = result.stdout + result.stderr
        ready = json.loads(gate.read_text()) if gate.exists() else {}
        restored = dependency.read_text() == original_types and hashlib.sha256(declared.read_bytes()).hexdigest() == declared_digest
    log = args.log_dir / "editor-completion-delivery.log"
    log.write_text(output + f"\n[exit {result.returncode}]\n")
    markers = [line for line in output.splitlines() if line.startswith("KOTLIN_INDEXED_COMPLETION_DELIVERY")]
    unexpected = any("ERROR:" in line or "leaked at exit" in line or "Leaked instance" in line
                     for line in output.splitlines())
    passed = (result.returncode == 0 and ready.get("old_candidate") is True and restored and not unexpected
              and "KOTLIN_INDEXED_COMPLETION_DELIVERY_RESULT failures=0" in markers)
    report = {"passed": passed, "engine_exit": result.returncode, "old_candidate": ready.get("old_candidate"),
              "indexed_fixture_restored": restored, "witness": markers,
              "sha256": hashlib.sha256(log.read_bytes()).hexdigest()}
    (args.log_dir / "editor-completion-delivery.json").write_text(json.dumps(report, indent=2) + "\n")
    for marker in markers:
        print(marker)
    return not passed


if __name__ == "__main__":
    raise SystemExit(main())
