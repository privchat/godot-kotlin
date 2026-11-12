#!/usr/bin/env python3
"""Real-compiler control for caret-seeded index selection, without the editor.

Needs a built binding (`dev.py build`): the host runs the pinned Kotlin compiler out of binding/build.
Builds a disposable project whose same-package closure exceeds the expanded file budget, asks K2 for the
declaration under the caret, and asks for a private and an absent name. Then rebuilds the review's overload
set on both sides of the file and byte budgets, and once more with the Int overload's type parameter list
wrapped onto its own line. `--baseline-host` adds the pre-fix host, where the same over-budget jump must
still land on the wrong Any overload.
"""

import argparse
import os
import re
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


def overload_fixture(project, count, padding=0):
    """The review's overload set: an applicable Any, unrelated class overloads, the exact Int last."""
    scripts = project / "scripts"
    scripts.mkdir(parents=True)
    suffix = "/*" + " " * padding + "*/\n" if padding else ""

    def candidate(name, declaration):
        (scripts / name).write_text(declaration + suffix)

    candidate("BAny.kt", f"package {PACKAGE}\nfun reviewPick(x: Any) = 1\n")
    for index in range(count - 2):
        candidate(f"C{index:03}.kt", f"package {PACKAGE}\nclass Input{index}\n"
                                   f"fun reviewPick(x: Input{index}) = {index}\n")
    candidate("ZExact.kt", f"package {PACKAGE}\nfun reviewPick(x: Int) = 2\n")
    return scripts


def overload_buffer():
    return f"package {PACKAGE}\nfun inspect() {{\nreviewPick(1)\n}}\n"


def multiline_fixture(project, count):
    """The review's wrapped type parameter list: `fun <T>` alone on a line before the Int overload."""
    scripts = project / "scripts"
    scripts.mkdir(parents=True)
    (scripts / "AAny.kt").write_text(f"package {PACKAGE}\nfun <T> reviewPick(x: Any, y: T) = 1\n")
    for index in range(count - 2):
        (scripts / f"C{index:03}.kt").write_text(f"package {PACKAGE}\nclass Input{index}\n"
                                                f"fun reviewPick(x: Input{index}, y: String) = {index}\n")
    (scripts / "ZExact.kt").write_text(f"package {PACKAGE}\nfun <T>\nreviewPick(x: Int, y: T) = 2\n")
    return scripts


def multiline_buffer():
    return f'package {PACKAGE}\nfun inspect() {{\nreviewPick(1, "text")\n}}\n'


def annotated_fixture(project, count, wrap=True):
    """The review's annotated type parameter list, which supplies the annotation's name to a regex head."""
    scripts = project / "scripts"
    scripts.mkdir(parents=True)
    (scripts / "AAny.kt").write_text(f"package {PACKAGE}\nfun <T> reviewPick(x: Any, y: T) = 1\n")
    for index in range(count - 2):
        (scripts / f"C{index:03}.kt").write_text(f"package {PACKAGE}\nclass Input{index}\n"
                                                f"fun reviewPick(x: Input{index}, y: String) = {index}\n")
    head = 'fun <@ReviewMark("x") T>' + ("\n" if wrap else " ")
    (scripts / "ZExact.kt").write_text(
        f"package {PACKAGE}\n@Target(AnnotationTarget.TYPE_PARAMETER)\n"
        f"annotation class ReviewMark(val label: String)\n{head}reviewPick(x: Int, y: T) = 2\n")
    return scripts


def coordinates(body, symbol):
    """The declaration coordinates K2 actually answered, resolved through the snapshot file table."""
    locations = re.findall(rf"^1 {symbol} (\S+) (\d+)$", body, re.M)
    files = {row.split("\t")[1]: row.split("\t")[-1] for row in body.splitlines() if row.startswith("FILE\t")}
    return [(files.get(path), int(line)) for path, line in locations]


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
    parser.add_argument("--baseline-host", type=Path,
                        help="pre-fix host.py (45668c20); the over-budget overload jump must still mis-resolve there")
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
        exact = [("res://scripts/ZExact.kt", 2)]
        wrong = [("res://scripts/BAny.kt", 2)]
        tiers = (("file", (768, 769), lambda directory, count: overload_fixture(directory, count),
                  overload_buffer(), exact, wrong),
                 ("byte", (7, 8), lambda directory, count: overload_fixture(directory, count, 1_600_000),
                  overload_buffer(), exact, wrong),
                 ("multiline", (2, 769), multiline_fixture, multiline_buffer(),
                  [("res://scripts/ZExact.kt", 3)], [("res://scripts/AAny.kt", 2)]),
                 ("annotated", (2, 769), annotated_fixture, multiline_buffer(),
                  [("res://scripts/ZExact.kt", 5)], [("res://scripts/AAny.kt", 2)]),
                 ("annotated-single", (2, 769),
                  lambda directory, count: annotated_fixture(directory, count, wrap=False), multiline_buffer(),
                  [("res://scripts/ZExact.kt", 4)], [("res://scripts/AAny.kt", 2)]))
        overloads = {}
        for tier, counts, build, buffer, tier_exact, tier_wrong in tiers:
            for count in counts:
                directory = scratch / f"overload-{tier}-{count}"
                files = build(directory, count)
                overloads[tier, count] = (directory, count == counts[0], len(list(files.iterdir())),
                                          buffer, tier_exact, tier_wrong)
        for label, host in hosts:
            mirror = mirrored(host, scratch, label)
            code, body = run(mirror, project, scratch, text, CARET, label)
            answered = any(CARET in row for row in body.splitlines())
            check(f"{label}/compiler_exit", code == 0, code)
            # Both hosts seed the caret, so a provable over-budget closure answers on either.
            check(f"{label}/k2_answers_provable_closure", answered, body[:160])
            for name, symbol in (("private", HIDDEN), ("absent", ABSENT)):
                code, body = run(mirror, project, scratch, text, symbol, f"{label}-{name}")
                check(f"{label}-{name}/compiler_exit", code == 0, code)
                check(f"{label}-{name}/refused", body == "", body[:160])
            for (tier, count), (overload, within, files, buffer, exact, wrong) in overloads.items():
                case = f"{label}-{tier}-{count}"
                code, body = run(mirror, overload, scratch, buffer, "reviewPick", case)
                actual = coordinates(body, "reviewPick")
                check(f"{case}/compiler_exit", code == 0, code)
                print(f"[{case}] candidates={files} coordinates={actual}")
                if within:
                    check(f"{case}/exact_overload", actual == exact, actual)
                elif label == "after":
                    check(f"{case}/refused_not_mis_jumped", actual == [] and body == "", actual or body[:160])
                else:
                    check(f"{case}/reproduces_mis_jump", actual == wrong, actual)

    for failure in failures:
        print("INDEX_SELECTION_COMPILER_FAILURE", failure)
    print(f"INDEX_SELECTION_COMPILER_RESULT hosts={len(hosts)} failures={len(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())