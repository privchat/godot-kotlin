#!/usr/bin/env python3
"""P5-330 negative control: remove the coverage and prove BOTH languages fail for that cause.

Mutation: FileioStore.kotlin_binary stops comparing the 64-bit value it read and compares that value plus one
(C# source, Kotlin binding source and the deployed mirror). `v64` is a parameter handed IN by the shared driver from
GDScript's own reference file, so the mutation touches no engine state, cannot cascade into the driver's own witness,
and cannot fail to compile (`+ 1` on a Long/long is legal in both languages, and 9000000000000000000 + 1 stays inside
the signed 64-bit range). It cannot be absorbed by a tolerance either: the cell compares integers with `==`. The
driver gates `v64=true` inside the nine-field binary string, so the run must print exactly one FIO_FAIL naming it,
still print every FIO line, and exit 1 — not crash, not trip an early-exit guard.

This is the cell that measures the widest integer the two languages marshal differently (Kotlin answers Long from a
ptrcall int64 slot; C# casts the generated `ulong Get64()` to `long`), so mutating it proves the comparison is really
executed and really gates the verdict.

Afterwards every source is restored byte-for-byte and both sides are rebuilt: the C# assembly digest must return to
the green one and both scene logs must be byte-identical to green.

This driver asks for NO engine refusal, so dev.py's `expected_errors` has no entry for it and any diagnostic at all
fails the scene. Both the green and the negative runs must therefore print ZERO engine error lines on both sides,
and RELEASE_ERROR_LINES is 0 — a measured fact here, not a debug-gating inference.

"Every other cell unchanged" is asserted as an ONLY-ADDITION comparison, not as a filtered equality: the mutation's
whole point is to add one FIO_FAIL line, so filtering that line out before comparing would also hide a second,
unintended one.

Run from the repo root AFTER parity/csharp_reference.py has produced its green report. Archives are written by the
caller; this script only prints its verdicts and writes logs/qoder-parity/p5330-negative.json.
"""
import ast
import hashlib
import inspect
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "parity"))
os.environ.setdefault("JAVA_HOME", "/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home")
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"

import csharp_reference as H  # noqa: E402
import dev  # noqa: E402

ARCH = ROOT / "logs" / "qoder-parity"
SCENE = "fileio_probe"
KLOG = "fileio-probe"
PREFIX = "FIO_"
CS_SRC = ROOT / "parity" / "csharp-reference" / "scripts" / "FileioStore.cs"
KT_SRC = ROOT / "binding" / "src" / "scripts" / "kotlin" / "fileio_store.kt"
KT_MIRROR = ROOT / "test-project" / "scripts" / "fileio_store.kt"

CS_GREEN = '+ " v64=" + KFormat.B(d == v64)'
CS_NEG = '+ " v64=" + KFormat.B(d == v64 + 1)'
KT_GREEN = '" v64=" + (d == v64) +'
KT_NEG = '" v64=" + (d == v64 + 1) +'

# Every line the green driver prints, in order. The negative must still print all of them.
GREEN_LINES = [
    "FIO_BEGIN", "FIO_TEXT", "FIO_BINARY", "FIO_CSV", "FIO_VAR", "FIO_HASH", "FIO_MISSING", "FIO_DIR",
    "FIO_MUTATE", "FIO_SAVE", "FIO_META", "FIO_CACHE", "FIO_CAST", "FIO_RESULT",
]
TARGET_FAIL = "the language's binary file channel disagrees with the engine's own answer"
MUTATED_LINE = ("FIO_BINARY v8=true v16=true v32=true v64=false dbl=true be=true seek=true "
                "eof_seek=true eof_read=true")
ERROR_PREFIXES = ("ERROR:", "SCRIPT ERROR:", "USER ERROR:")
LEDGER_KEYS = ("instances_alive", "boundary", "err_invalid_argument", "owned_live", "script_refs_held",
               "conn_live", "conn_handout_live", "cb_held_live", "pending_release")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def prefixed(text):
    return [l for l in text.splitlines() if l.startswith(PREFIX)]


def engine_errors(text):
    return [l for l in text.splitlines() if l.startswith(ERROR_PREFIXES)]


def pinned_patterns():
    """expected_errors is a local inside validate_scene_output; read the literal so dev.py stays its only owner."""
    tree = ast.parse(inspect.getsource(dev.validate_scene_output))
    node = next(n for n in ast.walk(tree) if isinstance(n, ast.Assign)
                and any(getattr(t, "id", None) == "expected_errors" for t in n.targets))
    return ast.literal_eval(node.value).get(SCENE, [])


def build_cs(project, env, log):
    code, out, secs = H.run([str(H.DOTNET), "build", str(project / "CSharpReference.csproj"), "-c", "Debug"],
                            log, cwd=project, env=env)
    assembly = project / ".godot" / "mono" / "temp" / "bin" / "Debug" / "CSharpReference.dll"
    return {"exit": code, "seconds": secs, "warnings": len(re.findall(r": warning ", out)),
            "errors": len(re.findall(r": error ", out)),
            "assembly_sha256": sha(assembly) if assembly.exists() else None}


def run_cs(binary, project, env, log):
    return H.run([str(binary), "--headless", "--path", str(project), "--quit-after", "600",
                  f"res://scene/{SCENE}.tscn"], log, env=env, timeout=300)


def build_kt(log):
    """dev.build prints the deployed hash to stdout; capture it instead of guessing."""
    started = time.time()
    proc = subprocess.run([sys.executable, "-u", "-c", "import dev; dev.build()"], cwd=ROOT,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                          env=os.environ.copy(), timeout=1800)
    log.write_text(proc.stdout + f"\n[exit {proc.returncode}]\n")
    match = re.search(r"Build and deployment verified: (\S+)", proc.stdout)
    return proc.returncode, (match.group(1) if match else None), round(time.time() - started, 1)


def run_kt():
    try:
        dev.run_scene(SCENE, KLOG, expected=f"{PREFIX}RESULT failures=0", quit_after=600)
        return None
    except Exception as exc:
        return str(exc)


def ledger(text):
    line = next((l for l in text.splitlines() if l.startswith("[godot-kotlin] script counters:")), "")
    out = {}
    for key in LEDGER_KEYS:
        m = re.search(rf"\b{key}=(\d+)", line)
        out[key] = int(m.group(1)) if m else None
    return out


def line_with(lines, head):
    return next((l for l in lines if l.startswith(head)), None)


def other_cells(lines):
    """Drop only the mutated cell and the verdict. The intended FIO_FAIL line stays IN, so the comparison has to
    account for it by name instead of filtering it away — filtering it would also hide a second, unintended fail."""
    return [l for l in lines if not l.startswith(("FIO_BINARY ", "FIO_RESULT "))]


def only_addition(neg, green, fail):
    """Every green cell is still present, and the one named fail line is the ONLY thing the mutation added."""
    return fail is not None and [l for l in neg if l not in green] == [fail] and not [l for l in green if l not in neg]


def archived_build(name):
    """Read a build archive the caller already wrote, instead of re-running the build and overwriting evidence."""
    text = (ARCH / name).read_text()
    rc = re.search(r"BUILD_RC=(\d+)", text)
    digest = re.search(r"Build and deployment verified: (\S+)", text)
    return (int(rc.group(1)) if rc else None), (digest.group(1) if digest else None)


def main():
    checks = {}
    facts = {}
    green_report = json.loads((H.LOGS / "csharp-reference.json").read_text())
    # The --import steps carry no assembly digest, so pick the build step by name instead of indexing steps[-1].
    build_step = next(s for s in green_report["steps"] if s["step"].startswith("dotnet build"))
    green_assembly = build_step["assembly_sha256"]
    green_cs_log = (H.LOGS / f"csharp-reference-{SCENE}.log").read_bytes()
    green_kt_log = (H.LOGS / f"{KLOG}.log").read_bytes()
    green_cs_probe = next(p for p in green_report["probes"] if p["scene"] == SCENE)
    facts["green_assembly_sha256"] = green_assembly
    facts["green_cs_scene_bytes"] = len(green_cs_log)
    facts["green_kt_scene_bytes"] = len(green_kt_log)
    green_cs_text = green_cs_log.decode()
    green_kt_text = green_kt_log.decode()
    green_cs_errors = engine_errors(green_cs_text)
    green_kt_errors = engine_errors(green_kt_text)
    green_kt_ledger = ledger(green_kt_text)
    facts["green_cs_engine_errors"] = green_cs_errors
    facts["green_kt_engine_errors"] = green_kt_errors
    facts["green_kt_ledger"] = green_kt_ledger
    facts["green_cs_same_lines"] = green_cs_probe["same_lines"]
    facts["green_cs_only_lines"] = green_cs_probe["csharp_only_lines"]
    facts["green_kt_only_lines"] = green_cs_probe["kotlin_only_lines"]
    facts["release_error_lines"] = dev.RELEASE_ERROR_LINES[SCENE]
    facts["pinned_patterns"] = pinned_patterns()
    facts["shared_line_count"] = len(green_cs_probe["same_lines"])
    facts["green_probe_count"] = len(green_report["probes"])
    facts["green_total_same"] = sum(len(p["same_lines"]) for p in green_report["probes"])
    checks["green_both_passed"] = green_cs_probe["csharp_passed"] and green_cs_probe["kotlin_passed"]
    checks["green_fourteen_shared_lines"] = len(green_cs_probe["same_lines"]) == 14
    checks["green_no_language_only_lines"] = (not green_cs_probe["csharp_only_lines"]
                                              and not green_cs_probe["kotlin_only_lines"])
    checks["green_cs_zero_engine_errors"] = green_cs_errors == []
    checks["green_kt_zero_engine_errors"] = green_kt_errors == []
    checks["green_release_count_zero"] = dev.RELEASE_ERROR_LINES[SCENE] == 0
    checks["green_no_refusal_whitelist"] = pinned_patterns() == []
    checks["green_kt_ledger_clean"] = all(green_kt_ledger[k] == 0 for k in LEDGER_KEYS)
    checks["green_all_lines_printed"] = all(any(l.startswith(t) for l in prefixed(green_kt_text)) for t in GREEN_LINES)
    checks["green_binary_all_true"] = line_with(prefixed(green_kt_text), "FIO_BINARY ") == (
        "FIO_BINARY v8=true v16=true v32=true v64=true dbl=true be=true seek=true eof_seek=true eof_read=true")
    checks["green_cs_binary_identical"] = line_with(prefixed(green_cs_text), "FIO_BINARY ") == line_with(
        prefixed(green_kt_text), "FIO_BINARY ")

    originals = {p: p.read_bytes() for p in (CS_SRC, KT_SRC, KT_MIRROR)}
    # The green Kotlin build was already run and archived by the caller; read it rather than overwrite it.
    green_rc, green_hash = archived_build("p5330-kt-green-build.log")
    earlier_rc, earlier_hash = archived_build("p5330-build3.log")
    checks["kt_green_build_ok"] = green_rc == 0 and green_hash is not None
    checks["kt_green_hash_reproduced"] = green_hash == earlier_hash and earlier_rc == 0
    facts["kt_green_hash"] = green_hash
    facts["kt_green_hash_earlier_build"] = earlier_hash

    binary, _ = H.unpack(green_report["provenance"])
    env = H.dotnet_env()

    try:
        # ---- mutate all three sources -------------------------------------------------------------------
        cs_text = CS_SRC.read_text()
        assert cs_text.count(CS_GREEN) == 1, "the C# v64 comparison moved; update the mutation"
        CS_SRC.write_text(cs_text.replace(CS_GREEN, CS_NEG))
        for path in (KT_SRC, KT_MIRROR):
            text = path.read_text()
            assert text.count(KT_GREEN) == 1, f"{path}: the Kotlin v64 comparison moved; update the mutation"
            path.write_text(text.replace(KT_GREEN, KT_NEG))

        # ---- C# negative --------------------------------------------------------------------------------
        project, _ = H.prepare_project(binary)
        neg_build = build_cs(project, env, ARCH / "p5330-negative-build.log")
        facts["negative_build"] = neg_build
        checks["cs_neg_build_exit0"] = neg_build["exit"] == 0
        checks["cs_neg_build_clean"] = neg_build["warnings"] == 0 and neg_build["errors"] == 0
        checks["cs_neg_assembly_changed"] = neg_build["assembly_sha256"] != green_assembly
        code, out, secs = run_cs(binary, project, env, ARCH / "p5330-negative-run.log")
        (ARCH / "p5330-negative-cs-console.log").write_text(out)
        facts["negative_run"] = {"exit": code, "seconds": secs}
        lines = prefixed(out)
        fails = [l for l in lines if l.startswith("FIO_FAIL")]
        checks["cs_neg_run_exit1"] = code == 1
        checks["cs_neg_failures1"] = f"{PREFIX}RESULT failures=1" in lines
        checks["cs_neg_exactly_one_fail"] = len(fails) == 1
        checks["cs_neg_fail_is_target"] = len(fails) == 1 and TARGET_FAIL in fails[0]
        checks["cs_neg_mutation_visible"] = line_with(lines, "FIO_BINARY ") == MUTATED_LINE
        checks["cs_neg_other_cells_unchanged"] = only_addition(other_cells(lines), other_cells(prefixed(green_cs_text)),
                                                               fails[0] if fails else None)
        checks["cs_neg_all_lines_printed"] = all(any(l.startswith(t) for l in lines) for t in GREEN_LINES)
        checks["cs_neg_zero_engine_errors"] = engine_errors(out) == green_cs_errors == []
        checks["cs_neg_no_crash"] = "handle_crash" not in out and "SIGSEGV" not in out
        facts["cs_neg_fail_line"] = fails[0] if fails else None
        facts["cs_neg_binary_line"] = line_with(lines, "FIO_BINARY ")

        # ---- Kotlin negative ----------------------------------------------------------------------------
        rc, neg_hash, _ = build_kt(ARCH / "p5330-kt-negative-build.log")
        checks["kt_neg_build_ok"] = rc == 0 and neg_hash is not None and neg_hash != green_hash
        facts["kt_negative_hash"] = neg_hash
        error = run_kt()
        kt_out = (H.LOGS / f"{KLOG}.log").read_text()
        (ARCH / "p5330-kt-negative-scene.log").write_text(kt_out)
        facts["kt_negative_error"] = error
        kt_lines = prefixed(kt_out)
        kt_fails = [l for l in kt_lines if l.startswith("FIO_FAIL")]
        checks["kt_neg_run_refused"] = error is not None
        checks["kt_neg_exit1"] = error is not None and "exit 1" in error
        checks["kt_neg_failures1"] = f"{PREFIX}RESULT failures=1" in kt_lines
        checks["kt_neg_exactly_one_fail"] = len(kt_fails) == 1
        checks["kt_neg_fail_is_target"] = len(kt_fails) == 1 and TARGET_FAIL in kt_fails[0]
        checks["kt_neg_mutation_visible"] = line_with(kt_lines, "FIO_BINARY ") == MUTATED_LINE
        checks["kt_neg_other_cells_unchanged"] = only_addition(other_cells(kt_lines), other_cells(prefixed(green_kt_text)),
                                                               kt_fails[0] if kt_fails else None)
        checks["kt_neg_all_lines_printed"] = all(any(l.startswith(t) for l in kt_lines) for t in GREEN_LINES)
        checks["kt_neg_zero_engine_errors"] = engine_errors(kt_out) == green_kt_errors == []
        checks["kt_neg_no_crash"] = "handle_crash" not in kt_out and "SIGSEGV" not in kt_out
        tail = ledger(kt_out)
        checks["kt_neg_ledger_clean"] = all(tail[k] == 0 for k in LEDGER_KEYS)
        checks["kt_neg_ledger_unchanged"] = tail == green_kt_ledger
        facts["kt_neg_fail_line"] = kt_fails[0] if kt_fails else None
        facts["kt_neg_binary_line"] = line_with(kt_lines, "FIO_BINARY ")
        facts["kt_neg_scene_bytes"] = len(kt_out.encode())
        facts["kt_neg_ledger"] = tail
        checks["neg_both_sides_same_fail"] = facts["cs_neg_fail_line"] == facts["kt_neg_fail_line"]
        checks["neg_both_sides_same_binary"] = facts["cs_neg_binary_line"] == facts["kt_neg_binary_line"]

        # ---- restore and rebuild ------------------------------------------------------------------------
        for path, blob in originals.items():
            path.write_bytes(blob)
            os.utime(path, None)  # dotnet skips CoreCompile when the timestamp says nothing changed
        checks["sources_restored"] = all(p.read_bytes() == blob for p, blob in originals.items())

        project, _ = H.prepare_project(binary)
        restore_build = build_cs(project, env, ARCH / "p5330-negative-restore-build.log")
        facts["negative_restore_build"] = restore_build
        checks["cs_restore_build_exit0"] = restore_build["exit"] == 0
        checks["cs_restore_assembly_identical"] = restore_build["assembly_sha256"] == green_assembly
        code, out, _ = run_cs(binary, project, env, ARCH / "p5330-negative-restore-run.log")
        checks["cs_restore_run_exit0"] = code == 0 and f"{PREFIX}RESULT failures=0" in prefixed(out)
        checks["cs_restore_scene_identical"] = (ARCH / "p5330-negative-restore-run.log").read_bytes() == green_cs_log

        rc, restore_hash, _ = build_kt(ARCH / "p5330-kt-restore-build.log")
        facts["kt_restore_hash"] = restore_hash
        facts["kt_restore_error"] = run_kt()
        kt_restore = (H.LOGS / f"{KLOG}.log").read_bytes()
        (ARCH / "p5330-kt-restore-scene.log").write_bytes(kt_restore)
        checks["kt_restore_hash_back"] = rc == 0 and restore_hash == green_hash
        checks["kt_restore_run_passed"] = facts["kt_restore_error"] is None
        checks["kt_restore_scene_identical"] = kt_restore == green_kt_log
        checks["mirrors_equal"] = KT_MIRROR.read_bytes() == KT_SRC.read_bytes()
    finally:
        for path, blob in originals.items():
            if path.read_bytes() != blob:
                path.write_bytes(blob)

    report = {"mutation": "FileioStore.kotlin_binary() compares the 64-bit value it read plus one (both languages); "
                          "v64 is a driver-supplied parameter, the offset is 1 on an exact integer comparison, and "
                          "every other field of the binary cell stays correct",
              "checks": checks, "facts": facts, "all_ok": all(checks.values()), "check_count": len(checks)}
    (ARCH / "p5330-negative.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    for name, ok in checks.items():
        print(("ok   " if ok else "FAIL ") + name)
    print(f"NEGATIVE_CHECKS {sum(checks.values())}/{len(checks)} all_ok={report['all_ok']}")
    print("GREEN_ASSEMBLY " + str(green_assembly))
    print("GREEN_HASH_RESTORED " + str(facts.get("kt_restore_hash")))
    return 0 if report["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())