#!/usr/bin/env python3
"""Exercise the real editor's unsaved Kotlin tab count and combined buffer size limits."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import editor_overload_jump as probe

LIBRARY = probe.ROOT / "test-project/addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib"

TEXT_TAB_CASES = ("overlay-unpaired", "overlay-text-before-dirty")
CASES = ("overlay-count-within", "overlay-count-over", "overlay-size-within", "overlay-size-over",
         "overlay-marker", *TEXT_TAB_CASES)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log-dir", type=Path, default=probe.ROOT / "logs/development")
    parser.add_argument("--case", action="append", choices=CASES)
    args = parser.parse_args()
    args.log_dir.mkdir(parents=True, exist_ok=True)
    failures = []
    reports = []
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-overlay-bounds-") as directory:
        scratch = Path(directory).resolve()
        app = scratch / "Godot.app"
        subprocess.run(["cp", "-cR", probe.ENGINE.parents[2], app], check=True)
        (scratch / "_sc_").touch()
        engine = app / "Contents/MacOS/Godot"
        for case in args.case or CASES:
            expected = (probe.tab(probe.OVERLAY, probe.OVERLAY_DECLARATION, probe.OVERLAY_LINE)
                        if case.endswith("within") or case in TEXT_TAB_CASES else probe.REFUSED)
            before = {}
            def capture_sources(project):
                if case in TEXT_TAB_CASES:
                    (project / "overlay-pairing.json").write_text("{}\n")
                for source in (project / "scripts").glob("*.kt"):
                    before[source] = hashlib.sha256(source.read_bytes()).hexdigest()
                return 0
            output = probe.launch(scratch, engine, case, capture_sources, "", [case],
                                  probe.HOST, {case: expected}, False, failures, max_fps=60)
            unchanged = all(path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == digest
                            for path, digest in before.items())
            if not unchanged:
                failures.append(f"{case}: editor changed Kotlin files on disk")
            log = args.log_dir / f"editor-{case}.log"
            log.write_text(output)
            print(f"OVERLAY_BOUNDARY_CASE case={case} failures={len(failures)}", flush=True)
            reports.append({"case": case, "expected": expected, "disk_sources_unchanged": unchanged, "log": log.name,
                            "sha256": hashlib.sha256(output.encode()).hexdigest(),
                            "witness": [line for line in output.splitlines() if line.startswith("KOTLIN_OVERLAY_BOUNDARY ")]})
    evidence = {"cases": reports, "failures": failures, "passed": not failures,
                "headless": True,
                "source_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=probe.ROOT, text=True).strip(),
                "engine_version": subprocess.check_output([probe.ENGINE, "--version"], text=True).strip(),
                "library_sha256": hashlib.sha256(LIBRARY.read_bytes()).hexdigest()}
    (args.log_dir / "editor-overlay-bounds.json").write_text(json.dumps(evidence, indent=2) + "\n")
    for failure in failures:
        print("OVERLAY_BOUNDARY_FAILURE", failure)
    print(f"OVERLAY_BOUNDARY_RESULT cases={len(reports)} failures={len(failures)}")
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
