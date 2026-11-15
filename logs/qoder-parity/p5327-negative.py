#!/usr/bin/env python3
"""P5-327 negative control: remove the delivery coverage and prove BOTH languages fail for that cause.

Mutation: SignalOwnershipStore.kotlin_on_ping stops counting (C# source, Kotlin binding source and the deployed
mirror). The handler still exists, still takes the INT argument and is still called twice through the ONE
connection the engine kept, so the identity cells stay green while the delivery cell goes red: the shared driver
gates `hits == 2`, so the run must print exactly one OWN_FAIL naming it, still print every OWN line, and exit 1 —
not crash, not trip an early-exit guard. Afterwards every source is restored byte-for-byte and both sides are
rebuilt: the C# assembly digest must return to the green one and both scene logs must be byte-identical to green.

The mutation is deliberately NOT in the identity path. `Object::connect` keys the slot map by the base comparator
(core/object/object.cpp:1624-1625), so a store-side change cannot make the duplicate connect succeed; what it can
do is silently stop the surviving connection from delivering, which is the failure mode a dedup claim hides. The
negative therefore also asserts that `second=31 explicit=1` is still printed on both sides.

The refusal COUNT is a per-language fact, measured, not assumed. Kotlin prints THREE duplicate-connect refusals
(kotlin_on_ping, kotlin_plain, twin_ping); C# prints FOUR, because its language handout is a method-group delegate
and `Delegate.Equals` makes the second one a duplicate too — the extra line reads
`Signal 'kotlin_ping' is already connected to given callable 'Delegate::Invoke' in that object.`
(managed_callable.cpp:69-71 get_as_text). That fourth refusal IS the OWN_LANG_DUP divergence, so it is asserted to
be present on the C# side and absent on the Kotlin side rather than averaged away. None of them are failures:
dev.py's `expected_errors` pins their wording (a local inside validate_scene_output, read here through ast so there
is one owner of the text) and the Kotlin debug count is pinned at 3. The negative must print exactly the same
refusal lines as the green run on each side — no more, no fewer — and the same ledger. RELEASE_ERROR_LINES is also
3 because `ERR_FAIL_V_MSG` at object.cpp:1630 is not `#ifdef DEBUG_ENABLED`; it is recorded as a fact for the Kotlin
side, not used as a debug-side count.

Run from the repo root AFTER parity/csharp_reference.py has produced its green report. Archives are written by the
caller; this script only prints its verdicts and writes logs/qoder-parity/p5327-negative.json.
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
SCENE = "signal_ownership_probe"
KLOG = "signal-ownership-probe"
PREFIX = "OWN_"
CS_SRC = ROOT / "parity" / "csharp-reference" / "scripts" / "SignalOwnershipStore.cs"
KT_SRC = ROOT / "binding" / "src" / "scripts" / "kotlin" / "signal_ownership_store.kt"
KT_MIRROR = ROOT / "test-project" / "scripts" / "signal_ownership_store.kt"

# The closure handout in kotlin_handler_callable() ends with the same `hits = hits + 1` expression, so the Kotlin
# mutation is matched with its whole declaration — it must land in kotlin_on_ping() only, and the uniqueness
# asserts below prove it.
CS_GREEN = "public void kotlin_on_ping(long amount) => _hits += 1;"
# `+= 0`, not an empty body: an empty body leaves _hits never assigned and Roslyn answers CS0649, which would mix a
# compiler diagnostic into a run that must fail only on the delivery assertion.
CS_NEG = "public void kotlin_on_ping(long amount) => _hits += 0;"
KT_GREEN = "fun kotlin_on_ping(amount: Long) {\n        hits = hits + 1\n    }"
KT_NEG = "fun kotlin_on_ping(amount: Long) {\n        hits = hits + 0\n    }"

# Every line the green driver prints, in order. The negative must still print all of them.
GREEN_LINES = [
    "OWN_BEGIN", "OWN_EVENT_BASELINE", "OWN_METHOD_DUP", "OWN_BIND_IDENTITY", "OWN_REFCOUNT", "OWN_EMITTER_FREE",
    "OWN_HOST_FREE", "OWN_LANG_DUP", "OWN_TWIN_DUP", "OWN_RESULT",
]
TARGET_FAIL = "two emits through one connection delivered"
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


def main():
    checks = {}
    facts = {}
    green_report = json.loads((H.LOGS / "csharp-reference.json").read_text())
    green_assembly = green_report["steps"][0]["assembly_sha256"]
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
    checks["green_kt_refusal_pinned"] = all(any(re.search(p, l) for p in pinned_patterns())
                                            for l in green_kt_errors)
    checks["green_kt_three_refusals"] = len(green_kt_errors) == 3
    checks["green_cs_four_refusals"] = len(green_cs_errors) == 4
    # The fourth C# refusal is the OWN_LANG_DUP divergence itself, so it is pinned by name on each side instead of
    # being averaged into a shared count. managed_callable.cpp:69-71 get_as_text() answers "Delegate::Invoke".
    checks["cs_fourth_refusal_is_the_delegate"] = any("Delegate::Invoke" in l for l in green_cs_errors)
    checks["kt_has_no_delegate_refusal"] = not any("Delegate::Invoke" in l for l in green_kt_errors)
    checks["green_release_count_three"] = dev.RELEASE_ERROR_LINES[SCENE] == 3
    checks["green_both_passed"] = green_cs_probe["csharp_passed"] and green_cs_probe["kotlin_passed"]
    # Only the two DATA cells may differ. If a shared cell drifted, the identity claim would no longer be shared.
    checks["green_only_lines_are_the_two_data_cells"] = (
        sorted(l.split(" ")[0] for l in green_cs_probe["csharp_only_lines"]) == ["OWN_EVENT_BASELINE", "OWN_LANG_DUP"]
        and sorted(l.split(" ")[0] for l in green_cs_probe["kotlin_only_lines"]) == ["OWN_EVENT_BASELINE", "OWN_LANG_DUP"])
    checks["green_eight_shared_lines"] = len(green_cs_probe["same_lines"]) == 8

    originals = {p: p.read_bytes() for p in (CS_SRC, KT_SRC, KT_MIRROR)}
    rc, green_hash, _ = build_kt(ARCH / "p5327-kt-green.log")
    checks["kt_green_build_ok"] = rc == 0 and green_hash is not None
    facts["kt_green_hash"] = green_hash

    binary, _ = H.unpack(green_report["provenance"])
    env = H.dotnet_env()

    try:
        # ---- mutate all three sources -------------------------------------------------------------------
        cs_text = CS_SRC.read_text()
        assert cs_text.count(CS_GREEN) == 1, "the C# handler declaration moved; update the mutation"
        CS_SRC.write_text(cs_text.replace(CS_GREEN, CS_NEG))
        for path in (KT_SRC, KT_MIRROR):
            text = path.read_text()
            assert text.count(KT_GREEN) == 1, f"{path}: the Kotlin handler declaration moved; update the mutation"
            path.write_text(text.replace(KT_GREEN, KT_NEG))

        # ---- C# negative --------------------------------------------------------------------------------
        project, _ = H.prepare_project(binary)
        neg_build = build_cs(project, env, ARCH / "p5327-negative-build.log")
        facts["negative_build"] = neg_build
        checks["cs_neg_build_exit0"] = neg_build["exit"] == 0
        checks["cs_neg_build_clean"] = neg_build["warnings"] == 0 and neg_build["errors"] == 0
        checks["cs_neg_assembly_changed"] = neg_build["assembly_sha256"] != green_assembly
        code, out, secs = run_cs(binary, project, env, ARCH / "p5327-negative-run.log")
        (ARCH / "p5327-negative-console.log").write_text(out)
        facts["negative_run"] = {"exit": code, "seconds": secs}
        lines = prefixed(out)
        fails = [l for l in lines if l.startswith("OWN_FAIL")]
        checks["cs_neg_run_exit1"] = code == 1
        checks["cs_neg_failures1"] = f"{PREFIX}RESULT failures=1" in lines
        checks["cs_neg_exactly_one_fail"] = len(fails) == 1
        checks["cs_neg_fail_is_target"] = len(fails) == 1 and TARGET_FAIL in fails[0]
        checks["cs_neg_mutation_visible"] = line_with(lines, "OWN_METHOD_DUP ") == \
            "OWN_METHOD_DUP second=31 explicit=1 hits=0"
        checks["cs_neg_identity_still_dedups"] = "OWN_METHOD_DUP second=31 explicit=1" in out
        checks["cs_neg_all_lines_printed"] = all(any(l.startswith(t) for l in lines) for t in GREEN_LINES)
        checks["cs_neg_refusal_set_unchanged"] = engine_errors(out) == green_cs_errors
        checks["cs_neg_no_crash"] = "handle_crash" not in out and "SIGSEGV" not in out
        facts["cs_neg_fail_line"] = fails[0] if fails else None
        facts["cs_neg_method_line"] = line_with(lines, "OWN_METHOD_DUP ")
        facts["cs_neg_lang_line"] = line_with(lines, "OWN_LANG_DUP ")

        # ---- Kotlin negative ----------------------------------------------------------------------------
        rc, neg_hash, _ = build_kt(ARCH / "p5327-kt-negative-build.log")
        checks["kt_neg_build_ok"] = rc == 0 and neg_hash is not None and neg_hash != green_hash
        facts["kt_negative_hash"] = neg_hash
        error = run_kt()
        kt_out = (H.LOGS / f"{KLOG}.log").read_text()
        (ARCH / "p5327-kt-negative-scene.log").write_text(kt_out)
        facts["kt_negative_error"] = error
        kt_lines = prefixed(kt_out)
        kt_fails = [l for l in kt_lines if l.startswith("OWN_FAIL")]
        checks["kt_neg_run_refused"] = error is not None
        checks["kt_neg_exit1"] = error is not None and "exit 1" in error
        checks["kt_neg_failures1"] = f"{PREFIX}RESULT failures=1" in kt_lines
        checks["kt_neg_exactly_one_fail"] = len(kt_fails) == 1
        checks["kt_neg_fail_is_target"] = len(kt_fails) == 1 and TARGET_FAIL in kt_fails[0]
        checks["kt_neg_mutation_visible"] = line_with(kt_lines, "OWN_METHOD_DUP ") == \
            "OWN_METHOD_DUP second=31 explicit=1 hits=0"
        checks["kt_neg_identity_still_dedups"] = "OWN_METHOD_DUP second=31 explicit=1" in kt_out
        checks["kt_neg_all_lines_printed"] = all(any(l.startswith(t) for l in kt_lines) for t in GREEN_LINES)
        kt_errors = pinned(kt_out)
        facts["kt_neg_engine_errors"] = kt_errors
        checks["kt_neg_only_pinned_refusal"] = not kt_errors["unmatched"]
        checks["kt_neg_refusal_set_unchanged"] = kt_errors["lines"] == green_kt_errors
        checks["kt_neg_no_crash"] = "handle_crash" not in kt_out and "SIGSEGV" not in kt_out
        tail = ledger(kt_out)
        checks["kt_neg_ledger_clean"] = all(tail[k] == 0 for k in ("instances_alive", "boundary", "owned_live",
                                                                  "script_refs_held", "conn_live",
                                                                  "conn_handout_live", "cb_held_live",
                                                                  "pending_release"))
        checks["kt_neg_ledger_unchanged"] = tail == green_kt_ledger
        facts["kt_neg_fail_line"] = kt_fails[0] if kt_fails else None
        facts["kt_neg_method_line"] = line_with(kt_lines, "OWN_METHOD_DUP ")
        facts["kt_neg_lang_line"] = line_with(kt_lines, "OWN_LANG_DUP ")
        facts["kt_neg_scene_bytes"] = len(kt_out.encode())
        facts["kt_neg_ledger"] = tail
        # The language-shaped cells are data in both runs: the mutation must not turn them into shared assertions.
        checks["neg_lang_line_still_diverges"] = facts["cs_neg_lang_line"] != facts["kt_neg_lang_line"]
        facts["cs_neg_baseline_line"] = line_with(lines, "OWN_EVENT_BASELINE ")
        facts["kt_neg_baseline_line"] = line_with(kt_lines, "OWN_EVENT_BASELINE ")
        checks["neg_baseline_still_diverges"] = facts["cs_neg_baseline_line"] != facts["kt_neg_baseline_line"]

        # ---- restore and rebuild ------------------------------------------------------------------------
        for path, blob in originals.items():
            path.write_bytes(blob)
            os.utime(path, None)  # dotnet skips CoreCompile when the timestamp says nothing changed
        checks["sources_restored"] = all(p.read_bytes() == blob for p, blob in originals.items())

        project, _ = H.prepare_project(binary)
        restore_build = build_cs(project, env, ARCH / "p5327-negative-restore-build.log")
        facts["negative_restore_build"] = restore_build
        checks["cs_restore_build_exit0"] = restore_build["exit"] == 0
        checks["cs_restore_assembly_identical"] = restore_build["assembly_sha256"] == green_assembly
        code, out, _ = run_cs(binary, project, env, ARCH / "p5327-negative-restore-run.log")
        checks["cs_restore_run_exit0"] = code == 0 and f"{PREFIX}RESULT failures=0" in prefixed(out)
        checks["cs_restore_scene_identical"] = (ARCH / "p5327-negative-restore-run.log").read_bytes() == green_cs_log

        rc, restore_hash, _ = build_kt(ARCH / "p5327-kt-restore-build.log")
        facts["kt_restore_hash"] = restore_hash
        facts["kt_restore_error"] = run_kt()
        kt_restore = (H.LOGS / f"{KLOG}.log").read_bytes()
        (ARCH / "p5327-kt-restore-scene.log").write_bytes(kt_restore)
        checks["kt_restore_hash_back"] = rc == 0 and restore_hash == green_hash
        checks["kt_restore_run_passed"] = facts["kt_restore_error"] is None
        checks["kt_restore_scene_identical"] = kt_restore == green_kt_log
        checks["mirrors_equal"] = KT_MIRROR.read_bytes() == KT_SRC.read_bytes()
    finally:
        for path, blob in originals.items():
            if path.read_bytes() != blob:
                path.write_bytes(blob)

    report = {"mutation": "SignalOwnershipStore.kotlin_on_ping() stops counting (both languages); the handler is "
                          "still called twice through the one connection the engine kept",
              "checks": checks, "facts": facts, "all_ok": all(checks.values()), "check_count": len(checks)}
    (ARCH / "p5327-negative.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    for name, ok in checks.items():
        print(("ok   " if ok else "FAIL ") + name)
    print(f"NEGATIVE_CHECKS {sum(checks.values())}/{len(checks)} all_ok={report['all_ok']}")
    print("GREEN_ASSEMBLY " + str(green_assembly))
    print("GREEN_HASH_RESTORED " + str(facts.get("kt_restore_hash")))
    return 0 if report["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())