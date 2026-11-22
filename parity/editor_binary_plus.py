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


ATTACHMENT_RACES = ("archive-replaced", "binary-replaced", "manifest-replaced", "after-verification")
ATTACHMENT_RACE_HOST = r"""#!/usr/bin/env python3
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

status = subprocess.call([os.environ["GODOT_KOTLIN_BINARY_RACE_REAL_HOST"], *sys.argv[1:]])
case = os.environ["GODOT_KOTLIN_BINARY_NAME_CASE"]
after_receipt = case == "after-verification"
if after_receipt:
    ready = (sys.argv[1] == "--verify-inputs" and sys.argv[-1] != "--attachment-identities-only"
             and Path(sys.argv[5]).is_file())
else:
    ready = not sys.argv[1].startswith("--")
if ready and status == 0:
    answer = Path(sys.argv[3] if after_receipt else sys.argv[2])
    proof = Path(os.environ["GODOT_KOTLIN_BINARY_RACE_PROOF"])
    target = Path(os.environ["GODOT_KOTLIN_BINARY_RACE_TARGET"])
    published = answer.read_bytes() if answer.is_file() else b""
    if not proof.exists() and any(row.startswith(b"LIB" + bytes([9])) for row in published.splitlines()):
        old = target.read_bytes()
        replacement = target.with_suffix(".replacement")
        if target.suffix == ".json":
            manifest = json.loads(old)
            manifest["libraries"] = []
            replacement.write_text(json.dumps(manifest), encoding="utf-8")
        elif target.suffix == ".zip":
            with zipfile.ZipFile(target) as previous, zipfile.ZipFile(replacement, "w") as revised:
                for name in previous.namelist():
                    revised.writestr(name, b"\n" + previous.read(name))
        else:
            replacement.write_bytes(bytes([old[0] ^ 1]) + old[1:])
        replacement.replace(target)
        proof.write_text(json.dumps({"coordinate_published_before_mutation": True,
                                    "answer_sha256": hashlib.sha256(published).hexdigest(),
                                    "receipt_written_before_mutation": after_receipt,
                                    "before": hashlib.sha256(old).hexdigest(),
                                    "after": hashlib.sha256(target.read_bytes()).hexdigest()}))
raise SystemExit(status)
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log-dir", type=Path, default=probe.ROOT / "logs/development")
    parser.add_argument("--spelling", choices=SPELLINGS, default="plus")
    parser.add_argument("--baseline-host", type=Path)
    parser.add_argument("--baseline-build", type=Path)
    parser.add_argument("--case", action="append", choices=("baseline", "matching", "wrong-name", "wrong-setter", "ambiguous-entry", *ATTACHMENT_RACES))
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
        if args.spelling == "plus" or args.case:
            sessions.extend((race, False, args.baseline_host) for race in ATTACHMENT_RACES
                            if not args.case or race in args.case)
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
            case_binary = binary
            if case == "binary-replaced":
                case_binary = scratch / "race.klib"
                shutil.copyfile(binary, case_binary)
            manifest = scratch / (case + ".json")
            manifest.write_text(json.dumps({"version": 1, "libraries": [{"id": "plus", "klib": str(case_binary),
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
            race_proof = None
            source_hash = hashlib.sha256(archive.read_bytes()).hexdigest()
            if case in ATTACHMENT_RACES:
                race_proof = scratch / (case + ".proof")
                target = {"archive-replaced": archive, "after-verification": archive,
                          "binary-replaced": case_binary, "manifest-replaced": manifest}[case]
                wrapper = scratch / "attachment-race-host.py"
                wrapper.write_text(ATTACHMENT_RACE_HOST)
                wrapper.chmod(0o755)
                env.update(GODOT_KOTLIN_BINARY_RACE_REAL_HOST=env["GODOT_KOTLIN_COMPLETION_HOST"],
                           GODOT_KOTLIN_COMPLETION_HOST=str(wrapper),
                           GODOT_KOTLIN_BINARY_RACE_PROOF=str(race_proof),
                           GODOT_KOTLIN_BINARY_RACE_TARGET=str(target))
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
            race = {}
            if race_proof is not None:
                race = json.loads(race_proof.read_text()) if race_proof.is_file() else {}
                passed = passed and race.get("coordinate_published_before_mutation") is True and race["before"] != race["after"]
                if case == "after-verification":
                    passed = passed and race.get("receipt_written_before_mutation") is True
            if not passed:
                failures.append(case)
            records.append({"case": case, "passed": passed, "log": log.name, "witnesses": witnesses,
                            "klib_sha256": binary_hash, "sources_sha256": source_hash, "attachment_race": race,
                            "log_sha256": hashlib.sha256(log.read_bytes()).hexdigest()})
            print(f"BINARY_PLUS_BOUNDARY case={case} passed={passed}", flush=True)
        assert source.read_text() == source_text
    (args.log_dir / "editor-binary-plus.json").write_text(json.dumps({"headless": True, "passed": not failures,
        "spelling": args.spelling, "records": records, "failures": failures, "source_unchanged": True}, indent=2) + "\n")
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
