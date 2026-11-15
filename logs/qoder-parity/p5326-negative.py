#!/usr/bin/env python3
"""P5-326 negative control: remove the nullable-reception coverage and prove BOTH languages fail for that cause.

Mutation: NullSemanticsStore.kotlin_maybe_node stops reporting what crossed the boundary and answers a constant
"node" (C# source, Kotlin binding source and the deployed mirror). The shared driver gates that answer for a NIL
argument, so the run must print exactly one NULL_FAIL naming it, still print every NULL line, and exit 1 — not
crash, not trip an early-exit guard. Afterwards every source is restored byte-for-byte and both sides are rebuilt:
the C# assembly digest must return to the green one and both scene logs must be byte-identical to the green logs.

This driver deliberately hands NIL to a NON-NULL Kotlin parameter, so the Kotlin side prints one engine refusal
line even when green. That line is not a failure: dev.py's `expected_errors` pins its wording (a local inside
validate_scene_output, read here through ast so there is one owner of the text). The negative must print exactly
the same refusal lines as the green run — no more, no fewer — and the same err_invalid_argument count.
RELEASE_ERROR_LINES is 0 for this scene because that wording is `#ifdef DEBUG_ENABLED`
(gdscript_vm.cpp:121-154 and :1964-2016); it is recorded as a fact, not used as a debug-side count.

Run from the repo root AFTER parity/csharp_reference.py has produced its green report. Archives are written by the
caller; this script only prints its verdicts and writes logs/qoder-parity/p5326-negative.json.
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
SCENE = "null_semantics_probe"
KLOG = "null-semantics-probe"
PREFIX = "NULL_"
CS_SRC = ROOT / "parity" / "csharp-reference" / "scripts" / "NullSemanticsStore.cs"
KT_SRC = ROOT / "binding" / "src" / "scripts" / "kotlin" / "null_semantics_store.kt"
KT_MIRROR = ROOT / "test-project" / "scripts" / "null_semantics_store.kt"

# kotlin_maybe_default() ends with the same expression, so the mutation is matched with its whole declaration —
# it must land in kotlin_maybe_node() only, and the uniqueness asserts below prove it.
CS_GREEN = 'public string kotlin_maybe_node(Node target) => target == null ? "null" : "node";'
CS_NEG = 'public string kotlin_maybe_node(Node target) => "node";'
KT_GREEN = 'fun kotlin_maybe_node(target: Node?): String = if (target == null) "null" else "node"'
KT_NEG = 'fun kotlin_maybe_node(target: Node?): String = "node"'

# Every line the green driver prints, in order. The negative must still print all of them.
GREEN_LINES = [
    "NULL_BEGIN", "NULL_MAYBE", "NULL_LIVE", "NULL_ECHO", "NULL_STRING", "NULL_DEFAULT_META", "NULL_NONNULL",
    "NULL_META", "NULL_TWIN", "NULL_RESULT",
]
TARGET_FAIL = "a nullable Node parameter did not receive null"
ERROR_PREFIXES = ("ERROR:", "SCRIPT ERROR:", "USER ERROR:")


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
    return ast.literal_eval(node.value)[SCENE]


def pinned(text):
    patterns = pinned_patterns()
    lines = engine_errors(text)
    return {"lines": lines, "unmatched": [l for l in lines if not any(re.search(p, l) for p in patterns)],
            "patterns": patterns, "release_count": dev.RELEASE_ERROR_LINES[SCENE]}


def build_cs(project, env, log):
    code, out, secs = H.run([str(H.DOTNET), "build", str(project / "CSharpReference.csproj"), "-c", "Debug"],
                            log, cwd=project, env=env)
    assembly = project / ".godot" / "mono" / "temp" / "bin" / "Debug" / "CSharpReference.dll"
    return {"exit": code, "seconds": secs, "warnings": len(re.findall(r": warning ", out)),
            "errors": len(re.findall(r": error ", out)),
            "assembly_sha256": sha(assembly) if assembly.exists() else None}


def run_cs(binary, project, env, log):
    code, out, secs = H.run([str(binary), "--headless", "--path", str(project), "--quit-after", "600",
                             f"res://scene/{SCENE}.tscn"], log, env=env, timeout=300)
    return code, out, secs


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
    for key in ("instances_alive", "boundary", "err_invalid_argument", "nil_args", "owned_live", "script_refs_held"):
        m = re.search(rf"\b{key}=(\d+)", line)
        out[key] = int(m.group(1)) if m else None
    return out


def main():
    checks = {}
    facts = {}
    green_report = json.loads((H.LOGS / "csharp-reference.json").read_text())
    green_assembly = green_report["steps"][0]["assembly_sha256"]
    green_cs_log = (H.LOGS / f"csharp-reference-{SCENE}.log").read_bytes()
    green_kt_log = (H.LOGS / f"{KLOG}.log").read_bytes()
    facts["green_assembly_sha256"] = green_assembly
    facts["green_cs_scene_bytes"] = len(green_cs_log)
    facts["green_kt_scene_bytes"] = len(green_kt_log)
    green_kt_text = green_kt_log.decode()
    green_kt_errors = engine_errors(green_kt_text)
    green_kt_ledger = ledger(green_kt_text)
    facts["green_kt_engine_errors"] = green_kt_errors
    facts["green_kt_ledger"] = green_kt_ledger
    facts["release_error_lines"] = dev.RELEASE_ERROR_LINES[SCENE]
    facts["pinned_patterns"] = pinned_patterns()
    checks["green_kt_refusal_pinned"] = all(any(re.search(p, l) for p in pinned_patterns())
                                            for l in green_kt_errors)
    checks["green_kt_one_refusal"] = len(green_kt_errors) == 1
    checks["green_kt_release_count_zero"] = dev.RELEASE_ERROR_LINES[SCENE] == 0

    originals = {p: p.read_bytes() for p in (CS_SRC, KT_SRC, KT_MIRROR)}
    rc, green_hash, _ = build_kt(ARCH / "p5326-kt-green.log")
    checks["kt_green_build_ok"] = rc == 0 and green_hash is not None
    facts["kt_green_hash"] = green_hash

    binary, _ = H.unpack(green_report["provenance"])
    env = H.dotnet_env()

    try:
        # ---- mutate all three sources -------------------------------------------------------------------
        cs_text = CS_SRC.read_text()
        assert cs_text.count(CS_GREEN) == 1, "the C# maybe-node declaration moved; update the mutation"
        CS_SRC.write_text(cs_text.replace(CS_GREEN, CS_NEG))
        for path in (KT_SRC, KT_MIRROR):
            text = path.read_text()
            assert text.count(KT_GREEN) == 1, f"{path}: the Kotlin maybe-node declaration moved; update the mutation"
            path.write_text(text.replace(KT_GREEN, KT_NEG))

        # ---- C# negative --------------------------------------------------------------------------------
        project, _ = H.prepare_project(binary)
        neg_build = build_cs(project, env, ARCH / "p5326-negative-build.log")
        facts["negative_build"] = neg_build
        checks["cs_neg_build_exit0"] = neg_build["exit"] == 0
        checks["cs_neg_build_clean"] = neg_build["warnings"] == 0 and neg_build["errors"] == 0
        checks["cs_neg_assembly_changed"] = neg_build["assembly_sha256"] != green_assembly
        code, out, secs = run_cs(binary, project, env, ARCH / "p5326-negative-run.log")
        (ARCH / "p5326-negative-console.log").write_text(out)
        facts["negative_run"] = {"exit": code, "seconds": secs}
        lines = prefixed(out)
        fails = [l for l in lines if l.startswith("NULL_FAIL")]
        checks["cs_neg_run_exit1"] = code == 1
        checks["cs_neg_failures1"] = f"{PREFIX}RESULT failures=1" in lines
        checks["cs_neg_exactly_one_fail"] = len(fails) == 1
        checks["cs_neg_fail_is_target"] = len(fails) == 1 and TARGET_FAIL in fails[0]
        checks["cs_neg_mutation_visible"] = f"{PREFIX}MAYBE node=node ref=null object=null" in lines
        checks["cs_neg_all_lines_printed"] = all(any(l.startswith(t) for l in lines) for t in GREEN_LINES)
        checks["cs_neg_zero_engine_errors"] = not engine_errors(out)
        checks["cs_neg_no_crash"] = "handle_crash" not in out and "SIGSEGV" not in out
        facts["cs_neg_fail_line"] = fails[0] if fails else None
        facts["cs_neg_maybe_line"] = next((l for l in lines if l.startswith("NULL_MAYBE ")), None)

        # ---- Kotlin negative ----------------------------------------------------------------------------
        rc, neg_hash, _ = build_kt(ARCH / "p5326-kt-negative-build.log")
        checks["kt_neg_build_ok"] = rc == 0 and neg_hash is not None and neg_hash != green_hash
        facts["kt_negative_hash"] = neg_hash
        error = run_kt()
        kt_out = (H.LOGS / f"{KLOG}.log").read_text()
        (ARCH / "p5326-kt-negative-scene.log").write_text(kt_out)
        facts["kt_negative_error"] = error
        kt_lines = prefixed(kt_out)
        kt_fails = [l for l in kt_lines if l.startswith("NULL_FAIL")]
        checks["kt_neg_run_refused"] = error is not None
        checks["kt_neg_exit1"] = error is not None and "exit 1" in error
        checks["kt_neg_failures1"] = f"{PREFIX}RESULT failures=1" in kt_lines
        checks["kt_neg_exactly_one_fail"] = len(kt_fails) == 1
        checks["kt_neg_fail_is_target"] = len(kt_fails) == 1 and TARGET_FAIL in kt_fails[0]
        checks["kt_neg_mutation_visible"] = f"{PREFIX}MAYBE node=node ref=null object=null" in kt_lines
        checks["kt_neg_all_lines_printed"] = all(any(l.startswith(t) for l in kt_lines) for t in GREEN_LINES)
        kt_errors = pinned(kt_out)
        facts["kt_neg_engine_errors"] = kt_errors
        checks["kt_neg_only_pinned_refusal"] = not kt_errors["unmatched"]
        checks["kt_neg_refusal_set_unchanged"] = kt_errors["lines"] == green_kt_errors
        checks["kt_neg_no_crash"] = "handle_crash" not in kt_out and "SIGSEGV" not in kt_out
        tail = ledger(kt_out)
        checks["kt_neg_ledger_clean"] = all(tail[k] == 0 for k in ("instances_alive", "boundary", "owned_live",
                                                                  "script_refs_held"))
        checks["kt_neg_ledger_counts_refusal"] = tail["err_invalid_argument"] == green_kt_ledger["err_invalid_argument"]
        facts["kt_neg_fail_line"] = kt_fails[0] if kt_fails else None
        facts["kt_neg_scene_bytes"] = len(kt_out.encode())
        facts["kt_neg_ledger"] = tail

        # ---- restore and rebuild ------------------------------------------------------------------------
        for path, blob in originals.items():
            path.write_bytes(blob)
            os.utime(path, None)  # dotnet skips CoreCompile when the timestamp says nothing changed
        checks["sources_restored"] = all(p.read_bytes() == blob for p, blob in originals.items())

        project, _ = H.prepare_project(binary)
        restore_build = build_cs(project, env, ARCH / "p5326-negative-restore-build.log")
        facts["negative_restore_build"] = restore_build
        checks["cs_restore_build_exit0"] = restore_build["exit"] == 0
        checks["cs_restore_assembly_identical"] = restore_build["assembly_sha256"] == green_assembly
        code, out, _ = run_cs(binary, project, env, ARCH / "p5326-negative-restore-run.log")
        checks["cs_restore_run_exit0"] = code == 0 and f"{PREFIX}RESULT failures=0" in prefixed(out)
        checks["cs_restore_scene_identical"] = (ARCH / "p5326-negative-restore-run.log").read_bytes() == green_cs_log

        rc, restore_hash, _ = build_kt(ARCH / "p5326-kt-restore-build.log")
        facts["kt_restore_hash"] = restore_hash
        facts["kt_restore_error"] = run_kt()
        kt_restore = (H.LOGS / f"{KLOG}.log").read_bytes()
        (ARCH / "p5326-kt-restore-scene.log").write_bytes(kt_restore)
        checks["kt_restore_hash_back"] = rc == 0 and restore_hash == green_hash
        checks["kt_restore_run_passed"] = facts["kt_restore_error"] is None
        checks["kt_restore_scene_identical"] = kt_restore == green_kt_log
        checks["mirrors_equal"] = KT_MIRROR.read_bytes() == KT_SRC.read_bytes()
    finally:
        for path, blob in originals.items():
            if path.read_bytes() != blob:
                path.write_bytes(blob)

    report = {"mutation": 'NullSemanticsStore.kotlin_maybe_node() reports what crossed -> constant "node" (both languages)',
              "checks": checks, "facts": facts, "all_ok": all(checks.values()), "check_count": len(checks)}
    (ARCH / "p5326-negative.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    for name, ok in checks.items():
        print(("ok   " if ok else "FAIL ") + name)
    print(f"NEGATIVE_CHECKS {sum(checks.values())}/{len(checks)} all_ok={report['all_ok']}")
    print("GREEN_ASSEMBLY " + str(green_assembly))
    print("GREEN_HASH_RESTORED " + str(facts.get("kt_restore_hash")))
    return 0 if report["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())