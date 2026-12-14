"""Check Native's noncapturing job rule with the actual debugger plugin and binding."""
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

from editor_tooling import ROOT, compiler_toolchain

PRELUDE = """@file:OptIn(kotlin.native.concurrent.ObsoleteWorkersApi::class)
package worker.probe
import kotlin.native.concurrent.*

fun launch(worker: Worker, outer: Int): Future<Int> {
"""
HOOK = ('if (godot.binding.ScriptBreaks.on) godot.binding.ScriptBreaks.line('
        'LINE, "res://scripts/job.kt", arrayOf<Any?>("outer", outer, "input", input)); ')


def verify_ir(text, arg):
    # The producer still reads outer, and both original line hooks keep the
    # argument. Only the second hook can see the job's initialized local.
    if not (text.count("ScriptBreaks.line|") == 2 and text.count("GET_VAR 'outer:") == 1
            and text.count(f'value="{arg}"') == 2 and text.count('value="local"') == 1
            and 'value="outer"' not in text and "godotFrameToken" not in text):
        raise RuntimeError("Native worker snapshot lost local values or captured its caller")


def check(logs):
    compiler, env = compiler_toolchain(os.environ)
    build = ROOT / "binding/build"
    main = build / "classes/kotlin/macosArm64/main"
    binding = main / "klib/godot-kotlin-binding"
    plugin = build / "compiler-tools/godot-continuation-debug.jar"
    interop = main / "cinterop/godot-kotlin-binding-cinterop-godot"
    logs.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as scratch:
        file = Path(scratch) / "godotScriptSources/job.kt"
        file.parent.mkdir()
        for name, start, end, result, valid in (
            ("trailing", "execute(TransferMode.SAFE, { outer }) { input ->", "}", "local", True),
            ("named", "execute(job = { input ->", "}, producer = { outer }, mode = TransferMode.SAFE)", "local", True),
            ("implicit", "execute(TransferMode.SAFE, { outer }) {", "}", "local", True),
            ("captured", "execute(TransferMode.SAFE, { outer }) { input ->", "}", "local + outer", False),
        ):
            hook = HOOK.replace("input", "it") if name == "implicit" else HOOK
            arg = "it" if name == "implicit" else "input"
            second = hook.replace(")); ", ', "local", local)); ')
            source = (PRELUDE + "    return worker." + start + "\n"
                      + "        " + hook + "val local = " + arg + " + 1\n"
                      + "        " + second + result + "\n    " + end + "\n}\n")
            file.write_text("\n".join(line.replace("LINE", str(i)) for i, line in enumerate(source.splitlines(), 1)) + "\n")
            (logs / (name + ".kt")).write_bytes(file.read_bytes())
            command = [compiler, "-produce", "library", "-library", binding, "-library", interop,
                       f"-friend-modules={binding}", f"-Xplugin={plugin}", file, "-o", Path(scratch) / name]
            proc = subprocess.run(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, timeout=120)
            (logs / (name + ".log")).write_text(" ".join(map(str, command)) + "\n" + proc.stdout + f"\nEXIT={proc.returncode}\n")
            if valid:
                passed = proc.returncode == 0 and (Path(scratch) / (name + ".klib")).is_file()
            else:
                passed = (proc.returncode != 0 and "Worker.execute must take an unbound" in proc.stdout
                          and ": outer" in proc.stdout and "godotFrameToken" not in proc.stdout)
            if not passed:
                raise RuntimeError(name + ": " + proc.stdout[:1000])
            if valid:
                dump = subprocess.run([compiler.with_name("klib"), "dump-ir", Path(scratch) / (name + ".klib")],
                                      env=env, text=True, stdout=subprocess.PIPE, check=True, timeout=60)
                (logs / (name + ".ir")).write_text(dump.stdout)
                verify_ir(dump.stdout, arg)
            print(name, proc.returncode, "as expected")


def replay(archive):
    with ZipFile(archive) as z:
        def read(path):
            return z.read(path).decode()

        for name in ("trailing", "implicit", "named"):
            verify_ir(read(f"compiler/{name}.ir"), "it" if name == "implicit" else "input")
            if not read(f"compiler/{name}.log").rstrip().endswith("EXIT=0"):
                raise RuntimeError(name)
        control = read("compiler/unfiltered.log")
        if not ("Worker.execute must take an unbound" in control and control.count(": outer") == 2
                and "-Xplugin=" not in control and control.rstrip().endswith("EXIT=1")):
            raise RuntimeError("missing unfiltered control")
        refusal = read("compiler/captured.log")
        if not ("Worker.execute must take an unbound" in refusal and ": outer" in refusal
                and "godotFrameToken" not in refusal and refusal.rstrip().endswith("EXIT=1")):
            raise RuntimeError("author capture")
        generated = read("compiler/generated.kt")
        if 'worker.execute(TransferMode.SAFE, { Pair(offer, next) }) { pair ->' not in generated or not all(
                f'ScriptBreaks.line({line}, "res://scripts/kotlin_xr_rate_map.kt", '
                'arrayOf<Any?>("reader", `reader`, "worker", `worker`, "pair", `pair`))' in generated
                for line in (66, 67)):
            raise RuntimeError("missing original pre-IR regression input")
        workflow = read("debugger/workflow.log")
        sessions = re.findall(r"game_exit=0 receiver_exit=0 stops=\[([0-9, ]+)\] log=\S+/([^/ ]+\.log)", workflow)
        if len(sessions) != 6 or len({file for _, file in sessions}) != 6:
            raise RuntimeError("remote sessions")
        stops = 0
        for expected, file in sessions:
            raw = read("debugger/" + file)
            lines = re.findall(r'^AUTHORED_CONDITIONS_REMOTE_STOP \[\["[^"]+",(\d+),', raw, re.M)
            if lines != expected.split(", ") or "AUTHORED_CONDITIONS_REMOTE_DONE " not in raw:
                raise RuntimeError(file)
            stops += len(lines)
        editor = read("debugger/editor-headless-breakpoints.log")
        if not ("HEADLESS_BREAKPOINT_RESULT failures=0" in editor and "4.8.stable.official.6b1d9928d" in editor
                and re.findall(r"HEADLESS_BREAKPOINT_PLAY index=\d+ stops=(\d+).*active=false frames_after=\[\]", editor)
                == ["2", "1", "0"] and "debugger-break: passed" in workflow
                and "verify-debugger-lazy: passed" in workflow and "verify-debugger-try-continuations: passed" in workflow):
            raise RuntimeError("debugger regressions")
        print(f"Verified 3 job IR dumps, unfiltered control, 1 author refusal, {stops} remote stops and 3 editor sessions")


if __name__ == "__main__":
    target = Path(sys.argv[1])
    if target.suffix == ".zip":
        replay(target)
    else:
        check(target)
