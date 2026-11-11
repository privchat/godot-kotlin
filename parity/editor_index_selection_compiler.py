#!/usr/bin/env python3
"""Real-compiler control for caret-seeded index selection, without the editor.

Needs a built binding (`dev.py build`): the host runs the pinned Kotlin compiler out of binding/build.
Builds a disposable project whose same-package closure exceeds the expanded file budget, asks K2 for the
declaration under the caret, and asks for a private and an absent name. `--baseline-host` adds a pre-change
copy of host.py, where the same jump must still come back empty.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOST = ROOT / "binding/compiler-tools/editor-completion/host.py"
PACKAGE = "p5234.budget"
CARET = "createP5260Subject"
HIDDEN = "p5295HiddenTarget"
ABSENT = "p5295AbsentTarget"


def utf16_range(text, needle):
    index = text.index(needle)
    units = lambda part: len(part.encode("utf-16-le", errors="surrogatepass")) // 2
    return units(text[:index]), units(text[:index + len(needle)])


def buffer_text(decoys):
    lines = ["package test.project", "import godot.scripting.GodotScript", f"import {PACKAGE}.*",
             "class DebugStore : GodotScript() {", "    fun inspect() {"]
    lines += [f"        budget{index:03d}()" for index in range(280)]
    lines += [f"        p5260PickNoise{index:03d}()" for index in range(decoys)]
    lines.append(f"        val subject = {CARET}()")
    lines.append(f"        {HIDDEN}()")
    lines.append(f"        {ABSENT}()")
    lines += ["        subject.p5260PickExact()", "    }", "}"]
    return "\n".join(lines)


def fixture(project, decoys):
    scripts = project / "scripts"
    scripts.mkdir(parents=True)
    for index in range(280):
        (scripts / f"Budget{index:03}.kt").write_text(f"package {PACKAGE}\nfun budget{index:03d}() = {index}\n")
    for index in range(decoys):
        (scripts / f"Decoy{index:03}.kt").write_text(f"package {PACKAGE}\nfun p5260PickNoise{index:03d}() = {index}\n")
    (scripts / "ZZIndexReceiver.kt").write_text(
        f"package {PACKAGE}\nfun {CARET}() = P5260Subject()\n"
        "class P5260Subject { fun p5260PickExact() = 260 }\n")
    # Sorts before the receiver, so the caret's declaration stays last in scan order.
    (scripts / "ZZHiddenRefusal.kt").write_text(f"package {PACKAGE}\nprivate fun {HIDDEN}() = 295\n")
    return scripts


def mirrored(host, scratch, label):
    # host.py derives ROOT from its own directory depth and reads the Kotlin pin from ROOT/binding.
    root = scratch / f"host-{label}"
    mirror = root / "binding/compiler-tools/editor-completion/host.py"
    mirror.parent.mkdir(parents=True)
    shutil.copyfile(host, mirror)
    shutil.copyfile(ROOT / "binding/build.gradle.kts", root / "binding/build.gradle.kts")
    return mirror


def run(host, project, scratch, text, symbol, label):
    directory = scratch / label
    directory.mkdir(parents=True)
    source = directory / "buffer.kt"
    source.write_text(text)
    answer = directory / "answer"
    start, end = utf16_range(text, symbol)
    env = dict(os.environ, GODOT_KOTLIN_COMPLETION_LARGE_INDEX="1",
               GODOT_KOTLIN_COMPLETION_LARGE_INDEX_MIB="12",
               GODOT_KOTLIN_COMPLETION_BUILD_DIR=str(ROOT / "binding/build"))
    env.pop("GODOT_KOTLIN_COMPLETION_LOOKUP", None)
    began = time.monotonic()
    process = subprocess.run([sys.executable, str(host), str(source), str(answer), str(project),
                              f"--lookup={start}:{end}", "res://scripts/debug_store.kt"],
                             capture_output=True, text=True, env=env, timeout=180)
    elapsed = time.monotonic() - began
    body = answer.read_text() if answer.exists() else ""
    rows = body.splitlines()
    print(f"[{label}] rc={process.returncode} elapsed={elapsed:.1f}s lookup={start}:{end} "
          f"answer_rows={len(rows)} bytes={len(body)}")
    for row_text in rows[:2]:
        print(f"[{label}]   {row_text[:160]}")
    if process.stderr.strip():
        print(f"[{label}]   stderr: {process.stderr.strip()[:300]}")
    return process.returncode, body


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", type=Path, default=HOST)
    parser.add_argument("--baseline-host", type=Path, help="pre-change host.py; the jump must still fail there")
    parser.add_argument("--decoys", type=int, default=800)
    args = parser.parse_args()

    failures = []

    def check(label, condition, detail=None):
        if not condition:
            failures.append(label + (f": {detail}" if detail is not None else ""))

    with tempfile.TemporaryDirectory(prefix="godot-kotlin-index-compiler-") as temp:
        # The host only scans canonical roots, and macOS temporary directories live behind /var.
        scratch = Path(temp).resolve()
        project = scratch / "project"
        scripts = fixture(project, args.decoys)
        text = buffer_text(args.decoys)
        named_calls = sum(1 for line in text.splitlines() if line.endswith("()"))
        print(f"fixture_files={len(list(scripts.iterdir()))} buffer_chars={len(text)} "
              f"named_calls={named_calls} decoys={args.decoys}")
        hosts = [("after", args.host.resolve())]
        if args.baseline_host:
            hosts.append(("before", args.baseline_host.resolve()))
        for label, host in hosts:
            mirror = mirrored(host, scratch, label)
            code, body = run(mirror, project, scratch, text, CARET, label)
            answered = any(CARET in row for row in body.splitlines())
            check(f"{label}/compiler_exit", code == 0, code)
            if label == "after":
                check("after/k2_answers_caret", answered, body[:160])
            else:
                check("before/k2_cannot_answer_caret", not answered and body == "", body[:160])
            for name, symbol in (("private", HIDDEN), ("absent", ABSENT)):
                code, body = run(mirror, project, scratch, text, symbol, f"{label}-{name}")
                check(f"{label}-{name}/compiler_exit", code == 0, code)
                check(f"{label}-{name}/refused", body == "", body[:160])

    for failure in failures:
        print("INDEX_SELECTION_COMPILER_FAILURE", failure)
    print(f"INDEX_SELECTION_COMPILER_RESULT hosts={len(hosts)} failures={len(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())