#!/usr/bin/env python3
"""Compile a Native attachment and navigate escaped names in real CodeEdit tabs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import editor_tooling as probe

SOURCE = '''package plus.probe
// 🎮 The KLIB source offsets after this comment use UTF-16 units.
fun String.`format+label`(value: Int) = this + value
val String.`item+count`: Int get() = length
data class `Plus+Model`(val text: String)
'''

SPELLINGS = {
    "plus": ("format+label", "item+count", "Plus+Model", "format-label"),
    "punctuation": ("format!", "item^count", "Check=Model", "formaT!"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log-dir", type=Path, default=probe.ROOT / "logs/development")
    parser.add_argument("--spelling", choices=SPELLINGS, default="plus")
    parser.add_argument("--baseline-host", type=Path)
    parser.add_argument("--baseline-build", type=Path)
    parser.add_argument("--case", action="append", choices=("baseline", "matching", "wrong-name", "wrong-setter", "ambiguous-entry"))
    args = parser.parse_args()
    args.log_dir.mkdir(parents=True, exist_ok=True)
    records = []
    failures = []
    method, property_name, class_name, wrong_name = SPELLINGS[args.spelling]
    source_text = SOURCE.replace("format+label", method).replace("item+count", property_name).replace("Plus+Model", class_name)
    if args.spelling == "punctuation":
        source_text = source_text.replace(
            "val String.`item^count`: Int get() = length",
            "var String.`item^count`: Int\n    get() = length\n    set(value) { check(value >= 0) }")
    elif args.case and "wrong-setter" in args.case:
        parser.error("wrong-setter requires --spelling punctuation")
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-plus-attachment-") as directory:
        scratch = Path(directory).resolve()
        source = scratch / "external/Plus.kt"
        source.parent.mkdir()
        source.write_text(source_text)
        compiler, env = probe.compiler_toolchain(os.environ)
        binary = scratch / "plus.klib"
        subprocess.run([compiler, "-produce", "library", "-module-name", "plus_probe",
                        f"-Xklib-relative-path-base={source.parent}", source, "-o", binary],
                       check=True, env=env, timeout=60)
        binary_hash = hashlib.sha256(binary.read_bytes()).hexdigest()
        app = scratch / "Godot.app"
        subprocess.run(["cp", "-cR", probe.ROOT / "tools/Godot.app", app], check=True)
        (scratch / "_sc_").touch()
        sessions = [("matching", True, None), ("wrong-name", False, None), ("ambiguous-entry", False, None)]
        if args.spelling == "punctuation":
            sessions.append(("wrong-setter", False, None))
        if args.baseline_host:
            sessions.insert(0, ("baseline", False, args.baseline_host.resolve()))
        for case, selected, host in sessions:
            if args.case and case not in args.case:
                continue
            archive = scratch / (case + ".zip")
            with zipfile.ZipFile(archive, "w") as bundle:
                content = source_text
                if case == "wrong-name":
                    content = content.replace(method, wrong_name)
                elif case == "wrong-setter":
                    content = content.replace("    set(value)", "    let(value)")
                bundle.writestr("attached/Plus.kt", content)
                if case == "ambiguous-entry":
                    bundle.writestr("attached/Plus.kt", content)
            manifest = scratch / (case + ".json")
            manifest.write_text(json.dumps({"version": 1, "libraries": [{"id": "plus", "klib": str(binary),
                "klib_sha256": binary_hash, "sources": str(archive),
                "sources_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(), "archive_prefix": "attached"}]}))
            project = scratch / (case + "-project")
            project.mkdir()
            probe.prepare_analysis_project(project)
            env = {key: value for key, value in os.environ.items() if not key.startswith("GODOT_KOTLIN_COMPLETION_")}
            env.update(GODOT_KOTLIN_EDITOR_PROBE="kbinarypluslookup",
                       GODOT_KOTLIN_BINARY_NAME_SPELLING=args.spelling,
                       GODOT_KOTLIN_BINARY_NAME_CASE=case,
                       GODOT_KOTLIN_BINARY_PLUS_EXPECT="selected" if selected else "refused",
                       GODOT_KOTLIN_COMPLETION_HOST=str(host or probe.ROOT / "binding/compiler-tools/editor-completion/host.py"),
                       GODOT_KOTLIN_COMPLETION_BUILD_DIR=str(args.baseline_build if case == "baseline" and args.baseline_build else probe.ROOT / "binding/build"),
                       GODOT_KOTLIN_COMPLETION_LIBRARY_ATTACHMENTS=str(manifest),
                       GODOT_KOTLIN_TEST_OPENER=str(scratch / "opener.log"))
            result = subprocess.run([app / "Contents/MacOS/Godot", "--headless", "--editor", "--path", project,
                                     "--log-file", scratch / (case + ".log")],
                                    env=env, capture_output=True, text=True, timeout=150)
            output = result.stdout + result.stderr
            log = args.log_dir / f"editor-binary-plus-{case}.log"
            log.write_text(output + f"\n[exit {result.returncode}]\n")
            witnesses = [line for line in output.splitlines() if line.startswith("KOTLIN_BINARY_PLUS symbol=")]
            unexpected = [line for line in output.splitlines() if "ERROR:" in line or "leaked at exit" in line
                          or "Leaked instance" in line or ("[godot-kotlin] save " in line and not line.endswith(" result=0"))]
            expected_witnesses = (5 if args.spelling == "punctuation" else 3) if selected else 1
            passed = (result.returncode == 0 and "KOTLIN_BINARY_PLUS_RESULT failures=0" in output
                      and len(witnesses) == expected_witnesses and not unexpected)
            if not passed:
                failures.append(case)
            records.append({"case": case, "passed": passed, "log": log.name, "witnesses": witnesses,
                            "klib_sha256": binary_hash, "sources_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
                            "log_sha256": hashlib.sha256(log.read_bytes()).hexdigest()})
            print(f"BINARY_PLUS_BOUNDARY case={case} passed={passed}", flush=True)
        assert source.read_text() == source_text
    (args.log_dir / "editor-binary-plus.json").write_text(json.dumps({"headless": True, "passed": not failures,
        "spelling": args.spelling, "records": records, "failures": failures, "source_unchanged": True}, indent=2) + "\n")
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
