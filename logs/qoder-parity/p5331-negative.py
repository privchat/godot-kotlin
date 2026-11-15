#!/usr/bin/env python3
"""P5-331 negative control: remove the coverage and prove BOTH languages fail for that cause.

Mutation: ThreadedStore.kotlin_get stops comparing the collected resource's name to the name the driver saved and
compares it for INEQUALITY instead (C# source, Kotlin binding source and the deployed mirror). `name` is a parameter
handed IN by the shared driver from its own ResourceSaver call, so the mutation touches no engine state, cannot
cascade into the driver's own witness, and cannot fail to compile (`!=` on two strings is legal in both languages).
It cannot be absorbed by a tolerance either: the cell compares strings with `==`. The driver gates the whole
two-field answer `non_null=true name=true`, so the run must print exactly one THR_FAIL naming it, still print every
THR line, and exit 1 — not crash, not trip an early-exit guard.

This is the cell that measures the threaded collection channel itself: the token is consumed, a Resource comes back
across the worker/main boundary, and its identity is read through the language's own property channel. Mutating it
proves the comparison is really executed and really gates the verdict, rather than the driver merely observing that
something non-null arrived.

Unlike P5-330's fileio driver, THIS driver asks for one refusal, and it is a PAIR: the missing-file cell prints
`Cannot open file '<path>'.` (scene/resources/resource_format_text.cpp:1404) and `Failed loading resource: <path>.`
(core/io/resource_loader.cpp:317). Both are ERR_FAIL_COND_V_MSG, not debug-gated, so RELEASE_ERROR_LINES is 2. The
negative must leave that pair EXACTLY as it was — a mutation that changed the refusal count would be failing for a
different reason than the one under test.

This driver also carries one honest LANGUAGE DIFFERENCE: THR_PROGRESS. C# hands the engine its own
Godot.Collections.Array handle and observes the resize+write (core/core_bind.cpp:59-71 over the shared-mutable Array
of core/variant/array.cpp); Kotlin's generated parameter is an immutable List<Any?> and variantSArg builds a fresh
native Array (PackedMarshalling.kt:127-134 -> SignalArguments.kt), so the write cannot come back. The harness records
that pair as csharp_only_lines / kotlin_only_lines and still passes. The negative must leave the pair untouched, so
the only-addition comparison below keeps THR_PROGRESS IN rather than filtering it away.

"Every other cell unchanged" is asserted as an ONLY-ADDITION comparison, not as a filtered equality: the mutation's
whole point is to add one THR_FAIL line, so filtering that line out before comparing would also hide a second,
unintended one.

Afterwards every source is restored byte-for-byte and both sides are rebuilt. The C# assembly digest must return to
the green one and the C# scene log must be byte-identical to green (measured stable over 3 runs). The Kotlin scene log
is NOT asserted byte-identical, because it measurably is not: see scene_variance below for the control that established
which counters vary, why, and what is asserted byte-for-byte instead.

Run from the repo root AFTER parity/csharp_reference.py has produced its green report AND
logs/qoder-parity/p5331-determinism2.py has produced its control. Archives are written by the caller; this script only
prints its verdicts and writes logs/qoder-parity/p5331-negative.json.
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
SCENE = "threaded_probe"
KLOG = "threaded-probe"
PREFIX = "THR_"
CS_SRC = ROOT / "parity" / "csharp-reference" / "scripts" / "ThreadedStore.cs"
KT_SRC = ROOT / "binding" / "src" / "scripts" / "kotlin" / "threaded_store.kt"
KT_MIRROR = ROOT / "test-project" / "scripts" / "threaded_store.kt"

CS_GREEN = "bool named = loaded.ResourceName == name;"
CS_NEG = "bool named = loaded.ResourceName != name;"
KT_GREEN = "val named = loaded.resourceName == name"
KT_NEG = "val named = loaded.resourceName != name"

# Every line the green driver prints, in order. The negative must still print all of them.
GREEN_LINES = [
    "THR_BEGIN", "THR_ENUM", "THR_REQUEST", "THR_STATUS", "THR_PROGRESS", "THR_GET", "THR_AFTER", "THR_UNKNOWN",
    "THR_SPIN", "THR_SUB", "THR_MISSING", "THR_CACHE", "THR_SCRIPT", "THR_RESULT",
]
TARGET_FAIL = "the language's threaded collection did not answer the saved resource"
GREEN_GET = "THR_GET non_null=true name=true"
MUTATED_GET = "THR_GET non_null=true name=false"
# The one cell the two languages answer differently, and the field names both sides must still spell.
DIFFERENCE_HEAD = "THR_PROGRESS "
DIFFERENCE_FIELDS = ("size", "value", "loaded")
ERROR_PREFIXES = ("ERROR:", "SCRIPT ERROR:", "USER ERROR:")
LEDGER_KEYS = ("instances_alive", "boundary", "err_invalid_argument", "owned_live", "script_refs_held",
               "conn_live", "conn_handout_live", "cb_held_live", "pending_release")
# The binding's exit dump. threaded_load also prints mid-scene snapshots with the same field names, so the head is
# part of the selection, not just `slot_alloc=`.
COUNTER_HEAD = "[godot-kotlin] script counters:"
CONTROL_JSON = ARCH / "p5331-determinism2.json"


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


def fields(line):
    """The field NAMES a cell spells, in order, with the values dropped."""
    return tuple(tok.split("=", 1)[0] for tok in line.split()[1:] if "=" in tok)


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
    """Drop only the mutated cell and the verdict. The intended THR_FAIL line stays IN, and so does the
    THR_PROGRESS language difference, so the comparison has to account for both by name instead of filtering them
    away — filtering would also hide a second, unintended fail or a silently repaired difference."""
    return [l for l in lines if not l.startswith(("THR_GET ", "THR_RESULT "))]


def only_addition(neg, green, fail):
    """Every green cell is still present, and the one named fail line is the ONLY thing the mutation added."""
    return fail is not None and [l for l in neg if l not in green] == [fail] and not [l for l in green if l not in neg]


def archived_build(name):
    """Read a build archive the caller already wrote, instead of re-running the build and overwriting evidence."""
    text = (ARCH / name).read_text()
    rc = re.search(r"BUILD_RC=(\d+)", text)
    digest = re.search(r"Build and deployment verified: (\S+)", text)
    return (int(rc.group(1)) if rc else None), (digest.group(1) if digest else None)


def refusal_bijection(patterns, lines):
    """Each pinned pattern matches exactly one measured line and each measured line exactly one pattern: a whitelist
    that merely happens to cover the lines would also pass a loose `.*`, and that is not a pin."""
    if len(patterns) != len(lines):
        return False
    hits = [[bool(re.search(p, l)) for l in lines] for p in patterns]
    return all(sum(row) == 1 for row in hits) and all(sum(col) == 1 for col in zip(*hits))


def counter_line(text):
    lines = [l for l in text.splitlines() if l.startswith(COUNTER_HEAD)]
    return lines[0] if len(lines) == 1 else None


def counter_fields(text):
    line = counter_line(text)
    return dict(re.findall(r"(\w+)=(-?\d+)", line)) if line is not None else None


def with_field(text, key, value):
    """Rewrite ONE counter field on the exit dump. The sabotage input for scene_variance: a comparator nobody has
    tried to break is only a claim, so each refusal below is fed a log that differs in exactly one named way."""
    line = counter_line(text)
    assert line is not None, "no unique exit dump to rewrite"
    assert len(re.findall(rf"\b{key}=-?\d+", text)) == 1, f"{key} is not unique in this log"
    hit = re.search(rf"\b{key}=-?\d+", line)
    assert hit is not None, key
    return text.replace(line, line[:hit.start()] + f"{key}={value}" + line[hit.end():])


def scene_variance(green_text, other_text, allowed):
    """Byte-identity where the criterion lives, and a MEASURED allow-list everywhere else.

    Whole-log byte identity is not a property of this scene, and asserting it would be a false green. The control
    (p5331-determinism2.json: 6 threaded_probe + 6 threaded_load + 4 fileio_probe Kotlin runs, 3 C# runs) measured:

      * `ref_destroy` varies in BOTH threaded scenes. It varies in the already-accepted, committed threaded_load
        (6 runs -> 2 distinct logs, differing in ref_destroy alone at 3 lines, slot_alloc constant at 16879 and
        slot_return_carved constant at 3), and is absent from the non-threaded fileio_probe (4 runs -> 1 digest).
        So it is pre-existing threaded-loading behaviour, NOT introduced by this driver and NOT caused by its spin.
        Its mechanism is not attributed here; only its scope is, by that control.
      * `slot_alloc` / `slot_destroyed` / `slot_return_carved` vary ONLY in this driver, and only by whole polls of
        its bounded synchronous spin: slot_alloc - 3*slot_return_carved stayed 3000 in all six runs, and
        slot_alloc == slot_destroyed throughout. NodeAccess.callGenerated carves one slot per argument
        (NodeAccess.kt:528-533) plus one return slot (:542), so the 2-argument loadThreadedGetStatus(path) costs
        exactly three slots and one return slot — the spin loop is the driver's only variable-count generated call.

    What IS invariant is therefore asserted byte-for-byte: every THR criterion line, every engine refusal line, all
    nine gated ledger keys (each still 0), and the counter field SET. Any other differing field must be named in the
    control's measured allow-list, and the spin signature must still hold. A fifth field, a gated key, a changed or
    deleted cell, or a changed refusal fails here — the sabotage cases below prove each of those refusals fires.

    The allow-list confines field NAMES, deliberately not values: these are timing-dependent counts, so pinning the
    six observed slot totals would be a flaky gate rather than a stronger one. What bounds them is the signature
    (alloc - 3*carved constant, alloc == destroyed), which is checked, plus the nine gated keys, which are absolute.
    """
    facts = {}
    ok = True
    facts["cells_identical"] = prefixed(green_text) == prefixed(other_text)
    ok &= facts["cells_identical"]
    facts["refusal_identical"] = engine_errors(green_text) == engine_errors(other_text)
    ok &= facts["refusal_identical"]
    green_ledger, other_ledger = ledger(green_text), ledger(other_text)
    facts["ledger_identical"] = green_ledger == other_ledger and all(green_ledger[k] == 0 for k in LEDGER_KEYS)
    ok &= facts["ledger_identical"]
    green_fields, other_fields = counter_fields(green_text), counter_fields(other_text)
    facts["counter_field_set_identical"] = (green_fields is not None and other_fields is not None
                                            and sorted(green_fields) == sorted(other_fields))
    ok &= facts["counter_field_set_identical"]
    differing = sorted(k for k in green_fields if green_fields[k] != other_fields[k]) if green_fields and other_fields else []
    facts["differing_counter_fields"] = {k: [green_fields[k], other_fields[k]] for k in differing}
    facts["differing_field_count"] = len(differing)
    facts["allowlist"] = sorted(allowed)
    facts["within_allowlist"] = set(differing) <= set(allowed)
    ok &= facts["within_allowlist"]
    if green_fields and other_fields and {"slot_alloc", "slot_return_carved"} <= set(green_fields):
        signature = {int(f["slot_alloc"]) - 3 * int(f["slot_return_carved"]) for f in (green_fields, other_fields)}
        facts["alloc_minus_3x_return_carved"] = sorted(signature)
        facts["spin_signature_holds"] = len(signature) == 1
        ok &= facts["spin_signature_holds"]
    facts["ok"] = bool(ok)
    return bool(ok), facts


def main():
    checks = {}
    facts = {}
    # The green baselines come from the ARCHIVE, not from logs/development: those files are regenerated by every
    # run (the determinism control alone re-ran this scene six times), so reading them here would compare against
    # whatever ran last instead of against the accepted green.
    green_report = json.loads((ARCH / "p5331-csharp-reference.json").read_text())
    # The --import steps carry no assembly digest, so pick the build step by name instead of indexing steps[-1].
    build_step = next(s for s in green_report["steps"] if s["step"].startswith("dotnet build"))
    green_assembly = build_step["assembly_sha256"]
    green_cs_log = (ARCH / "p5331-cs-green-scene.log").read_bytes()
    green_kt_log = (ARCH / "p5331-kt-green-scene.log").read_bytes()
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
    patterns = pinned_patterns()
    facts["pinned_patterns"] = patterns
    facts["shared_line_count"] = len(green_cs_probe["same_lines"])
    facts["green_probe_count"] = len(green_report["probes"])
    facts["green_total_same"] = sum(len(p["same_lines"]) for p in green_report["probes"])

    cs_only = green_cs_probe["csharp_only_lines"]
    kt_only = green_cs_probe["kotlin_only_lines"]
    same = green_cs_probe["same_lines"]
    checks["green_both_passed"] = green_cs_probe["csharp_passed"] and green_cs_probe["kotlin_passed"]
    checks["green_fourteen_lines_printed"] = len(prefixed(green_kt_text)) == len(GREEN_LINES)
    checks["green_all_lines_printed"] = all(any(l.startswith(t) for l in prefixed(green_kt_text)) for t in GREEN_LINES)
    checks["green_thirteen_shared_lines"] = len(same) == 13
    checks["green_progress_not_shared"] = not [l for l in same if l.startswith(DIFFERENCE_HEAD)]
    checks["green_cs_only_is_progress"] = len(cs_only) == 1 and cs_only[0].startswith(DIFFERENCE_HEAD)
    checks["green_kt_only_is_progress"] = len(kt_only) == 1 and kt_only[0].startswith(DIFFERENCE_HEAD)
    checks["green_difference_same_fields"] = (len(cs_only) == 1 and len(kt_only) == 1
                                              and fields(cs_only[0]) == fields(kt_only[0]) == DIFFERENCE_FIELDS)
    checks["green_difference_really_differs"] = len(cs_only) == 1 and len(kt_only) == 1 and cs_only[0] != kt_only[0]
    checks["green_difference_both_loaded"] = (len(cs_only) == 1 and len(kt_only) == 1
                                              and cs_only[0].endswith("loaded=true")
                                              and kt_only[0].endswith("loaded=true"))
    checks["green_status_is_shared"] = line_with(same, "THR_STATUS ") == "THR_STATUS loaded=true value=true"
    checks["green_enum_is_shared"] = line_with(same, "THR_ENUM ") == (
        "THR_ENUM invalid=true progress=true failed=true loaded=true")
    checks["green_get_all_true"] = line_with(prefixed(green_kt_text), "THR_GET ") == GREEN_GET
    checks["green_cs_get_identical"] = line_with(prefixed(green_cs_text), "THR_GET ") == GREEN_GET
    checks["green_cs_two_engine_errors"] = len(green_cs_errors) == 2
    checks["green_kt_two_engine_errors"] = len(green_kt_errors) == 2
    checks["green_both_sides_same_refusal"] = green_cs_errors == green_kt_errors
    checks["green_release_count_two"] = dev.RELEASE_ERROR_LINES[SCENE] == 2
    checks["green_refusal_pinned_both_sides"] = (refusal_bijection(patterns, green_kt_errors)
                                                 and refusal_bijection(patterns, green_cs_errors))
    checks["green_kt_ledger_clean"] = all(green_kt_ledger[k] == 0 for k in LEDGER_KEYS)

    # ---- the allow-list is the control's measurement, not a guess -----------------------------------------
    control = json.loads(CONTROL_JSON.read_text())
    kt_control = control["kotlin"][SCENE]
    allowed = set(kt_control["varying_counter_fields"])
    facts["control_runs"] = {k: v["runs"] for k, v in control["kotlin"].items()}
    facts["control_runs"]["csharp_" + SCENE] = control["csharp"][SCENE]["runs"]
    facts["control_varying_fields"] = sorted(allowed)
    facts["control_varying_values"] = kt_control["varying_counter_fields"]
    facts["control_spin_signature"] = kt_control["alloc_minus_3x_return_carved"]
    checks["control_all_exit0"] = all(e == 0 for e in kt_control["exit_codes"])
    checks["control_cells_identical"] = kt_control["cells_identical"]
    checks["control_gated_all_zero"] = kt_control["gated_all_zero"]
    checks["control_spin_signature_single"] = len(kt_control["alloc_minus_3x_return_carved"]) == 1
    checks["control_alloc_equals_destroyed"] = kt_control["alloc_equals_destroyed"]
    # The three facts that attribute ref_destroy to pre-existing threaded loading rather than to this driver:
    # the committed threaded_load varies too, in ref_destroy ALONE, with its slot counters constant — so the
    # variance neither comes from this driver nor from its spin. The non-threaded scene does not vary at all.
    checks["control_preexisting_threaded_load_varies"] = not control["kotlin"]["threaded_load"]["byte_identical"]
    checks["control_preexisting_varies_only_ref_destroy"] = sorted(
        control["kotlin"]["threaded_load"]["varying_counter_fields"]) == ["ref_destroy"]
    checks["control_preexisting_slots_constant"] = (
        len(control["kotlin"]["threaded_load"]["slot_alloc_values"]) == 1
        and len(control["kotlin"]["threaded_load"]["slot_return_carved_values"]) == 1)
    checks["control_nonthreaded_byte_identical"] = control["kotlin"]["fileio_probe"]["byte_identical"]
    checks["control_csharp_byte_identical"] = control["csharp"][SCENE]["byte_identical"]

    # ---- the comparator must refuse each named sabotage, and accept only the measured variance -------------
    green_counters = counter_fields(green_kt_text)
    green_alloc, green_carved = int(green_counters["slot_alloc"]), int(green_counters["slot_return_carved"])
    accept_case = with_field(with_field(green_kt_text, "slot_alloc", str(green_alloc + 3)),
                             "slot_return_carved", str(green_carved + 1))
    accept_case = with_field(accept_case, "ref_destroy", str(int(green_counters["ref_destroy"]) + 1))
    sabotage = {
        "gated_key": with_field(green_kt_text, "pending_release", "1"),
        "unlisted_field": with_field(green_kt_text, "table_hits", "15"),
        "cell_value": green_kt_text.replace(GREEN_GET, MUTATED_GET),
        "refusal_wording": green_kt_text.replace("Cannot open file", "Cannot open fileX"),
        "deleted_cell": "\n".join(l for l in green_kt_text.splitlines() if not l.startswith("THR_SPIN ")),
        "broken_spin_signature": with_field(green_kt_text, "slot_alloc", str(green_alloc + 1)),
    }
    for name, text in sabotage.items():
        checks[f"variance_refuses_{name}"] = not scene_variance(green_kt_text, text, allowed)[0]
    checks["variance_accepts_measured_variance"] = scene_variance(green_kt_text, accept_case, allowed)[0]
    checks["variance_accepts_identical"] = scene_variance(green_kt_text, green_kt_text, allowed)[0]
    facts["variance_sabotage_cases"] = sorted(sabotage)

    originals = {p: p.read_bytes() for p in (CS_SRC, KT_SRC, KT_MIRROR)}
    # The green Kotlin build was already run and archived by the caller; read it rather than overwrite it.
    green_rc, green_hash = archived_build("p5331-kt-green-build.log")
    earlier_rc, earlier_hash = archived_build("p5331-build2.log")
    checks["kt_green_build_ok"] = green_rc == 0 and green_hash is not None
    checks["kt_green_hash_reproduced"] = green_hash == earlier_hash and earlier_rc == 0
    facts["kt_green_hash"] = green_hash
    facts["kt_green_hash_earlier_build"] = earlier_hash

    binary, _ = H.unpack(green_report["provenance"])
    env = H.dotnet_env()

    try:
        # ---- mutate all three sources -------------------------------------------------------------------
        cs_text = CS_SRC.read_text()
        assert cs_text.count(CS_GREEN) == 1, "the C# name comparison moved; update the mutation"
        CS_SRC.write_text(cs_text.replace(CS_GREEN, CS_NEG))
        for path in (KT_SRC, KT_MIRROR):
            text = path.read_text()
            assert text.count(KT_GREEN) == 1, f"{path}: the Kotlin name comparison moved; update the mutation"
            path.write_text(text.replace(KT_GREEN, KT_NEG))

        # ---- C# negative --------------------------------------------------------------------------------
        project, _ = H.prepare_project(binary)
        neg_build = build_cs(project, env, ARCH / "p5331-negative-build.log")
        facts["negative_build"] = neg_build
        checks["cs_neg_build_exit0"] = neg_build["exit"] == 0
        checks["cs_neg_build_clean"] = neg_build["warnings"] == 0 and neg_build["errors"] == 0
        checks["cs_neg_assembly_changed"] = neg_build["assembly_sha256"] != green_assembly
        code, out, secs = run_cs(binary, project, env, ARCH / "p5331-negative-run.log")
        (ARCH / "p5331-negative-cs-console.log").write_text(out)
        facts["negative_run"] = {"exit": code, "seconds": secs}
        lines = prefixed(out)
        fails = [l for l in lines if l.startswith("THR_FAIL")]
        checks["cs_neg_run_exit1"] = code == 1
        checks["cs_neg_failures1"] = f"{PREFIX}RESULT failures=1" in lines
        checks["cs_neg_exactly_one_fail"] = len(fails) == 1
        checks["cs_neg_fail_is_target"] = len(fails) == 1 and TARGET_FAIL in fails[0]
        checks["cs_neg_mutation_visible"] = line_with(lines, "THR_GET ") == MUTATED_GET
        checks["cs_neg_other_cells_unchanged"] = only_addition(other_cells(lines), other_cells(prefixed(green_cs_text)),
                                                               fails[0] if fails else None)
        checks["cs_neg_all_lines_printed"] = all(any(l.startswith(t) for l in lines) for t in GREEN_LINES)
        checks["cs_neg_refusal_unchanged"] = engine_errors(out) == green_cs_errors
        checks["cs_neg_difference_unchanged"] = line_with(lines, DIFFERENCE_HEAD) == (cs_only[0] if cs_only else None)
        checks["cs_neg_no_crash"] = "handle_crash" not in out and "SIGSEGV" not in out
        facts["cs_neg_fail_line"] = fails[0] if fails else None
        facts["cs_neg_get_line"] = line_with(lines, "THR_GET ")
        facts["cs_neg_engine_errors"] = engine_errors(out)

        # ---- Kotlin negative ----------------------------------------------------------------------------
        rc, neg_hash, _ = build_kt(ARCH / "p5331-kt-negative-build.log")
        checks["kt_neg_build_ok"] = rc == 0 and neg_hash is not None and neg_hash != green_hash
        facts["kt_negative_hash"] = neg_hash
        error = run_kt()
        kt_out = (H.LOGS / f"{KLOG}.log").read_text()
        (ARCH / "p5331-kt-negative-scene.log").write_text(kt_out)
        facts["kt_negative_error"] = error
        kt_lines = prefixed(kt_out)
        kt_fails = [l for l in kt_lines if l.startswith("THR_FAIL")]
        checks["kt_neg_run_refused"] = error is not None
        checks["kt_neg_exit1"] = error is not None and "exit 1" in error
        checks["kt_neg_failures1"] = f"{PREFIX}RESULT failures=1" in kt_lines
        checks["kt_neg_exactly_one_fail"] = len(kt_fails) == 1
        checks["kt_neg_fail_is_target"] = len(kt_fails) == 1 and TARGET_FAIL in kt_fails[0]
        checks["kt_neg_mutation_visible"] = line_with(kt_lines, "THR_GET ") == MUTATED_GET
        checks["kt_neg_other_cells_unchanged"] = only_addition(other_cells(kt_lines), other_cells(prefixed(green_kt_text)),
                                                               kt_fails[0] if kt_fails else None)
        checks["kt_neg_all_lines_printed"] = all(any(l.startswith(t) for l in kt_lines) for t in GREEN_LINES)
        checks["kt_neg_refusal_unchanged"] = engine_errors(kt_out) == green_kt_errors
        checks["kt_neg_difference_unchanged"] = line_with(kt_lines, DIFFERENCE_HEAD) == (kt_only[0] if kt_only else None)
        checks["kt_neg_no_crash"] = "handle_crash" not in kt_out and "SIGSEGV" not in kt_out
        tail = ledger(kt_out)
        checks["kt_neg_ledger_clean"] = all(tail[k] == 0 for k in LEDGER_KEYS)
        checks["kt_neg_ledger_unchanged"] = tail == green_kt_ledger
        facts["kt_neg_fail_line"] = kt_fails[0] if kt_fails else None
        facts["kt_neg_get_line"] = line_with(kt_lines, "THR_GET ")
        facts["kt_neg_scene_bytes"] = len(kt_out.encode())
        facts["kt_neg_ledger"] = tail
        facts["kt_neg_engine_errors"] = engine_errors(kt_out)
        checks["neg_both_sides_same_fail"] = facts["cs_neg_fail_line"] == facts["kt_neg_fail_line"]
        checks["neg_both_sides_same_get"] = facts["cs_neg_get_line"] == facts["kt_neg_get_line"]

        # ---- restore and rebuild ------------------------------------------------------------------------
        for path, blob in originals.items():
            path.write_bytes(blob)
            os.utime(path, None)  # dotnet skips CoreCompile when the timestamp says nothing changed
        checks["sources_restored"] = all(p.read_bytes() == blob for p, blob in originals.items())

        project, _ = H.prepare_project(binary)
        restore_build = build_cs(project, env, ARCH / "p5331-negative-restore-build.log")
        facts["negative_restore_build"] = restore_build
        checks["cs_restore_build_exit0"] = restore_build["exit"] == 0
        checks["cs_restore_assembly_identical"] = restore_build["assembly_sha256"] == green_assembly
        code, out, _ = run_cs(binary, project, env, ARCH / "p5331-negative-restore-run.log")
        checks["cs_restore_run_exit0"] = code == 0 and f"{PREFIX}RESULT failures=0" in prefixed(out)
        checks["cs_restore_scene_identical"] = (ARCH / "p5331-negative-restore-run.log").read_bytes() == green_cs_log

        rc, restore_hash, _ = build_kt(ARCH / "p5331-kt-restore-build.log")
        facts["kt_restore_hash"] = restore_hash
        facts["kt_restore_error"] = run_kt()
        kt_restore = (H.LOGS / f"{KLOG}.log").read_bytes()
        (ARCH / "p5331-kt-restore-scene.log").write_bytes(kt_restore)
        checks["kt_restore_hash_back"] = rc == 0 and restore_hash == green_hash
        checks["kt_restore_run_passed"] = facts["kt_restore_error"] is None
        # Not a whole-log byte compare: the control measured that this scene's raw allocator counters do not
        # reproduce byte-for-byte. The criterion, the refusal, the gated ledger and the field set do, and any
        # remaining difference must be one of the four fields the control named. See scene_variance.
        restore_ok, restore_facts = scene_variance(green_kt_text, kt_restore.decode(), allowed)
        facts["kt_restore_variance"] = restore_facts
        facts["kt_restore_byte_identical"] = kt_restore == green_kt_log
        checks["kt_restore_criterion_identical"] = restore_facts["cells_identical"] and restore_facts["refusal_identical"]
        checks["kt_restore_ledger_identical"] = restore_facts["ledger_identical"]
        checks["kt_restore_variance_within_measured_allowlist"] = restore_ok
        checks["mirrors_equal"] = KT_MIRROR.read_bytes() == KT_SRC.read_bytes()
    finally:
        for path, blob in originals.items():
            if path.read_bytes() != blob:
                path.write_bytes(blob)

    report = {"mutation": "ThreadedStore.kotlin_get() compares the collected resource's name for INEQUALITY instead "
                          "of equality (both languages); `name` is a driver-supplied parameter, the flip is on an "
                          "exact string comparison, and every other field of the collection cell stays correct",
              "checks": checks, "facts": facts, "all_ok": all(checks.values()), "check_count": len(checks)}
    (ARCH / "p5331-negative.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    for name, ok in checks.items():
        print(("ok   " if ok else "FAIL ") + name)
    print(f"NEGATIVE_CHECKS {sum(checks.values())}/{len(checks)} all_ok={report['all_ok']}")
    print("GREEN_ASSEMBLY " + str(green_assembly))
    print("GREEN_HASH_RESTORED " + str(facts.get("kt_restore_hash")))
    return 0 if report["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())