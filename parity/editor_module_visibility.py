#!/usr/bin/env python3
"""Check Native KLIB public/internal visibility through compilation and actual CodeEdit navigation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import zipfile

import editor_tooling as probe

SOURCE = '''package module.visibility
// 🎮 Source coordinates follow a supplementary UTF-16 character.
fun publicFunction(value: Int): Int = value
internal fun internalFunction(value: Int): Int = value
val publicValue: Int get() = 17
internal val internalValue: Int get() = 23
class PublicModel(val value: Int)
internal class InternalModel(val value: Int)
class ConstructorHidden internal constructor(val value: Int)
fun modulePick(value: Any): String = "public"
internal fun modulePick(value: Int): String = "internal"
'''
CASES = (
    ("function-public", "publicFunction", "Pick(7)", True),
    ("function-internal", "internalFunction", "Pick(7)", False),
    ("property-public", "publicValue", "Pick", True),
    ("property-internal", "internalValue", "Pick", False),
    ("property-shadowed", "publicValue", "run { val Pick = 29; Pick }", True),
    ("constructor-public", "PublicModel", "Pick(7)", True),
    ("constructor-internal", "InternalModel", "Pick(7)", False),
    ("constructor-hidden", "ConstructorHidden", "Pick(7)", False),
    ("overload-visible", "modulePick", "Pick(7)", True),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log-dir", type=Path, default=probe.ROOT / "logs/development")
    args = parser.parse_args()
    args.log_dir.mkdir(parents=True, exist_ok=True)
    controls, failures = [], []
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-module-visibility-") as directory:
        scratch = Path(directory).resolve()
        source = scratch / "external/Visibility.kt"
        source.parent.mkdir()
        source.write_text(SOURCE)
        compiler, env = probe.compiler_toolchain(os.environ)
        binary = scratch / "visibility.klib"
        subprocess.run([compiler, "-produce", "library", "-module-name", "visibility_library",
                        f"-Xklib-relative-path-base={source.parent}", source, "-o", binary],
                       check=True, env=env, timeout=60)
        for case, symbol, expression, public in CASES:
            consumer = scratch / "Consumer.kt"
            consumer.write_text(f"package consumer\nimport module.visibility.{symbol} as Pick\nfun inspect() = {expression}\n")
            result = subprocess.run([compiler, "-produce", "library", "-module-name", "separate_consumer",
                                     "-library", binary, consumer, "-o", scratch / "consumer"],
                                    capture_output=True, text=True, env=env, timeout=60)
            diagnostic = result.stdout + result.stderr
            log = args.log_dir / f"module-visibility-compiler-{case}.log"
            log.write_text(diagnostic + f"\n[exit {result.returncode}]\n")
            passed = result.returncode == 0 if public else result.returncode != 0 and "internal" in diagnostic.lower()
            if not passed:
                failures.append("compiler/" + case)
            controls.append({"case": case, "passed": passed, "exit": result.returncode,
                             "expected_compiles": public, "expected_attachment": public and case != "property-shadowed", "symbol": symbol, "expression": expression, "log": log.name,
                             "sha256": hashlib.sha256(log.read_bytes()).hexdigest()})
        archive = scratch / "visibility-sources.zip"
        with zipfile.ZipFile(archive, "w") as bundle:
            bundle.write(source, "attached/Visibility.kt")
        binary_hash = hashlib.sha256(binary.read_bytes()).hexdigest()
        archive_hash = hashlib.sha256(archive.read_bytes()).hexdigest()
        manifest = scratch / "attachments.json"
        manifest.write_text(json.dumps({"version": 1, "libraries": [{"id": "visibility", "klib": str(binary),
            "klib_sha256": binary_hash, "sources": str(archive), "sources_sha256": archive_hash,
            "archive_prefix": "attached"}]}))
        app = scratch / "Godot.app"
        subprocess.run(["cp", "-cR", probe.ROOT / "tools/Godot.app", app], check=True)
        (scratch / "_sc_").touch()
        project = scratch / "project"
        project.mkdir()
        probe.prepare_analysis_project(project)
        request_log = scratch / "host-requests.jsonl"
        real_host = probe.ROOT / "binding/compiler-tools/editor-completion/host.py"
        wrapper = scratch / "host.py"
        wrapper.write_text("#!/usr/bin/env python3\nimport sys, subprocess, json\nfrom pathlib import Path\n"
            + f"real_host = {str(real_host)!r}\nrequest_log = {str(request_log)!r}\n"
            + "if sys.argv[1] == '--verify-inputs':\n"
            + "    raise SystemExit(subprocess.call([sys.executable, real_host, *sys.argv[1:]]))\n"
            + "source = Path(sys.argv[1]).read_text()\n"
            + "result = subprocess.run([sys.executable, real_host, *sys.argv[1:]])\n"
            + "answer = Path(sys.argv[2])\n"
            + "record = {'source': source, 'answer': answer.read_text() if answer.is_file() else '', 'exit': result.returncode}\n"
            + "with Path(request_log).open('a') as log: log.write(json.dumps(record) + chr(10))\n"
            + "raise SystemExit(result.returncode)\n")
        wrapper.chmod(0o755)
        env = {key: value for key, value in os.environ.items() if not key.startswith("GODOT_KOTLIN_COMPLETION_")}
        if env.get("GITHUB_ACTIONS") == "true":
            env["GODOT_KOTLIN_COMPLETION_SLOW_HOST"] = "authored"
        env.update(GODOT_KOTLIN_EDITOR_PROBE="kmodulevisibility",
                   GODOT_KOTLIN_COMPLETION_HOST=str(wrapper),
                   GODOT_KOTLIN_COMPLETION_BUILD_DIR=str(probe.ROOT / "binding/build"),
                   GODOT_KOTLIN_COMPLETION_LIBRARY_ATTACHMENTS=str(manifest),
                   GODOT_KOTLIN_TEST_OPENER=str(scratch / "opener.log"))
        result = subprocess.run([app / "Contents/MacOS/Godot", "--headless", "--editor", "--path", project,
                                 "--log-file", scratch / "editor.log"],
                                env=env, capture_output=True, text=True, timeout=480 if env.get("GITHUB_ACTIONS") == "true" else 240)
        output = result.stdout + result.stderr
        log = args.log_dir / "editor-module-visibility.log"
        log.write_text(output + f"\n[exit {result.returncode}]\n")
        witnesses = [line for line in output.splitlines() if line.startswith("KOTLIN_MODULE_VISIBILITY case=")]
        unexpected = [line for line in output.splitlines() if "ERROR:" in line or "leaked at exit" in line
                      or "Leaked instance" in line or ("[godot-kotlin] save " in line and not line.endswith(" result=0"))]
        if result.returncode != 0 or "KOTLIN_MODULE_VISIBILITY_RESULT failures=0" not in output or len(witnesses) != len(CASES) or unexpected:
            failures.append("editor")
        requests = [json.loads(row) for row in request_log.read_text().splitlines()] if request_log.is_file() else []
        for case, symbol, expression, public in CASES:
            expected = f"package test.project\nimport module.visibility.{symbol} as Pick\nfun inspect() = {expression}\n"
            matches = [request for request in requests if request["source"] == expected]
            attached = public and case != "property-shadowed"
            if len(matches) != 1 or matches[0]["exit"] != 0 or ("\nLIB\t" in matches[0]["answer"]) != attached:
                failures.append("host/" + case)
            elif not public and matches[0]["answer"]:
                failures.append("host-visibility/" + case)
        request_evidence = args.log_dir / "module-visibility-host-requests.jsonl"
        request_evidence.write_text("".join(json.dumps(row) + "\n" for row in requests))
        assert source.read_text() == SOURCE
    evidence = {"headless": True, "passed": not failures, "compiler_controls": controls,
        "engine_version": subprocess.check_output([probe.ROOT / "tools/Godot.app/Contents/MacOS/Godot", "--version"], text=True).strip(),
        "failures": failures, "witnesses": witnesses, "klib_sha256": binary_hash, "sources_sha256": archive_hash,
        "source_unchanged": True, "host_requests": requests, "editor_log_sha256": hashlib.sha256(log.read_bytes()).hexdigest(),
        "native_library_sha256": hashlib.sha256((probe.ROOT / "test-project/addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib").read_bytes()).hexdigest(),
        "compiler_plugin_sha256": hashlib.sha256((probe.ROOT / "binding/build/compiler-tools/godot-editor-completion.jar").read_bytes()).hexdigest()}
    (args.log_dir / "editor-module-visibility.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print(f"MODULE_VISIBILITY_RESULT cases={len(CASES)} failures={len(failures)}")
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
