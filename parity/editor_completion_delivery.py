#!/usr/bin/env python3
"""Hold a real FIR completion while a closed type dependency changes before delivery."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

import editor_tooling as probe


GATE = r"""#!/usr/bin/env python3
import json
import os
from pathlib import Path
import runpy
import sys
import time

host = runpy.run_path(os.environ["GODOT_KOTLIN_COMPLETION_DELIVERY_HOST"])
main = host["main"]
gate = Path(os.environ["GODOT_KOTLIN_COMPLETION_DELIVERY_GATE"])
phase = os.environ["GODOT_KOTLIN_COMPLETION_DELIVERY_PHASE"]

if sys.argv[1] == "--verify-inputs":
    main()
    with gate.with_suffix(".receipts").open("a", encoding="utf-8") as receipts:
        receipts.write(("accepted" if Path(sys.argv[5]).is_file() else "refused") + "\n")
else:
    source, response = map(Path, sys.argv[1:3])
    tracked = "--prefix=shared" in sys.argv
    first = tracked and not gate.exists()

    def hold(answer):
        rows = answer.splitlines()
        gate.write_text(json.dumps({
            "old_candidate": any(row.startswith(("1 sharedText ", "4 sharedText ")) for row in rows),
            "published": response.is_file(),
            "sealed": any(row.startswith("ROOTS" + chr(9)) for row in rows),
        }), encoding="utf-8")
        release = gate.with_suffix(".release")
        deadline = time.monotonic() + 5
        while source.is_file() and not release.exists() and time.monotonic() < deadline:
            time.sleep(0.02)

    if tracked:
        infer = main.__globals__["infer"]

        def observe_inference(*args, **kwargs):
            with gate.with_suffix(".compiles").open("a", encoding="utf-8") as compiles:
                compiles.write("compile\n")
            answer = infer(*args, **kwargs)
            if first and phase == "before-publication":
                hold(answer)
            return answer

        main.__globals__["infer"] = observe_inference
    main()
    if first and phase != "before-publication" and response.is_file():
        hold(response.read_text(encoding="utf-8"))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log-dir", type=Path, default=probe.ROOT / "logs/development")
    parser.add_argument("--host", type=Path, default=probe.ROOT / "binding/compiler-tools/editor-completion/host.py")
    parser.add_argument("--phase", choices=("before-publication", "after-publication", "warm-cache", "expired-cache"),
                        default="before-publication")
    parser.add_argument("--mode", choices=("exact", "receiver"), default="exact")
    args = parser.parse_args()
    if args.phase in ("warm-cache", "expired-cache") and args.mode != "receiver":
        parser.error(f"{args.phase} requires the ordinary receiver fixture")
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
        if args.mode == "receiver":
            declared.write_text("package sdk.editor.values\n"
                                "class FirstReceiver { fun sharedText() = 1 }\n"
                                "class SecondReceiver { fun sharedNumber() = 2 }\n"
                                "fun currentReceiver(): PrimaryValue = TODO()\n")
            original_types = "package sdk.editor.values\ntypealias PrimaryValue = FirstReceiver\n"
        else:
            declared.write_text("package sdk.editor.values\nval importedChoice: PrimaryValue = TODO()\n"
                                "val wrongValue: SecondaryValue = TODO()\n")
            original_types = "package sdk.editor.values\ntypealias PrimaryValue = String\ntypealias SecondaryValue = Int\n"
        declared_digest = hashlib.sha256(declared.read_bytes()).hexdigest()
        dependency = scripts / "SourceTypes.kt"
        dependency.write_text(original_types)
        wrapper = scratch / "gated-host.py"
        wrapper.write_text(GATE)
        wrapper.chmod(0o755)
        gate = scratch / "completion-gate"
        env = {key: value for key, value in os.environ.items() if not key.startswith("GODOT_KOTLIN_COMPLETION_")}
        env.update(GODOT_KOTLIN_EDITOR_PROBE="kindexedcompletiondelivery",
                   GODOT_KOTLIN_COMPLETION_DELIVERY_GATE=str(gate),
                   GODOT_KOTLIN_COMPLETION_DELIVERY_PHASE=args.phase,
                   GODOT_KOTLIN_COMPLETION_DELIVERY_MODE=args.mode,
                   GODOT_KOTLIN_COMPLETION_DELIVERY_HOST=str(args.host.resolve()),
                   GODOT_KOTLIN_COMPLETION_HOST=str(wrapper))
        engine = app / "Contents/MacOS/Godot"
        try:
            result = subprocess.run([engine, "--headless", "--editor", "--path", project], capture_output=True,
                                    text=True, env=env, timeout=90)
        except subprocess.TimeoutExpired as timeout:
            output = (timeout.stdout or b"").decode(errors="replace") + (timeout.stderr or b"").decode(errors="replace")
            exit_code = 124
        else:
            output = result.stdout + result.stderr
            exit_code = result.returncode
        ready = json.loads(gate.read_text()) if gate.exists() else {}
        receipts = gate.with_suffix(".receipts")
        verification = receipts.read_text().splitlines() if receipts.exists() else []
        compiles = gate.with_suffix(".compiles")
        compiler_jobs = len(compiles.read_text().splitlines()) if compiles.exists() else 0
        restored = dependency.read_text() == original_types and hashlib.sha256(declared.read_bytes()).hexdigest() == declared_digest
    log = args.log_dir / "editor-completion-delivery.log"
    log.write_text(output + f"\n[exit {exit_code}]\n")
    markers = [line for line in output.splitlines() if line.startswith("KOTLIN_INDEXED_COMPLETION_DELIVERY")]
    unexpected = any("ERROR:" in line or "leaked at exit" in line or "Leaked instance" in line
                     for line in output.splitlines())
    passed = (exit_code == 0 and ready.get("old_candidate") is True and restored and not unexpected
              and "KOTLIN_INDEXED_COMPLETION_DELIVERY_RESULT failures=0" in markers)
    published = args.phase != "before-publication"
    passed = passed and ready.get("published") is published
    if published:
        wanted = {
            "after-publication": ["refused", "accepted"],
            "warm-cache": ["accepted", "accepted", "refused", "accepted"],
            "expired-cache": ["accepted", "accepted"],
        }[args.phase]
        passed = passed and ready.get("sealed") is True and verification == wanted and compiler_jobs == 2
    report = {"passed": passed, "engine_exit": exit_code, "phase": args.phase, "mode": args.mode,
              "old_candidate": ready.get("old_candidate"), "published": ready.get("published"),
              "sealed": ready.get("sealed"), "verification": verification, "compiler_jobs": compiler_jobs,
              "indexed_fixture_restored": restored, "witness": markers,
              "sha256": hashlib.sha256(log.read_bytes()).hexdigest()}
    (args.log_dir / "editor-completion-delivery.json").write_text(json.dumps(report, indent=2) + "\n")
    for marker in markers:
        print(marker)
    print(f"COMPLETION_DELIVERY mode={args.mode} phase={args.phase} published={ready.get('published')} "
          f"sealed={ready.get('sealed')} receipts={verification} compiles={compiler_jobs} passed={passed}")
    return not passed


if __name__ == "__main__":
    raise SystemExit(main())
