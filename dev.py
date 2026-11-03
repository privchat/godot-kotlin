#!/usr/bin/env python3
"""Build, deploy, run and verify the development preview without extra Python dependencies."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
BINDING = ROOT / "binding"
PROJECT = ROOT / "test-project"
ENGINE = ROOT / "tools/Godot.app/Contents/MacOS/Godot"
BUILT = BINDING / "build/bin/macosArm64/debugShared/libgodot_kotlin_binding.dylib"
DEPLOYED = PROJECT / "addons/godot-kotlin/bin/debug" / BUILT.name
LIB_NAME = BUILT.name
LOGS = ROOT / "logs/development"

# #32: what each leak case leaves behind, counted by the engine itself on the way out —
# (ObjectDB instances, resources still in use, rendering RIDs).
LEAK_RESIDUE = {
    "none": (0, 0, 0),
    "plain": (1, 0, 1),
    "kotlin": (1, 0, 1),
    "instance": (2, 1, 1),
    "reference": (3, 1, 1),
    "closure": (2, 1, 1),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def execute(command, name, *, env=None, timeout=180):
    LOGS.mkdir(parents=True, exist_ok=True)
    log = LOGS / (name + ".log")
    try:
        result = subprocess.run(command, cwd=ROOT, env=env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        output = exc.stdout or b""
        log.write_text(output.decode(errors="replace") if isinstance(output, bytes) else output)
        raise RuntimeError(f"{name}: timed out; see {log}") from exc
    log.write_text("\n".join(line.rstrip() for line in result.stdout.splitlines()) + f"\nDEVELOPMENT_EXIT_CODE={result.returncode}\n")
    if result.returncode:
        print(result.stdout[-8000:])
        raise RuntimeError(f"{name}: exit {result.returncode}; see {log}")
    return result.stdout


def ensure_editor_import():
    """Run Godot in editor mode once to import the extension and build the .godot cache.

    On a clean copy of the project (no .godot/ directory), headless Godot cannot discover the Kotlin
    extension because the extension_list.cfg and global_script_class_cache.cfg have not been generated yet.
    Running the editor once triggers the import, which writes those files and makes the extension available
    to subsequent headless runs. This is idempotent: if the cache already exists, the editor run is fast
    and changes nothing.
    """
    godot_dir = PROJECT / ".godot"
    extension_list = godot_dir / "extension_list.cfg"
    if extension_list.exists():
        return  # Cache already built
    print("First run detected: importing extension with editor...")
    result = subprocess.run(
        [str(ENGINE), "-e", "--headless", "--path", str(PROJECT), "--quit"],
        capture_output=True, text=True, timeout=60
    )
    if result.returncode != 0:
        print(f"Editor import stderr: {result.stderr}")
        raise RuntimeError(f"Editor import failed with exit {result.returncode}")
    if not extension_list.exists():
        raise RuntimeError("Editor run completed but extension_list.cfg was not created")
    print("Editor import complete: extension cache built")


def java_env():
    env = os.environ.copy()
    fallback = Path("/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home")
    if not env.get("JAVA_HOME") and fallback.exists():
        env["JAVA_HOME"] = str(fallback)
    return env


def build(release=False):
    """Compile and deploy one variant, then prove the project loads exactly what Gradle produced.

    The two variants are not two names for one file: `.gdextension` carries `macos.debug.arm64` and
    `macos.release.arm64`, and the library selected at runtime is whichever entry's tags all match
    `OS::has_feature` with the longest tag list (core/extension/gdextension_library_loader.cpp:83-115, :295),
    so a debug product and a release product load different bytes. Each variant therefore gets its own
    deployment manifest — `debug_uuid` / `release_uuid` — and the export pass compares its product against
    the one for its own variant.
    """
    task = "deployReleaseMacos" if release else "deployDebugMacos"
    built = RELEASE_BUILT if release else BUILT
    deployed = RELEASE_DEPLOYED if release else DEPLOYED
    uuid_key = "release_uuid" if release else "debug_uuid"
    manifest_name = "deployment-release.json" if release else "deployment.json"
    # Replacing an inode already mapped into Godot is not a reload strategy.
    if deployed.exists():
        lsof = shutil.which("lsof") or "/usr/sbin/lsof"
        busy = subprocess.run([lsof, "-t", str(deployed)], text=True, capture_output=True)
        if busy.stdout.strip():
            raise RuntimeError("Godot is using the deployed library. Close that Godot process before deploying.")
        if busy.returncode not in (0, 1):
            raise RuntimeError("Could not check whether Godot is using the deployed library: " + busy.stderr)
    env = java_env()
    # The deployment task's source-copy dependency also waits for a successful link.
    execute([str(BINDING / "gradlew"), "-p", str(BINDING), "--console=plain", task],
            "build-release" if release else "build", env=env, timeout=900)
    if digest(built) != digest(deployed):
        raise RuntimeError(f"Deployed {task} dylib differs from the build output")
    sources = BINDING / "src/scripts/kotlin"
    originals = {p.name: digest(p) for p in sources.glob("*.kt")}
    copies = {p.name: digest(p) for p in (PROJECT / "scripts").glob("*.kt")}
    if originals != copies:
        raise RuntimeError("Deployed Kotlin sources differ from build inputs")
    uuid_tool = "/usr/bin/dwarfdump"
    dsym = Path(str(deployed) + ".dSYM")
    lib_uuid = subprocess.check_output([uuid_tool, "--uuid", str(deployed)], text=True).split()[1]
    sym_uuid = subprocess.check_output([uuid_tool, "--uuid", str(dsym)], text=True).split()[1]
    if lib_uuid != sym_uuid:
        raise RuntimeError("dSYM UUID differs from the deployed dylib")
    manifest = {"dylib_sha256": digest(deployed), uuid_key: lib_uuid, "scripts": originals}
    (LOGS / manifest_name).write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"{'Release' if release else 'Build'} and deployment verified:", manifest["dylib_sha256"][:16])
    if not release:
        # Only the debug library is ever what the editor loads (`debug` is a feature of the editor binary), so
        # the extension cache the first editor run builds belongs to the debug variant and re-running it after
        # a release deploy would import nothing new.
        ensure_editor_import()


def run_scene(scene, name, *, manual=False, expected=None, extra_env=None, residue=None):
    env = os.environ.copy()
    env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
    env.update(extra_env or {})
    if manual:
        env["GODOT_KOTLIN_MANUAL_LOADER"] = "1"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT), "--quit-after", "600",
                      "res://scene/" + scene + ".tscn"], name, env=env, timeout=60)
    validate_scene_output(scene, name, output, expected=expected, extra_env=extra_env, residue=residue)


def validate_scene_output(scene, name, output, *, expected=None, extra_env=None, residue=None, error_lines=None):
    if expected and expected not in output:
        raise RuntimeError(f"{name}: missing success marker {expected!r}")
    failure = (r"failures=[1-9]\d*|"
               r"(?:PHASE\w+|AUTOMATIC_LOADER|CREATION\w+|OWNERSHIP|TYPED_NODE|PREVIEW|THREADED|FAULT|DEFECT|"
               r"REFCOUNT|CLOSURE|CALLABLE|STRESS|THREADREF|ARRAY|OBJLIST|BOUNDARY|MEMBER|LEAK|EXPORT|API|SYNTAX|SOURCELESS)_FAIL|ERROR: automatic")
    if residue is None:
        failure = r"Leaked instance|leaked at exit|" + failure
    elif re.search(r"Leaked instance", output):
        raise RuntimeError(f"{name}: the engine named a leaked instance, which the leak case did not ask for")
    if re.search(failure, output):
        raise RuntimeError(f"{name}: failed checks or leaked objects; see {LOGS / (name + '.log')}")
    expected_errors = {
        "phase1b": [r"Cannot get class 'NativeNode2D'", r"Class 'NativeNode2D' can only be instantiated by editor", r"Class type: 'NativeNode2D' is not instantiable"],
        "phase1c": [r"A script language with extension 'kt' is already registered"],
        "phase1f": [r"No loader found for resource: res://scripts/player\.kt", r"Error loading resource: 'res://scripts/player\.kt'"],
        "phase1g": [r"Resource file not found: res://scene/Main\.tscn\.ignore", r"Error loading resource: 'res://scene/Main\.tscn\.ignore'",
                     r"No loader found for resource: res://scripts/player\.kt", r"Error loading resource: 'res://scripts/player\.kt'"],
        "phase1h": [r"Invalid type in function 'kotlin_bump .*Cannot convert argument 2 from String to int",
                     r"Invalid call to function 'kotlin_bump .*Expected 1 argument", r"Invalid call to function 'kotlin_ping .*Expected 0 argument",
                     r"Invalid call\. Nonexistent function 'kotlin_no_such_method"],
        "phase1j": [r"Error calling from signal 'kotlin_damaged'.*Method expected 0 argument", r"Error calling deferred method: 'Node2D::_get_property_warning'.*Method expected 1 argument"],
        "phase1l": [r"Error loading resource: 'res://scripts/stray_unknown\.kt'", r"Failed loading resource: res://scripts/stray_unknown\.kt"],
        "creation_smoke": [r"Cannot get class 'NoSuchKotlinClass'",
                           r"Invalid type in function 'kotlin_take_(node|any) \(via call\)"],
        "ownership_smoke": [r"Error calling deferred method: 'Node2D\(player\.kt\)::kotlin_use_captured': Method not found"],
        "fault_probe": [r"Invalid call\. Nonexistent function 'kotlin_(state|ping) \(via call\)' in base 'Node2D \(fault_probe\.kt\)'"],
        "refcount_probe": [r"Invalid type in function 'kotlin_(take_node|count) \(via call\)"],
        # A-h hands nine arguments the container boundary refuses. Each one is the engine reporting a refusal we
        # asked for; the wording for an ARRAY/DICTIONARY-vs-ARRAY miss is gdscript_vm.cpp:138-143's own.
        "array_probe": [r"Invalid type in function 'kotlin_\w+ \(via call\)'"],
        # F hands five element mismatches and G hands an array holding a freed node. Both are refusals the driver
        # asks for; the wording is GDScript's `_get_call_error` again, and J's refused *return* prints nothing.
        "object_list_probe": [r"Invalid type in function 'kotlin_\w+ \(via call\)'"],
        # D hands an INT to a StringName parameter, H three element/key misses, I three typed arrays whose element
        # fails the class test. M then asks a name getter for an INT *inside* a closure, which raises at the boundary
        # and is reported by `emit_signalp`. All are refusals this driver asks for.
        "boundary_probe": [r"Invalid type in function 'kotlin_\w+ \(via call\)'",
                           r"Error calling from signal 'gd_\w+' to callable"],
        # The leak cases leave a `Script` pinned by the instance that never got its siFree, so the engine
        # reports one resource still in use. `residue` below pins the count, so listing it here cannot hide a
        # wrong number.
        "leak_probe": [r"\d+ resources? still in use at exit"],
        # G deliberately faults a connected closure twice — wrong arity, then a handler that throws — and H
        # connects a signal that does not exist. Each one is the engine reporting a refusal it made itself.
        "closure_probe": [r"Error calling from signal 'kotlin_damaged' to callable",
                          r"Attempt to connect nonexistent signal 'no_such_signal'"],
        # D hands an INT where the table declares a `Callable`; K calls a handout whose owner already died, which
        # `Callable::callp` refuses before the function pointer (core/variant/callable.cpp:51-58). Both wordings
        # are GDScript's `_get_call_error` (modules/gdscript/gdscript_vm.cpp:121-152).
        "callable_probe": [r"Invalid type in function 'kotlin_fire \(via call\)'",
                           r"Attempt to call function '<CallableCustom> \(Callable\)' on a null instance"],
        # F asks a typed getter for the wrong shape and G1 emits zero arguments at a legacy closure. Each refusal is
        # raised in Kotlin, and `emit_signalp` reports the callable that answered an error.
        "signal_args_probe": [r"Error calling from signal 'gd_\w+' to callable"],
        # B2 asks for exactly five refusals, one per case: H hands an argument to a zero-argument handle and a
        # StringName where the table declares int; K calls and connects through a handle whose object was freed
        # (the engine's own answers — gdscript's null-instance wording, and `Signal::connect`'s
        # ERR_FAIL_NULL_V at core/variant/callable.cpp:543); L calls a handle whose node lost its script. The count
        # below pins that these five are the *only* error lines, so a second unexpected fault cannot pass as one.
        "member_probe": [r"Invalid call to function 'Resource\(member_store\.kt\)::kotlin_hello \(Callable\)'\. Expected 0 argument",
                         r"Invalid type in function 'Resource\(member_store\.kt\)::kotlin_add \(Callable\)'",
                         r"Attempt to call function 'null::kotlin_hello \(Callable\)' on a null instance",
                         r'Parameter "obj" is null',
                         r"Invalid call\. Nonexistent function 'Node2D::kotlin_hello \(Callable\)'"],
        # G leaves a Kotlin field pointing at a dead object and then reads through it, which is the documented raise
        # at the call boundary. It is issued deferred precisely so the driver survives the refusal, and the deferred
        # queue is what prints it; the `boundary_sites=` counter is the assertion that it happened.
        "export_probe": [r"Error calling deferred method: 'Node2D\(export_holder\.kt\)::kotlin_state': Method not found"],
        # J asks for a hash this engine has no bind for, and the engine itself prints the miss before our reader turns
        # it into "Missing Godot method". Nothing else may error: the first run of this case also carried 24
        # `Getting Variant conversion function with invalid type` lines, which were this binding asking the engine for
        # a NIL conversion function on every `void` return. The count below pins that case J's line is the only one.
        "api_probe": [r"Method 'Label\.get_text' has changed and no compatibility fallback has been provided"],
        # Case C hands eleven counts that fall outside every window under the name and case I three values the
        # declared type refuses. Each line is GDScript's `_get_call_error` for a call this driver asked for; the
        # "(via call)" ones carry an argument index one higher than the direct twin (gdscript_vm.cpp:1984) and
        # `callv` reports through `Object::callv`'s own wrapper because that wrapper keeps its `CallError` local.
        "arity_probe": [
            r"Invalid call to function 'arity_\w+( \(via call\))?' in base 'Node2D \(arity_store\.kt\)'\. Expected [12] argument",
            r"Invalid call to function 'Node2D\(arity_store\.kt\)::arity_greet \(Callable\)'\. Expected 2 argument",
            r"Error calling method from 'callv': 'Node2D\(arity_store\.kt\)::arity_plain': Method expected 1 argument",
            r"Invalid type in function 'arity_\w+( \(via call\))?' in base 'Node2D \(arity_store\.kt\)'\. Cannot convert argument [23] from (Nil|String) to int",
        ],
        # D asks for the one load the registry refuses, and the engine prints the refusal twice — `_load`'s own
        # "Failed loading resource" and `ResourceLoader`'s wrapper. The count below pins that these two are the only
        # lines, so a third failure elsewhere cannot hide behind them.
        "sourceless_probe": [r"Failed loading resource: res://scripts/no_such_script\.kt",
                             r"Error loading resource: 'res://scripts/no_such_script\.kt'"],
    }
    for line in output.splitlines():
        if re.match(r"(?:SCRIPT )?ERROR:", line) and not any(re.search(pattern, line) for pattern in expected_errors.get(scene, [])):
            raise RuntimeError(f"{name}: unexpected engine error: {line}")
    reported = len([line for line in output.splitlines() if re.match(r"(?:SCRIPT )?ERROR:", line)])
    if error_lines is not None:
        # A variant whose engine prints less gets the count it really has, and only that: `RELEASE_ERROR_LINES`
        # measures the release template scene by scene, because the debug-only `SCRIPT ERROR:` call texts
        # (`GDScriptFunction::_get_call_error`, gdscript_vm.cpp:121-176, `#ifdef DEBUG_ENABLED`) are not compiled
        # into it. The refusals themselves stay pinned by the scene's own ledger — the `_check` cases, `failures=0`,
        # `PROBE_CLEANUP` and `probe-result.json` — and every line that does print by `expected_errors` above.
        if reported != error_lines:
            raise RuntimeError(f"{name}: {reported} engine error lines, expected the {error_lines} this variant prints")
    elif scene == "member_probe":
        if reported != 5:
            raise RuntimeError(f"{name}: {reported} refusal lines, expected the five the cases ask for")
    elif scene == "arity_probe":
        # Eleven arity refusals plus three value refusals, one engine line each — the count is what makes the
        # whitelist above say "the cases ran" rather than "a refusal of some kind happened somewhere".
        if reported != 14:
            raise RuntimeError(f"{name}: {reported} refusal lines, expected the fourteen the cases ask for")
    elif scene == "sourceless_probe":
        # Exactly the two lines the refused path asks for. A registered path that fell into the refusal branch would
        # add its own pair here, which is what makes this more than a whitelist.
        if reported != 2:
            raise RuntimeError(f"{name}: {reported} engine error lines, expected the two the refused path asks for")
    elif scene == "api_probe":
        # Case J's engine line is the only error this scene may print.
        if reported != 1:
            raise RuntimeError(f"{name}: {reported} engine error lines, expected the one case J asks for")
    if scene == "api_probe":
        # B4's cross-check: the running binary prints the surface its own generated table carries, and that line has
        # to be the surface `:generateEngineApi` wrote into the coverage report. A dylib built from one table and
        # tested against another is the failure this batch would rather not discover by reading two files. It runs in
        # every variant: the table is compiled in, so the release dylib is a second target for the same claim.
        stats = re.search(r"API_STATS=classes=(\d+) methods=(\d+) properties=(\d+) skipped=(\d+)", output)
        if stats is None:
            raise RuntimeError(f"{name}: the binary printed no API_STATS line")
        totals = json.loads((LOGS / "api-coverage.json").read_text())["totals"]
        expected_stats = (str(totals["classes"]), str(totals["methodsGenerated"]),
                          str(totals["propertiesGenerated"]),
                          str(totals["methodsSkipped"] + totals["propertiesSkipped"]))
        if stats.groups() != expected_stats:
            raise RuntimeError(f"{name}: the binary reports classes={stats.group(1)} methods={stats.group(2)} "
                               f"properties={stats.group(3)} skipped={stats.group(4)} but api-coverage.json "
                               f"says {' '.join(expected_stats)} — rebuild the dylib from the current table")
    if residue is not None:
        # The leak case is only worth running if the engine says out loud how much it is holding. Each count is
        # read from the shutdown report itself, and a case that reports nothing must report exactly nothing.
        objects, resources, rids = residue
        reported = re.search(r"WARNING: (\d+) ObjectDB instances? (?:was|were) leaked at exit", output)
        if (objects > 0) != (reported is not None) or (reported and int(reported.group(1)) != objects):
            raise RuntimeError(f"{name}: engine reported {reported and reported.group(1)} leaked instances, expected {objects}")
        held = [int(n) for n in re.findall(r"ERROR: (\d+) resources? still in use at exit", output)]
        if sum(held) != resources:
            raise RuntimeError(f"{name}: engine reported {sum(held)} resources still in use, expected {resources}")
        leaked_rids = [int(n) for n in re.findall(r'WARNING: (\d+) RID of type "\w+" was leaked', output)]
        if sum(leaked_rids) != rids:
            raise RuntimeError(f"{name}: rendering reported {sum(leaked_rids)} leaked RIDs, expected {rids}")
    if scene == "ownership_smoke" and not re.search(r"Kotlin script Player\.kotlin_use_captured failed: Godot object \d+ is no longer alive", output):
        raise RuntimeError("Missing destroyed-object diagnostic in ownership test")
    if scene == "fault_probe":
        # The counters say a guard fired; the diagnostic is what a developer reads. Each armed mode drives a
        # known number of faults, so the report lines are counted rather than sampled. The guard answer at a
        # method boundary makes GDScript print "Invalid call" and abort its own frame, so a missing
        # FAULT_STATE line means the case function died before its assertions — a pass with no assertions in it.
        armed = (extra_env or {}).get("GODOT_KOTLIN_FAULT", "")
        expected_reports = {"": 0, "1": 1, "2": 2, "3": 2}[armed]
        reported = len(re.findall(r"\[godot-kotlin\] Kotlin script FaultProbe\.\S+ failed: \S", output))
        if reported != expected_reports:
            raise RuntimeError(f"{name}: {reported} boundary diagnostics, expected {expected_reports} with GODOT_KOTLIN_FAULT={armed!r}")
        if "FAULT_STATE=" not in output:
            raise RuntimeError(f"{name}: the case function aborted before its assertions (GODOT_KOTLIN_FAULT={armed!r})")
        tail_boundary = re.search(r"FAULT_TAIL_STATE=.*?boundary=(\d+)", output)
        if tail_boundary is None or int(tail_boundary.group(1)) != expected_reports:
            raise RuntimeError(f"{name}: boundary counter at exit is {tail_boundary and tail_boundary.group(1)}, expected {expected_reports}")
    if scene == "closure_probe":
        # The closure fault has to reach the developer as a line, not only as a counter: the guard site is the
        # signal name, so a throwing handler points at `Callable.kotlin_damaged` rather than at nothing.
        reported = len(re.findall(r"\[godot-kotlin\] Kotlin script Callable\.\S+ failed: ", output))
        if reported != 1:
            raise RuntimeError(f"{name}: {reported} closure fault diagnostics, expected 1")
    print(name + ": passed")


def verify_failed_build(*, type_error=False):
    source = BINDING / "src/scripts/kotlin/player.kt"
    original = source.read_bytes()
    before = {str(p.relative_to(PROJECT)): digest(p) for p in PROJECT.rglob("*")
              if p.is_file() and (p == DEPLOYED or p.suffix == ".kt")}
    try:
        text = original.decode()
        bad_value = "position" if type_error else "missingBuildVerificationSymbol"
        changed = text.replace('fun kotlin_ping(): String = "pong"',
                               'fun kotlin_ping(): String = ' + bad_value, 1)
        if changed == text:
            raise RuntimeError("Could not locate the deliberate compiler-error insertion point")
        source.write_text(changed)
        result = subprocess.run([sys.executable, str(ROOT / "dev.py"), "build"], cwd=ROOT,
                                text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900)
        prefix = "expected-type-error" if type_error else "expected-compiler-error"
        (LOGS / (prefix + "-driver.log")).write_text(result.stdout)
        shutil.copyfile(LOGS / "build.log", LOGS / (prefix + ".log"))
        if result.returncode == 0 or not re.search(r"player\.kt:\d+:\d+", result.stdout):
            raise RuntimeError("Compiler failure did not propagate with a user-source file/line")
        after = {str(p.relative_to(PROJECT)): digest(p) for p in PROJECT.rglob("*")
                 if p.is_file() and (p == DEPLOYED or p.suffix == ".kt")}
        if before != after:
            raise RuntimeError("A failed compilation modified the deployed library or Kotlin sources")
        print(prefix + ": rejected with file/line; deployed version unchanged")
    finally:
        source.write_bytes(original)
    build()


# --- #50: the generator's refusal list, measured -----------------------------------------------------------

SCRIPT_SOURCES = BINDING / "src/scripts/kotlin"

# The imports every case file carries, whether it uses them or not: an unused import is a warning in Kotlin and a
# refusal in this generator would be a bug in the wrong file.
CASE_HEADER = (
    "package test.project\n\n"
    "import godot.scripting.Export\n"
    "import godot.scripting.GodotScript\n"
    "import godot.scripting.Signal\n\n"
)

# (case, file body, phrase the refusal has to carry[, companion files the case derives its chain from]).
#
# Each phrase is matched inside a single output line, so Gradle cannot satisfy it by accident and the line it names
# is the line the developer has to edit. The phrases quote the rule, not the failure: `is required after a defaulted
# one` tells you what to change, "BUILD FAILED" does not.
#
# A chain case writes **two** files, because "is this base usable?" is a question about more than one file: the
# case body is the subclass and the companions are the ancestors it names. The refusal may legitimately be reported
# at any of them, so the assertion below matches the message against every file the case wrote — and the digest
# guard covers all of them, since a companion that got as far as a table would show up in the deployed sources.
#
# These are the declarations the mount contract cannot express today. Each one is the engine's rule rather than a
# scanner's (an `Object`-typed export and a container of `StringName` are refused by GDScript's parser too). The
# arity pair #50 deferred — a default argument value and an overload distinguished only by arity — is implemented in
# #52, so the cases below are the *boundary* of those two shapes: a default that is not trailing, not literal, or
# not fillable at all, and an overload set whose two windows a single call count reaches.
CASE_REFUSALS = [
    # `MethodBind` models a default as the trailing run of the parameter list (core/object/method_bind.h:71) and a
    # script call arrives positionally, so a required parameter after a defaulted one has no caller.
    ("default-not-trailing",
     "class TmpDefaultNotTrailing : GodotScript() {\n"
     "    fun kotlin_mid(a: Long = 1L, b: Long): Long = a + b\n"
     "}\n",
     "is required after a defaulted one"),
    # An object default would be an id the permanent method table keeps after the object is gone.
    ("default-object-type",
     "class TmpDefaultObjectType : GodotScript() {\n"
     "    fun kotlin_node(host: Node2D = null): Long = 1L\n"
     "}\n",
     "names an object"),
    ("default-container-type",
     "class TmpDefaultContainerType : GodotScript() {\n"
     "    fun kotlin_list(items: List<Long> = listOf()): Long = items.size.toLong()\n"
     "}\n",
     "names a container"),
    # `&"x"` and a callable have no literal form; `"x"` at a StringName parameter is a different Variant type.
    ("default-stringname-type",
     "class TmpDefaultStringName : GodotScript() {\n"
     "    fun kotlin_name(what: StringName = \"x\"): Long = 1L\n"
     "}\n",
     "has no literal form at all"),
    # A value that needs arithmetic, a call or interpolation to name it cannot be published with the method.
    ("default-expression",
     "class TmpDefaultExpression : GodotScript() {\n"
     "    fun kotlin_expr(a: Long = 1 + 2): Long = a\n"
     "}\n",
     "is only part of an expression"),
    ("default-interpolated",
     "class TmpDefaultInterpolated : GodotScript() {\n"
     "    fun kotlin_text(label: String = \"a$b\"): String = label\n"
     "}\n",
     "is interpolated text"),
    # The four accepted families each have exactly one literal spelling the table can publish.
    ("default-wrong-literal",
     "class TmpDefaultWrongLiteral : GodotScript() {\n"
     "    fun kotlin_flag(on: Boolean = 1L): Long = 1L\n"
     "}\n",
     "must be `true` or `false`"),
    ("default-int-as-double",
     "class TmpDefaultIntAsDouble : GodotScript() {\n"
     "    fun kotlin_scale(step: Double = 2): Double = step\n"
     "}\n",
     "must be a decimal literal"),
    # A signal is emitted, not called: `Object::emit_signalp` hands the emitter's own arguments to the connection
    # list and never consults the declaration, so there is no omission for a default to fill.
    ("default-on-signal",
     "class TmpDefaultOnSignal : GodotScript() {\n"
     "    @Signal fun kotlin_pinged(amount: Long = 3L) {\n"
     "        emitSignal(::kotlin_pinged, amount)\n"
     "    }\n"
     "}\n",
     "signal `kotlin_pinged` declares a default argument"),
    # Two windows a single call count reaches: the dispatch has a name and an argument count and nothing else.
    ("overload-windows-overlap",
     "class TmpOverloadWindowsOverlap : GodotScript() {\n"
     "    fun kotlin_win(a: Long): Long = a\n"
     "    fun kotlin_win(a: Long, b: Long = 2L): Long = a + b\n"
     "}\n",
     "`kotlin_win` is declared twice in"),
    # Kotlin allows this — the parameter *types* differ — and the engine's dispatch does not look at them, so a call
    # with one argument reaches both bodies.
    ("overload-same-arity",
     "class TmpOverloadSameArity : GodotScript() {\n"
     "    fun kotlin_both(a: Long): Long = a\n"
     "    fun kotlin_both(text: String): String = text\n"
     "}\n",
     "a call with 1 argument(s) reaches both"),
    # The same name twice over with nothing but a parameter spelling different: no dispatch decision to make, and
    # no table that can hold two entries a call cannot tell apart.
    ("overload-identical-signature",
     "class TmpOverloadIdentical : GodotScript() {\n"
     "    fun kotlin_same(a: Long): Long = a\n"
     "    fun kotlin_same(b: Long): Long = b * 2L\n"
     "}\n",
     "the two signatures are the same, which Kotlin itself refuses"),
    # The cross-file halves of the same two rules, and the one name the engine's registry keys without a package.
    ("chain-overload-windows-overlap",
     "class TmpChainOverlapChild : TmpChainOverlapRoot() {\n"
     "    fun kotlin_win(a: Long, b: Long = 2L): Long = a + b\n"
     "}\n",
     "a call with 1 argument(s) reaches both",
     [("tmp_chain_overlap_root.kt",
       "open class TmpChainOverlapRoot : GodotScript() {\n"
       "    fun kotlin_win(a: Long): Long = a\n"
       "}\n")]),
    ("override-restates-default",
     "class TmpOverrideDefaultChild : TmpOverrideDefaultRoot() {\n"
     "    override fun kotlin_sum(a: Long, b: Long = 9L): Long = a + b\n"
     "}\n",
     "declares a default argument on top of",
     [("tmp_override_default_root.kt",
       "open class TmpOverrideDefaultRoot : GodotScript() {\n"
       "    open fun kotlin_sum(a: Long, b: Long = 4L): Long = a + b\n"
       "}\n")]),
    ("class-name-collision",
     "class TmpDuplicateName : GodotScript() {\n"
     "    fun kotlin_one(): Long = 1L\n"
     "}\n",
     "is declared here and in",
     [("tmp_class_name_collision_b.kt",
       "class TmpDuplicateName : GodotScript() {\n"
       "    fun kotlin_two(): Long = 2L\n"
       "}\n")]),
    ("primary-constructor",
     "class TmpPrimaryConstructor(val hp: Long) : GodotScript()\n",
     "a script class takes no constructor parameters"),
    ("annotation-typo",
     "class TmpAnnotationTypo : GodotScript() {\n"
     "    @Exportt var lives: Long = 0\n"
     "}\n",
     "`@Exportt` is not one of the annotations this generator reads"),
    ("unknown-annotation",
     "@Tool\n"
     "class TmpUnknownAnnotation : GodotScript() {\n"
     "    fun kotlin_tool(): String = \"tool\"\n"
     "}\n",
     "`@Tool` is not one of the annotations this generator reads"),
    ("second-script-class",
     "class TmpFirst : GodotScript() {\n"
     "    fun kotlin_one(): Long = 1L\n"
     "}\n"
     "\n"
     "class TmpSecond : GodotScript() {\n"
     "    fun kotlin_two(): Long = 2L\n"
     "}\n",
     "a second script class in one file is outside the subset"),
    ("chain-missing-base",
     "class TmpChainMissingBase : TmpChainNothingHere() {\n"
     "    fun kotlin_child(): Long = 1L\n"
     "}\n",
     "which is neither an engine base (GodotScript, Node2D) nor a script class in",
     []),
    # A chain is a two-file question, so a chain case writes the base beside it. `tmp_chain_final_root.kt` is the
    # parent: declared without `open`, which is what stops `TmpChainFinalBase` from deriving from it.
    ("chain-final-base",
     "class TmpChainFinalBase : TmpChainFinalRoot() {\n"
     "    fun kotlin_child(): Long = 1L\n"
     "}\n",
     "which is not `open`",
     [("tmp_chain_final_root.kt",
       "class TmpChainFinalRoot : GodotScript() {\n"
       "    fun kotlin_parent(): Long = 1L\n"
       "}\n")]),
    # Both files are open and each derives from the other, so *neither* has an engine base and the walk has to say
    # so rather than recurse until the JVM stack is gone.
    ("chain-cycle",
     "open class TmpChainCycleA : TmpChainCycleB() {\n"
     "    fun kotlin_a(): Long = 1L\n"
     "}\n",
     "which leads back to a class already in this chain",
     [("tmp_chain_cycle_b.kt",
       "open class TmpChainCycleB : TmpChainCycleA() {\n"
       "    fun kotlin_b(): Long = 2L\n"
       "}\n")]),
    # The base member is `open`, the subclass re-declares it without `override`. Kotlin refuses this too; the
    # refusal here is the one that names the rule at the declaration instead of reporting a shadowed name.
    ("chain-shadow-no-override",
     "class TmpChainShadowNoOverride : TmpChainShadowRoot() {\n"
     "    fun kotlin_shared(): Long = 2L\n"
     "}\n",
     "re-declares `TmpChainShadowRoot.kotlin_shared`",
     [("tmp_chain_shadow_root.kt",
       "open class TmpChainShadowRoot : GodotScript() {\n"
       "    open fun kotlin_shared(): Long = 1L\n"
       "}\n")]),
    ("chain-override-final",
     "class TmpChainOverrideFinal : TmpChainFinalMember() {\n"
     "    override fun kotlin_locked(): Long = 2L\n"
     "}\n",
     "is marked `override` but `TmpChainFinalMember.kotlin_locked`",
     [("tmp_chain_final_member.kt",
       "open class TmpChainFinalMember : GodotScript() {\n"
       "    fun kotlin_locked(): Long = 1L\n"
       "}\n")]),
    # The property channel is keyed by name too, and its entry carries a type and a `val`/`var` — so a subclass that
    # re-declares an inherited export with a different shape is not "narrowing" it, it is two entries under one name.
    ("chain-export-shape-clash",
     "class TmpChainExportShapeClash : TmpChainExportShapeRoot() {\n"
     "    @Export val tier: String = \"one\"\n"
     "}\n",
     "share a name with different shapes",
     [("tmp_chain_export_shape_root.kt",
       "open class TmpChainExportShapeRoot : GodotScript() {\n"
       "    @Export var tier: Long = 1\n"
       "}\n")]),
    # An inherited export is *already* in the subclass's table — re-declaring it in the subclass is the same accident
    # as the method above, and it would silently change which default the Inspector lists.
    ("chain-export-no-override",
     "class TmpChainExportNoOverride : TmpChainExportDupRoot() {\n"
     "    @Export var note: String = \"child\"\n"
     "}\n",
     "re-declares the exported property",
     [("tmp_chain_export_dup_root.kt",
       "open class TmpChainExportDupRoot : GodotScript() {\n"
       "    @Export open var note: String = \"base\"\n"
       "}\n")]),
    ("chain-export-override-final",
     "class TmpChainExportOverrideFinal : TmpChainExportFinalRoot() {\n"
     "    @Export override var seed: Long = 2\n"
     "}\n",
     "is marked `override` but `TmpChainExportFinalRoot.seed`",
     [("tmp_chain_export_final_root.kt",
       "open class TmpChainExportFinalRoot : GodotScript() {\n"
       "    @Export var seed: Long = 1\n"
       "}\n")]),
    ("abstract-script-class",
     "abstract class TmpAbstractScriptClass : GodotScript() {\n"
     "    fun kotlin_one(): Long = 1L\n"
     "}\n",
     "cannot be mounted",
     []),
    ("nested-container",
     "class TmpNestedContainer : GodotScript() {\n"
     "    fun kotlin_rows(grid: List<List<Long>>): Long = 1L\n"
     "}\n",
     "parameter `grid: List<List<Long>>` of `kotlin_rows` needs a supported type"),
    ("int-parameter",
     "class TmpIntParameter : GodotScript() {\n"
     "    fun kotlin_count(n: Int): Long = 1L\n"
     "}\n",
     "parameter `n: Int` of `kotlin_count` needs a supported type"),
    ("varargs",
     "class TmpVarargs : GodotScript() {\n"
     "    fun kotlin_sum(vararg values: Long): Long = 1L\n"
     "}\n",
     "varargs are outside the subset (the engine passes a fixed arity)"),
    ("init-block",
     "class TmpInitBlock : GodotScript() {\n"
     "    init {\n"
     "        println(\"ready\")\n"
     "    }\n"
     "\n"
     "    fun kotlin_after(): Long = 1L\n"
     "}\n",
     "an `init` block is outside the script subset"),
    ("companion-object",
     "class TmpCompanionObject : GodotScript() {\n"
     "    companion object {\n"
     "        val version: Long = 1L\n"
     "    }\n"
     "\n"
     "    fun kotlin_version(): Long = 1L\n"
     "}\n",
     "a nested `object` inside a script class is outside the subset"),
    ("unclosed-comment",
     "class TmpUnclosedComment : GodotScript() {\n"
     "    /* a comment that never ends\n"
     "    fun kotlin_hidden(): Long = 1L\n"
     "}\n",
     "a block comment is never closed"),
    ("interpolated-export-default",
     "class TmpInterpolatedDefault : GodotScript() {\n"
     "    private var seed: Long = 1L\n"
     "\n"
     "    @Export var tag: String = \"v$seed\"\n"
     "}\n",
     "must be a plain string literal, not interpolated text"),
    ("generic-class",
     "class TmpGenericClass<T> : GodotScript() {\n"
     "    fun kotlin_any(): Long = 1L\n"
     "}\n",
     "`TmpGenericClass` has type parameters"),
    ("generic-method",
     "class TmpGenericMethod : GodotScript() {\n"
     "    fun <T> kotlin_any(value: T): Long = 1L\n"
     "}\n",
     "a generic method is outside the script subset"),
]

# The control. The same generator, handed a file the subset *does* allow, has to answer with a table — otherwise
# the refusals above are also what a generator that rejects every added file answers, which is exactly how the
# `readExportRange` bug in this batch presented itself: three of nineteen files generated, nothing complained.
CASE_ACCEPTED = (
    "accepted-shapes",
    [("tmp_accepted_shapes.kt",
      "fun tmpHelper(): String = \"helper\"\n"
      "\n"
      "class TmpAcceptedShapes : GodotScript() {\n"
      "    @Export var counter: Long = 0\n"
      "\n"
      "    fun kotlin_multi(\n"
      "        first: Long,\n"
      "        second: Long,\n"
      "    ): Long = first + second\n"
      "\n"
      "    fun kotlin_lambda(seed: Long): String =\n"
      "        listOf(1L, 2L).map { value -> value * seed }.joinToString(\",\") { text -> text.toString() }\n"
      "\n"
      "    private fun kotlin_hidden(): Long = ','.code.toLong()\n"
      "\n"
      "    fun kotlin_state(): String = \"counter=$counter helper=${tmpHelper()}\"\n"
      "}\n")],
    "TmpAcceptedShapes(3 methods, 1 properties)",
)

# The chain control, and the only case here that writes a *legal* chain: an `open` root, and an inherited member the
# subclass does not mention at all. The numbers are the assertion — 3 methods is the subclass's own two plus the
# root's one, 2 properties is the subclass's own export plus the root's, and the "inherits" tail is what the
# whole-file-set pass added to the report line. A merge that silently dropped an inherited entry, or one that merged
# the root's `private` helper, fails on the count.
CASE_ACCEPTED_CHAIN = (
    "accepted-chain",
    [("tmp_accepted_chain_root.kt",
      "open class TmpAcceptedChainRoot : GodotScript() {\n"
      "    @Export var seed: Long = 2\n"
      "\n"
      "    private fun tmpRootOnly(): Long = 0L\n"
      "\n"
      "    fun root_only(step: Long): Long = seed + step\n"
      "}\n"),
     ("tmp_accepted_chain_child.kt",
      "class TmpAcceptedChainChild : TmpAcceptedChainRoot() {\n"
      "    @Export var counter: Long = 0\n"
      "\n"
      "    fun kotlin_count(): Long = counter + root_only(1L)\n"
      "\n"
      "    fun kotlin_state(): String = \"counter=$counter seed=$seed\"\n"
      "}\n")],
    "TmpAcceptedChainChild(3 methods, 2 properties, inherits TmpAcceptedChainRoot)",
)

# #52's positive control: the two shapes the refusals above circle, written legally. `kotlin_over` is a three-entry
# set at 0, 1 and 2 arguments — one name, three disjoint windows — and `kotlin_window` is the pair a *default*
# creates rather than a second declaration: `()` answers 0..0, `(a, b = 2)` answers 1..2. `kotlin_trailing` puts
# one value per accepted family (INT, FLOAT, BOOL, STRING) in a single parameter list. The method count is the
# assertion: six entries, and a generator that refused the overload set or folded two windows into one table gets a
# different number.
CASE_ACCEPTED_DEFAULTS = (
    "accepted-defaults",
    [("tmp_accepted_defaults.kt",
      "class TmpAcceptedDefaults : GodotScript() {\n"
      "    fun kotlin_trailing(a: Long, b: Double = 1.5, on: Boolean = true, label: String = \"x\"): Long = a\n"
      "\n"
      "    fun kotlin_all_default(label: String = \"x\"): String = label\n"
      "\n"
      "    fun kotlin_over(): Long = 0L\n"
      "\n"
      "    fun kotlin_over(a: Long): Long = a\n"
      "\n"
      "    fun kotlin_over(a: Long, b: Long): Long = a + b\n"
      "\n"
      "    fun kotlin_window(): String = \"narrow\"\n"
      "\n"
      "    fun kotlin_window(a: Long, b: Long = 2L): Long = a + b\n"
      "\n"
      "    fun kotlin_state(): String = \"ok\"\n"
      "}\n")],
    # 8 entries: the four defaulted methods, three `kotlin_over` windows and the state method.
    "TmpAcceptedDefaults(8 methods, 0 properties)",
)

# The inheritance half of the same rules, written legally: the leaf overrides a defaulted method *without* restating
# the value — Kotlin's rule, and the reason `carryInheritedDefaults` moves the base's `b = 4` onto the leaf's entry —
# and adds a second window under an inherited name at an arity the base does not answer. Both entries belong to the
# child's table, which is what the count is reading.
CASE_ACCEPTED_INHERITED = (
    "accepted-inherited-defaults",
    [("tmp_accepted_inherited_root.kt",
      "open class TmpAcceptedInheritedRoot : GodotScript() {\n"
      "    open fun root_sum(a: Long, b: Long = 4L): Long = a + b\n"
      "\n"
      "    fun root_pair(): String = \"root\"\n"
      "}\n"),
     ("tmp_accepted_inherited_child.kt",
      "class TmpAcceptedInheritedChild : TmpAcceptedInheritedRoot() {\n"
      "    override fun root_sum(a: Long, b: Long): Long = a + b\n"
      "\n"
      "    fun root_pair(a: Long): Long = a\n"
      "\n"
      "    fun kotlin_state(): String = \"ok\"\n"
      "}\n")],
    "TmpAcceptedInheritedChild(4 methods, 0 properties, inherits TmpAcceptedInheritedRoot)",
)


# The shape B5b refused and B5c honours: one inherited name, two entries, and disjoint windows *because* the base
# defaults its second parameter. The root answers 1..2, the leaf 3..3, so no count reaches both bodies — the same
# arithmetic `chain-overload-windows-overlap` refuses from the other side, and a rule that refused every cross-file
# name collision would fail here rather than in the refusal list. The count is the assertion: three entries in the
# leaf's table, its own two plus the inherited window.
CASE_ACCEPTED_CHAIN_WINDOWS = (
    "accepted-chain-windows",
    [("tmp_accepted_chain_windows_root.kt",
      "open class TmpAcceptedChainWindowsRoot : GodotScript() {\n"
      "    open fun kotlin_variants(a: Long, b: Long = 1L): Long = a + b\n"
      "}\n"),
     ("tmp_accepted_chain_windows_child.kt",
      "class TmpAcceptedChainWindowsChild : TmpAcceptedChainWindowsRoot() {\n"
      "    fun kotlin_variants(a: Long, b: Long, c: Long): Long = a + b + c\n"
      "\n"
      "    fun kotlin_state(): String = \"ok\"\n"
      "}\n")],
    "TmpAcceptedChainWindowsChild(3 methods, 0 properties, inherits TmpAcceptedChainWindowsRoot)",
)


def generator_sources_digests():
    """The artifacts a developer's running editor uses: the deployed library and the deployed script sources."""
    tracked = {str(DEPLOYED): digest(DEPLOYED)}
    for path in (PROJECT / "scripts").glob("*.kt"):
        tracked[str(path)] = digest(path)
    return tracked


def run_generator(name):
    """`:generateScriptTables` alone, with its output kept whatever the answer is — the refusal is the evidence."""
    command = [str(BINDING / "gradlew"), "-p", str(BINDING), "--offline", "--console=plain", "generateScriptTables"]
    log = LOGS / ("generator-" + name + ".log")
    LOGS.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(command, cwd=ROOT, env=java_env(), text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    log.write_text(result.stdout)
    return result.returncode, result.stdout


def verify_generator():
    """Every declaration the subset refuses has to stop generation by name, at the line, and change nothing."""
    evidence = {}
    kept = generator_sources_digests()
    for spec in CASE_REFUSALS:
        case, body, phrase = spec[0], spec[1], spec[2]
        companions = spec[3] if len(spec) > 3 else []
        paths = [SCRIPT_SOURCES / ("tmp_" + case.replace("-", "_") + ".kt")]
        paths += [SCRIPT_SOURCES / name for name, _ in companions]
        for path, text in zip(paths, [body] + [t for _, t in companions]):
            path.write_text(CASE_HEADER + text)
        names = "|".join(re.escape(p.name) for p in paths)
        try:
            code, output = run_generator(case)
            reported = re.search(r"(?:" + names + r"):(\d+):[^\n]*" + re.escape(phrase), output, re.M)
            if code == 0 or reported is None:
                raise RuntimeError(f"generator-{case}: exit {code}, "
                                   f"no `<one of {names}>:…: … {phrase}` in "
                                   f"{LOGS / ('generator-' + case + '.log')}")
            now = generator_sources_digests()
            if now != kept:
                raise RuntimeError(f"generator-{case}: a refused declaration changed the deployed library or sources")
            evidence[case] = {"file": reported.group(0).split(":")[0], "line": int(reported.group(1)),
                              "phrase": phrase, "exit": code,
                              "files": [p.name for p in paths]}
            print(f"generator-{case}: refused at {reported.group(0).split(':')[0]}:{reported.group(1)}; "
                  f"deployed artifacts unchanged")
        finally:
            for path in paths:
                path.unlink()
    # …and the positive controls, on the same generator run, so the list above cannot be satisfied by a scanner that
    # refuses everything.
    for accepted in (CASE_ACCEPTED, CASE_ACCEPTED_CHAIN, CASE_ACCEPTED_DEFAULTS, CASE_ACCEPTED_INHERITED,
                        CASE_ACCEPTED_CHAIN_WINDOWS):
        case, expected = accepted[0], accepted[-1]
        bodies = accepted[1] if isinstance(accepted[1], list) else [("tmp_" + case.replace("-", "_") + ".kt", accepted[1])]
        paths = [SCRIPT_SOURCES / name for name, _ in bodies]
        for path, (_, text) in zip(paths, bodies):
            path.write_text(CASE_HEADER + text)
        try:
            code, output = run_generator(case)
            if code != 0 or expected not in output:
                raise RuntimeError(f"generator-{case}: exit {code}, expected a table carrying "
                                   f"{expected!r}; see {LOGS / 'generator-' + case + '.log'}")
            print("generator-" + case + ": " + re.search(r"generateScriptTables: .*", output).group(0))
        finally:
            for path in paths:
                path.unlink()
    # One case then goes through the whole command a developer runs, because the generator refusing is only half
    # the claim: `deployDebugMacos` has to refuse too, and the library the editor already loaded has to survive it.
    case, body, phrase = CASE_REFUSALS[0]
    source = SCRIPT_SOURCES / ("tmp_" + case.replace("-", "_") + ".kt")
    source.write_text(CASE_HEADER + body)
    try:
        result = subprocess.run([sys.executable, str(ROOT / "dev.py"), "build"], cwd=ROOT, env=java_env(),
                                text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900)
        (LOGS / "generator-full-build.log").write_text(result.stdout)
        if result.returncode == 0 or not re.search(re.escape(source.name) + r":\d+:", result.stdout):
            raise RuntimeError("a refused script declaration still reached the deploy step, or the one-command build "
                               "did not show the generator's file:line; see logs/development/generator-full-build.log")
        now = generator_sources_digests()
        if now != kept:
            raise RuntimeError("A refused declaration changed the deployed library or Kotlin sources")
        evidence["full-build-" + case] = {"exit": result.returncode, "phrase": phrase}
        print("generator-full-build: deploy refused, library and sources byte-identical to the last good build")
    finally:
        source.unlink()
    (LOGS / "generator-refusals.json").write_text(json.dumps(evidence, indent=2) + "\n")
    build()


def verify_rebuild():
    source = BINDING / "src/scripts/kotlin/player.kt"
    original = source.read_bytes()
    initial_hash = digest(DEPLOYED)
    run_scene("revision_probe", "revision-original", expected="REVISION_RESULT failures=0",
              extra_env={"GODOT_KOTLIN_EXPECT_PING": "pong"})
    changed = original.decode().replace('fun kotlin_ping(): String = "pong"',
                                        'fun kotlin_ping(): String = "pong-after-rebuild"', 1)
    if changed == original.decode():
        raise RuntimeError("Could not locate the rebuild insertion point")
    try:
        source.write_text(changed)
        build()
        changed_hash = digest(DEPLOYED)
        if changed_hash == initial_hash:
            raise RuntimeError("Changed user code did not change the deployed library")
        run_scene("revision_probe", "revision-changed", expected="REVISION_RESULT failures=0",
                  extra_env={"GODOT_KOTLIN_EXPECT_PING": "pong-after-rebuild"})
    finally:
        source.write_bytes(original)
        build()
    run_scene("revision_probe", "revision-restored", expected="REVISION_RESULT failures=0",
              extra_env={"GODOT_KOTLIN_EXPECT_PING": "pong"})
    (LOGS / "rebuild-evidence.json").write_text(json.dumps({"initial": initial_hash,
        "changed": changed_hash, "restored": digest(DEPLOYED)}, indent=2) + "\n")
    print("Changed user code executed in a fresh Godot process; original source/deployment restored")


def verify_editor():
    env = os.environ.copy()
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "1"
    env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT),
                      "--quit-after", "600", "res://scene/preview.tscn"], "editor-placeholder", env=env, timeout=60)
    if "EDITOR_PLACEHOLDER_RESULT failures=0" not in output or re.search(r"(?:SCRIPT )?ERROR:|Leaked instance|leaked at exit|EDITOR_PLACEHOLDER_FAIL", output):
        raise RuntimeError("Editor placeholder acceptance failed; see logs/development/editor-placeholder.log")
    print("Editor placeholders: passed")


# --------------------------------------------------------------------------- B6a: the exported product
#
# `dev.py check` asks "does the extension work when Godot opens this project?"; this asks "does the
# product work?", which is a different engine path end to end: the `.app` is the official template
# binary, the PCK holds `.gdc` bytecode plus remaps, and the extension's dylib is not a `res://` file
# at all — the exporter copies it to `Contents/Frameworks/` (shared objects never enter the PCK) and
# `os_macos.mm:390-405` finds it by basename fallback because `dlopen` cannot read a PCK member.
# Export does not fail when the extension is broken: naming a library that does not exist prints
# `ERROR: Can't open dynamic library` … `Failed to load extension` and still exits 0 (measured, see
# the negative pass in logs/development/macos-export-without-library.log), so the log is read, not the
# exit code. For `--export-release` the same sabotage exits 0 but the diagnostics come from the copy step
# instead (`LipO: Can't open file:`, `MachO: Can't open file:`, `Failed to open …`, measured in
# logs/development/macos-release-export-without-library.log) because the editor's own library is untouched;
# the pass therefore keys on the sabotaged filename, which both shapes print.
MACOS_PRESET = "macOS Debug"
MACOS_APP = BINDING / "build/macos/KotlinPreview.app"
# The release product is a different template binary (non-DEBUG, non-TOOLS), so `OS::has_feature` answers `release`
# and not `debug`, and `find_extension_library` (gdextension_library_loader.cpp:83-115) keeps the longest matching
# tag list — the `.gdextension` manifest's `macos.release.arm64` entry is then the only one left, and the library it
# names has to exist before the export. Export still does not fail when it does not.
# Which entry the exporter copies is not decided by the editor process's features: `EditorExportPlatform::get_features`
# (editor_export_platform.cpp:756-794) builds the set from the platform's features plus `template` and either
# (`debug`, `template_debug`) or (`release`, `template_release`) according to the export variant, so `--export-release`
# really does ship `bin/release/…` rather than whatever the editor happened to load.
MACOS_RELEASE_PRESET = "macOS Release"
MACOS_RELEASE_APP = BINDING / "build/macos-release/KotlinPreview.app"
RELEASE_BUILT = BINDING / "build/bin/macosArm64/releaseShared/libgodot_kotlin_binding.dylib"
RELEASE_DEPLOYED = PROJECT / "addons/godot-kotlin/bin/release" / RELEASE_BUILT.name
# The engine looks for GODOT_VERSION_FULL_CONFIG ("4.8.beta2"), not "4.8.beta2.official" — measured, the
# first install to the longer name was not found.
TEMPLATE_DIR = Path.home() / "Library/Application Support/Godot/export_templates/4.8.beta2"
CLEANUP_CELLS = ("instances_alive", "script_refs_held", "pending_release", "owned_live",
                 "conn_live", "conn_handout_live", "cb_held_live")

# The scenes that need nothing but an engine process: each is its own run, terminates itself, and
# closes with the seven-cell cleanup ledger that `probe_result.finish` writes to `user://`. Used by
# both second targets — the iOS simulator and the exported macOS app — so a scene cannot be accepted
# on one and silently missing on the other. `export_probe` is absent because it does not call
# `probe_result.finish`, and the `phase1*` regressions because they drive the editor-side loader.
PROBES = {
    "defect_probe": "DEFECT_RESULT failures=0 cases=5",
    "callable_probe": "CALLABLE_RESULT failures=0",
    "object_list_probe": "OBJLIST_RESULT failures=0",
    "signal_args_probe": "ARGS_RESULT failures=0",
    "boundary_probe": "BOUNDARY_RESULT failures=0",
    "member_probe": "MEMBER_RESULT failures=0",
    # B4's generated engine table is compiled into the same dylib on every target, so the API surface is asserted
    # here rather than assumed: the class-name, property, and refusal cases run against this target's own engine,
    # and `validate_scene_output` re-checks this scene's API_STATS line against the coverage report.
    "api_probe": "API_RESULT failures=0",
    # #50's source-side case is target-independent by design — the same generated table is compiled into every
    # target's dylib — so it runs here too rather than being asserted only on macOS.
    "syntax_probe": "SYNTAX_RESULT failures=0",
    # The inheritance chain is the same claim one level up: three tables merged at build time, and a leaf whose
    # flattened entries answer calls through this target's dispatch. The cleanup ledger it closes with is what
    # makes the inherited object exports (`target`, `allies`, `badge`) a second-target lifecycle assertion too.
    "chain_probe": "CHAIN_RESULT failures=0",
    # Defaults and arity windows are resolved inside the generated table, so the substitution branch, the
    # OutOfWindow answers and the inline `Variant` default block all run on this target's own dispatch. Fourteen
    # refusal lines are expected here exactly as on the source project; the ledger in the tail is what says they
    # were the fourteen cases and not something else.
    "arity_probe": "ARITY_RESULT failures=0",
    # B6b: a release package carries no `.kt`, so this scene asserts the registry — not the filesystem — is what
    # answers `ResourceLoader.exists()`. Case A2 pins which row each target is by `OS.has_feature("template")`: the
    # source project prints `PACKED=0 FILE_PRESENT=1`, the product and the simulator print `PACKED=1 FILE_PRESENT=0`,
    # and in both the registry answer is 1 — which is the claim, since the second row still loads and dispatches.
    "sourceless_probe": "SOURCELESS_RESULT failures=0",
}

# How many engine diagnostic lines the release product prints per probe scene, measured against
# logs/development/macos-release-product-*.log. The numbers are lower than the debug product's (42 lines there,
# 9 here) and the reason is the engine's own build configuration, not a change in what was refused: the
# `SCRIPT ERROR:` call texts are produced by `GDScriptFunction::_get_call_error`, which exists only under
# `#ifdef DEBUG_ENABLED` (modules/gdscript/gdscript_vm.cpp:121-176), so a release template refuses the same
# arity, type and null-instance calls in silence — all 32 of those lines and one debug-gated core check
# (`Parameter "obj" is null.` in member_probe) are what the 42→9 difference is made of. The plain runtime
# diagnostics that are not debug-gated stay and stay identical: signal emissions (`emit_signalp`), `callv`,
# `Label.get_text` compatibility, and the two loader lines of sourceless_probe.
# The refusal proof in a release product is therefore the scene's own ledger — `_check` cases, `failures=0`,
# `PROBE_CLEANUP` and `probe-result.json` — and the text of every line that does print is still pinned by
# `expected_errors` above, so this table is a count and never a whitelist of one.
# Keyed per scene, and a scene missing from it fails the run: adding a tenth probe means measuring its
# release-side count rather than assuming the debug one carries over.
RELEASE_ERROR_LINES = {
    "defect_probe": 0,
    "callable_probe": 0,
    "object_list_probe": 0,
    "signal_args_probe": 4,
    "boundary_probe": 1,
    "member_probe": 0,
    "api_probe": 1,
    "syntax_probe": 0,
    "chain_probe": 0,
    "arity_probe": 1,
    "sourceless_probe": 2,
}


def project_user_dir():
    """`user://` for a macOS build — the name comes from the project, not from a guess."""
    name = re.search(r'config/name="([^"]+)"', (PROJECT / "project.godot").read_text()).group(1)
    return Path.home() / "Library/Application Support/Godot/app_userdata" / name


def engine_diagnostic_lines(output):
    return [line for line in output.splitlines() if re.match(r"(?:SCRIPT )?ERROR:", line)]


def export_log_errors(output):
    """Everything the exporter says that a green exit code does not cover."""
    return [line for line in output.splitlines() if re.match(r"(?:SCRIPT )?ERROR:|^WARNING:", line)]


PACKED_STATE_SUFFIXES = (".gd", ".tscn", ".tres", ".cfg", ".godot", ".gdextension")


def project_state():
    """A fingerprint of everything the export packs besides the extension library.

    The cross-variant compares need the other product to describe *this* project, and the library hash alone does
    not say that: editing a `.gd` scene driver changes both PCKs while leaving every library hash untouched, so
    the first export of a fresh source state would accuse the variant flag of what the working tree did. Measured
    exactly that way (397,348 → 397,668 → 397,524 B across three edits) before this fingerprint existed.
    """
    fold = hashlib.sha256()
    for path in sorted(p for p in PROJECT.rglob("*") if p.is_file() and p.suffix in PACKED_STATE_SUFFIXES):
        fold.update(str(path.relative_to(PROJECT)).encode() + b"\0" + path.read_bytes() + b"\0")
    return fold.hexdigest()


def export_macos(release=False):
    """Export one macOS variant and run the whole probe ledger inside the product.

    `release=False` is the debug template (`--export-debug`, features `template` + `debug` + `template_debug`),
    `release=True` the release template (`--export-release`, features `template` + `release` + `template_release`);
    the pair comes from `EditorExportPlatform::get_features` (editor_export_platform.cpp:756-794) and is what makes
    the same `.gdextension` resolve to two different libraries. Everything else — the preset's filters, the PCK
    content, the 11 scenes, the cleanup ledger — has to come out identical, which is the claim this function
    re-means for the second variant rather than assumes.
    """
    preset = MACOS_RELEASE_PRESET if release else MACOS_PRESET
    app = MACOS_RELEASE_APP if release else MACOS_APP
    lib_name = RELEASE_DEPLOYED.name
    variant_flag = "--export-release" if release else "--export-debug"
    tag = "macos-release" if release else "macos"
    manifest_name = "deployment-release.json" if release else "deployment.json"
    uuid_key = "release_uuid" if release else "debug_uuid"
    other_key = "debug_uuid" if release else "release_uuid"
    entry_dir = "bin/release" if release else "bin/debug"

    template = TEMPLATE_DIR / "macos.zip"
    if not template.exists():
        raise RuntimeError(f"macOS export template missing at {template}; it comes out of the same official TPZ "
                           f"as the iOS one — see logs/development/ios-template-source.json")
    deployment = json.loads((LOGS / manifest_name).read_text())
    # A release product that carries the debug library would pass every behavioural scene below — the two
    # binaries do the same work — while being the wrong artifact. The two UUIDs are only comparable once both
    # variants have been built here, and the check is skipped, not silently weakened, when they have not.
    other = LOGS / ("deployment.json" if release else "deployment-release.json")
    other_deployment = json.loads(other.read_text()) if other.exists() else {}
    other_uuid = other_deployment.get(other_key)
    # The cross-variant compares below read the other variant's export summary, which only says something about
    # *this* build if that product was exported from the library deployed now *and* from the project on disk now.
    # Measured twice: after a `.kt` edit and after a `.gd` scene-driver edit, the stale side accused the variant
    # flag of changing the PCK — a true statement about two different builds and a false one about the flag. A
    # stale side therefore skips the cross-checks and says so — in the log line and in the summary — rather than
    # weakening them silently. Run `export-macos` and `export-macos-release` back to back after touching a source
    # to keep both sides live; the first of the pair reports a skip, the second runs the compares for real.
    other_summary = LOGS / ("macos-export.json" if release else "macos-release-export.json")
    other_record = json.loads(other_summary.read_text()) if other_summary.exists() else {}
    other_shipped = other_deployment.get("dylib_sha256")
    state = project_state()
    cross_variant = "both variants exported from the current build and the current project"
    if other_record:
        stale = []
        if other_record.get("deployed_dylib_sha256") != other_shipped:
            stale.append(f"library {(other_record.get('deployed_dylib_sha256') or 'unrecorded')[:16]} against a "
                         f"deployed {(other_shipped or 'unknown')[:16]}")
        if other_record.get("project_state") != state:
            stale.append(f"project {(other_record.get('project_state') or 'unrecorded')[:16]} against a current "
                         f"{state[:16]}")
        if stale:
            cross_variant = ("skipped: " + ", ".join(stale)
                             + " — re-export both variants after touching a source to keep the compare live")
            print(f"NOTE: cross-variant checks {cross_variant}")
            other_record = {}
            # `other_uuid` stays: it comes from the other variant's current deployment manifest, so the "the product
            # carries the wrong variant's library" compare is live even when that variant has not been re-exported.

    # The two macOS presets must differ in nothing but their name and output path: `include_filter`,
    # `exclude_filter` and `export_filter` decide the PCK, and a preset that drifts would make the release
    # product's "no source inside" a property of its own file rather than of the variant.
    if release:
        sections = re.split(r"^\[(preset\.\d+(?:\.options)?)\]\s*\n", (PROJECT / "export_presets.cfg").read_text(),
                            flags=re.MULTILINE)[1:]
        docs = {name: dict(line.split("=", 1) for line in block.strip().splitlines() if "=" in line)
                for name, block in zip(sections[::2], sections[1::2])}
        pairs = [(name, doc) for name, doc in docs.items()
                 if not name.endswith(".options") and doc.get("platform") == '"macOS"']
        if len(pairs) != 2:
            raise RuntimeError(f"expected the two macOS presets, found {[doc.get('name') for _, doc in pairs]}")
        by_name = {doc.get("name"): doc for _, doc in pairs}
        debug_doc = by_name.get(f'"{MACOS_PRESET}"')
        release_doc = by_name.get(f'"{MACOS_RELEASE_PRESET}"')
        if debug_doc is None or release_doc is None:
            raise RuntimeError(f"the macOS presets are named {sorted(by_name)}, expected {MACOS_PRESET!r} and "
                               f"{MACOS_RELEASE_PRESET!r}")
        keys = set(debug_doc) | set(release_doc)
        drift = sorted(key for key in keys - {"name", "export_path"} if debug_doc.get(key) != release_doc.get(key))
        if drift:
            raise RuntimeError(f"the macOS presets differ outside name/export_path: "
                               + ", ".join(f"{key}: {debug_doc.get(key)!r} vs {release_doc.get(key)!r}" for key in drift))

    # Negative pass first, while a broken product costs nothing to overwrite below: the export of a manifest
    # naming a library that does not exist exits 0, so the log scan is the whole guard. Sabotage the manifest the
    # same way `verify-failure` sabotages a source file, and restore it in `finally`.
    manifest = PROJECT / "addons/godot-kotlin/godot_kotlin.gdextension"
    original_manifest = manifest.read_bytes()
    sabotaged = original_manifest.replace(f"{entry_dir}/libgodot_kotlin_binding.dylib".encode(),
                                          f"{entry_dir}/libNOT_BUILT_kotlin_binding.dylib".encode())
    if sabotaged == original_manifest:
        raise RuntimeError("the negative pass cannot point the manifest at a library that is not there")
    try:
        manifest.write_bytes(sabotaged)
        if app.exists():
            # A library left behind by an earlier product would make this negative pass measure the wrong bundle.
            shutil.rmtree(app)
        app.parent.mkdir(parents=True, exist_ok=True)
        broken = execute([str(ENGINE), "--headless", "--path", str(PROJECT), variant_flag, preset,
                          str(app.absolute())], tag + "-export-without-library", timeout=600)
        # Keyed on the sabotaged filename rather than on one engine phrase: the debug variant prints
        # `Can't open dynamic library` from the editor's own load, the release variant never loads that entry and
        # prints `LipO/MachO: Can't open file: …libNOT_BUILT…` from the copy step instead. Both name the file;
        # requiring the directory pins it to the entry this variant actually selected.
        if not any("Can't open" in line and entry_dir in line and "libNOT_BUILT" in line
                   for line in export_log_errors(broken)):
            raise RuntimeError(f"the sabotaged {preset!r} export produced no diagnostic naming {entry_dir}/libNOT_BUILT…, "
                               "so this run cannot tell a product with its extension from one without")
        if (app / "Contents/Frameworks" / lib_name).exists():
            raise RuntimeError("the sabotaged export shipped a library the manifest never named")
        print(f"{tag} export negative pass: exit 0 with an unloadable extension, caught by the log scan")
    finally:
        manifest.write_bytes(original_manifest)

    if app.exists():
        # A product from an earlier build must not be able to satisfy this one's assertions.
        shutil.rmtree(app)
    app.parent.mkdir(parents=True, exist_ok=True)
    # The positional path resolves against `res://`, so only an absolute one lands where it is read back from.
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT), variant_flag, preset,
                      str(app.absolute())], tag + "-export", timeout=600)
    reported = export_log_errors(output)
    if reported:
        raise RuntimeError(f"{preset!r} export printed {len(reported)} diagnostic(s), first: {reported[0]!r}")

    binary = product_executable(app)
    arch = execute(["lipo", "-archs", str(binary)], tag + "-product-arch").strip()
    if arch != "arm64":
        raise RuntimeError(f"product binary is {arch!r}, the preset asks for arm64")
    packed_dylib = app / "Contents/Frameworks" / lib_name
    if not packed_dylib.exists():
        raise RuntimeError(f"{packed_dylib} is missing: the exporter ships the extension as a shared object, "
                           f"and nothing in the PCK can stand in for it")
    # The exporter re-signs (ad-hoc) and shrinks the binary, so its bytes are not the deployed ones; LC_UUID is,
    # and that is what ties the product to the build `build()` just verified against its dSYM.
    uuid_report = execute(["dwarfdump", "--uuid", str(packed_dylib)], tag + "-product-uuid")
    product_uuid = re.search(r"UUID: ([0-9A-F-]+) \(arm64\)", uuid_report)
    if product_uuid is None or product_uuid.group(1) != deployment[uuid_key]:
        raise RuntimeError(f"product dylib UUID is {product_uuid and product_uuid.group(1)}, deployment said "
                           f"{deployment[uuid_key]}")
    if other_uuid is not None and product_uuid.group(1) == other_uuid:
        raise RuntimeError(f"the {preset!r} product carries the other variant's library ({other_uuid}): the variant "
                           f"flag did not select {entry_dir}, or the wrong manifest entry names this file")
    execute(["codesign", "--verify", "--deep", "--strict", str(app)], tag + "-codesign")
    entitlements = execute(["codesign", "-d", "--entitlements", "-", "--xml", str(app)], tag + "-entitlements")
    if "com.apple.security.cs.disable-library-validation" not in entitlements:
        raise RuntimeError("the bundle does not disable library validation: the ad-hoc-signed framework would be "
                           "refused by the hardened runtime before the extension ever registers")
    # A release package carries no Kotlin source. Two halves make that a claim instead of a hope: nothing under
    # `res://` is a `.kt`, and the scenes full of `ext_resource … path="res://scripts/*.kt"` still load and dispatch
    # below. Only the compiled path registry can explain that pair — `_load` never opens the file, and `_exists`
    # answers from the registry rather than from the engine's `FileAccess::exists` default.
    packed_sources = sorted(name for name in re.findall(r"Storing File: (res://\S+\.kt(?:\.remap)?)\b", output))
    shipped_sources = sorted(path.name for path in (PROJECT / "scripts").glob("*.kt"))
    if packed_sources:
        raise RuntimeError(f"the PCK still stores {len(packed_sources)} Kotlin source(s), first {packed_sources[0]}: "
                           f"a source-free release needs `include_filter` empty in the {preset!r} preset")
    if not shipped_sources:
        raise RuntimeError("the project deployed no .kt at all, so an empty PCK scan would prove nothing")
    if "Storing File: res://project.binary" not in output:
        raise RuntimeError("the exported PCK holds no project.binary, so the product is not a packed project")

    # The dispatcher scene runs the game preview inside the product: both scripts, mutual calls, a source
    # signal, exported properties, a button-driven `_process` move, a saved and reloaded scene. It is also the
    # one place where "same in the product" is measurable rather than assumed — `PackedScene.pack()` of a node
    # whose children belong to another owner prints two engine diagnostics wherever it runs, so the product's
    # diagnostics are compared against the same scene run from the project, not whitelisted by hand.
    base_env = os.environ.copy()
    for key in ("GODOT_KOTLIN_PROBE", "GODOT_KOTLIN_ACCEPTANCE_EXIT", "GODOT_KOTLIN_MANUAL_LOADER",
                "GODOT_KOTLIN_EDITOR_PROBE", "GODOT_KOTLIN_LEAK", "GODOT_KOTLIN_FAULT"):
        base_env.pop(key, None)
    # `--quit-after` is only a watchdog here: with the exit flag set, the driver closes the scene and quits with
    # its own verdict, so exit 0 means the run decided to succeed rather than that the frame budget ran out.
    base_env["GODOT_KOTLIN_ACCEPTANCE_EXIT"] = "1"
    reference = execute([str(ENGINE), "--headless", "--path", str(PROJECT), "--quit-after", "6000",
                         "res://scene/simulator_acceptance.tscn"], tag + "-reference-smoke", env=base_env, timeout=120)
    if "SIMULATOR_RESULT failures=0" not in reference:
        raise RuntimeError(f"the smoke driver does not pass on the source project; see logs/development/{tag}-reference-smoke.log")
    started = time.monotonic()
    product_smoke = execute([str(binary), "--headless", "--quit-after", "6000"], tag + "-product-smoke",
                             env=base_env, timeout=120)
    smoke_seconds = round(time.monotonic() - started, 2)
    if "SIMULATOR_RESULT failures=0" not in product_smoke or "SIMULATOR_FAIL" in product_smoke:
        raise RuntimeError(f"the game preview does not run inside the exported product; see logs/development/{tag}-product-smoke.log")
    if re.search(r"Leaked instance|leaked at exit", product_smoke):
        raise RuntimeError(f"the product leaves engine residue behind; see logs/development/{tag}-product-smoke.log")
    if engine_diagnostic_lines(product_smoke) != engine_diagnostic_lines(reference):
        raise RuntimeError("the product prints engine diagnostics the source project does not: "
                           f"{engine_diagnostic_lines(product_smoke)} vs {engine_diagnostic_lines(reference)}")

    result_file = project_user_dir() / "probe-result.json"
    results = []
    error_counts = {}
    for scene, marker in PROBES.items():
        if result_file.exists():
            result_file.unlink()
        env = base_env.copy()
        env["GODOT_KOTLIN_PROBE"] = scene
        env["GODOT_KOTLIN_ACCEPTANCE_EXIT"] = "1"
        run_name = tag + "-product-" + scene
        output_run = execute([str(binary), "--headless", "--quit-after", "6000"], run_name, env=env, timeout=120)
        # The release template is a non-DEBUG engine, so it refuses some of these calls without printing the
        # `SCRIPT ERROR:` text a debug engine generates; `RELEASE_ERROR_LINES` holds the measured per-scene counts
        # and the scenes' own ledgers carry the refusal proof in both variants.
        validate_scene_output(scene, run_name, output_run, expected=marker,
                              error_lines=None if not release else RELEASE_ERROR_LINES[scene])
        error_counts[scene] = len(engine_diagnostic_lines(output_run))
        if f"PROBE_CLEANUP scene={scene} failures=0" not in output_run:
            raise RuntimeError(f"{run_name}: no cleanup confirmation, so the seven cells were never read")
        result = json.loads(result_file.read_text())
        expected = {"scene": scene, "failures": 0, "platform": "macOS", "arm64": True,
                    "callables_balanced": True, "cleanup": {key: 0 for key in CLEANUP_CELLS}}
        if result != expected:
            raise RuntimeError(f"{run_name}: expected {expected}, got {result}")
        results.append(result)

    pck = next((app / "Contents/Resources").glob("*.pck"))
    app_kb = sum(f.stat().st_size for f in app.rglob("*") if f.is_file()) // 1024
    # Both variants pack the same project, so the PCK is the one artifact the variant flag must not touch: it
    # selects a template binary and a library entry, not a file list. Measured identical across the two — not just
    # the same length but the same SHA-256 (`0e4c4278…`), which is what a byte compare here really claims.
    pck_sha256 = digest(pck)
    if other_record.get("pck_bytes") is not None and other_record["pck_bytes"] != pck.stat().st_size:
        raise RuntimeError(f"the {preset!r} PCK is {pck.stat().st_size} B but the other variant's is "
                           f"{other_record['pck_bytes']} B — the variant changes what runs, not what the project packs")
    if other_record.get("pck_sha256") is not None and other_record["pck_sha256"] != pck_sha256:
        raise RuntimeError(f"the {preset!r} PCK hashes {pck_sha256[:16]} but the other variant's is "
                           f"{other_record['pck_sha256'][:16]} — same project, same export filters, so a differing "
                           "package means the variant flag reached into the packer")
    summary = LOGS / (tag + "-export.json")
    summary.write_text(json.dumps({
        "preset": preset,
        "template_zip_sha256": digest(template),
        "template_tpz_sha256": json.loads((LOGS / "ios-template-source.json").read_text())["sha256"],
        "export_without_library_log": f"logs/development/{tag}-export-without-library.log",
        "app": str(app.relative_to(ROOT)),
        "binary": binary.name, "binary_arch": arch,
        "binary_bytes": binary.stat().st_size,
        "project_state": state,
        "app_kb": app_kb, "pck_bytes": pck.stat().st_size, "pck_sha256": pck_sha256,
        "smoke_seconds": smoke_seconds,
        "deployed_dylib_sha256": deployment["dylib_sha256"],
        "product_dylib_sha256": digest(packed_dylib),
        "product_dylib_uuid": product_uuid.group(1),
        "other_variant_uuid": other_uuid,
        "other_variant_pck_sha256": other_record.get("pck_sha256"),
        "cross_variant_checks": cross_variant,
        "packed_script_sources": packed_sources,
        "deployed_script_sources": len(shipped_sources),
        "engine_error_lines": error_counts,
        "engine_error_lines_total": sum(error_counts.values()),
        "scenes": [r["scene"] for r in results],
        "results": results,
    }, indent=2) + "\n")
    print(f"{tag} product: {binary.name} ({arch}, {binary.stat().st_size} B template binary) runs the game preview "
          f"and {len(results)} probe scenes from the packed PCK with the extension loaded from Contents/Frameworks "
          f"and no {len(shipped_sources)}-file Kotlin source set in it; {app_kb // 1024} MB, PCK "
          f"{pck.stat().st_size} B, smoke {smoke_seconds}s -> {summary.relative_to(ROOT)}")


def product_executable(app):
    """The one template binary inside an exported `.app`; the preset architecture check runs elsewhere."""
    binaries = sorted((app / "Contents/MacOS").iterdir())
    if len(binaries) != 1:
        raise RuntimeError(f"{app} holds {len(binaries)} executables, expected the one template binary")
    return binaries[0]


# --------------------------------------------------------------------------- B6d: crash symbolication
#
# A released product answers a crash with a function name and an offset, and the name is not the hard part.
# Measured on both variants: macOS fills the report's `symbol` field from the shipped image and names every frame
# of ours it has — 10 of 10 in the debug product, 3 of 3 in the release product, because Kotlin/Native keeps a
# symbol table in the dylib even without `-g`. What the report does not have is a source location, and that is
# what a released crash needs. The only thing that can supply it after the fact is the `.dSYM` the deploy tasks
# copy beside each library: Kotlin/Native writes DWARF into the bundle rather than into the dylib, so the released
# bytes carry addresses and the bundle carries their meaning. This pass walks that chain end to end on both
# variants: crash the product, read the report, match the image UUID against what `build()` recorded, resolve the
# offsets through the bundle whose UUID matches, and require the line to be the one this source file has now.
#
# How much the reporter gives up front is not stable, so nothing here leans on it. An earlier debug build
# (library 6a68f292) produced a report that already carried `sourceLine` for 11 of its 13 frames; the build this
# pass was written against carries none for either variant. Only the release side asserts the absence, because
# release is where the `.dSYM` is the sole source of a line — and the wrong-variant control below is what shows
# the UUID match, not luck, produced the answer.
#
# The crash itself is mode 4 of `fault_probe.kt`: it reads address 0x1000 through a pointer built from a
# constant. A memory fault, not an exception — the `userBoundary` guards proven in M2-C turn thrown Kotlin
# exceptions into refusals, and a refusal would produce no crash report at all.
CRASH_SCENE = "fault_probe"
CRASH_MODE = "4"  # kotlin_fault_mode() compares the first byte of GODOT_KOTLIN_FAULT; '4' is 52
CRASH_ADDRESS = 0x1000
CRASH_ADDRESS_TEXT = "0x0000000000001000"  # ReportCrash always pads the faulting address to 16 hex digits
CRASH_SOURCE = PROJECT / "scripts/fault_probe.kt"
# Two source lines the DWARF has to point at, found by text so the assertion follows an edit instead of freezing
# a number: the call site inside `kotlin_ping`, and the read inside `kotlin_crash`.
CRASH_CALL_SITE = "return kotlin_crash()"
CRASH_READ = "return page[0L].toString()"
# The frames the resolved chain must contain per variant. They differ because the optimiser does: release inlines
# `kotlin_crash` into `kotlin_ping` (so the read has no frame of its own and its line is answered by the call
# site) and dispatches through the generated bridge instead of `siCall`, which it folds into the C thunk.
CRASH_FRAMES = {
    "debug": ("test.project.FaultProbe#kotlin_ping", "test.project.FaultProbe.kotlin_crash", "godot.binding.siCall"),
    "release": ("test.project.FaultProbe#kotlin_ping",
                "faultprobeScriptClass$$FUNCTION_REFERENCE_FOR$faultprobe_kotlin_ping"),
}
DIAGNOSTIC_REPORTS = Path.home() / "Library/Logs/DiagnosticReports"
REPORT_WAIT_SECONDS = 30


def source_line(text, path=CRASH_SOURCE):
    """The 1-based line a statement sits on in the deployed source, or None when the source stopped saying it."""
    for number, line in enumerate(path.read_text().splitlines(), 1):
        if text in line:
            return number
    return None


def crash_report_image(doc, lib_name):
    """The `usedImages` entry for our dylib, or None when the report never loaded it."""
    for index, image in enumerate(doc.get("usedImages") or []):
        if (image.get("name") or "") == lib_name:
            return index, image
    return None


def read_crash_reports(seen, expected_uuid):
    """Reports written since `seen` that carry our library under `expected_uuid`; the OS writes them late."""
    for path in sorted(DIAGNOSTIC_REPORTS.glob("*.ips"), key=lambda item: item.stat().st_mtime):
        if path in seen:
            continue
        try:
            doc = json.loads(path.read_text().split("\n", 1)[1])
        except (IndexError, ValueError):
            continue
        found = crash_report_image(doc, LIB_NAME)
        if found is not None and (found[1].get("uuid") or "").upper() == expected_uuid:
            yield path, doc, found


def symbolicate_product(variant):
    """Crash one exported product in a Kotlin frame and name that frame from the `.dSYM` whose UUID matches."""
    release = variant == "release"
    app = MACOS_RELEASE_APP if release else MACOS_APP
    if not app.exists():
        raise RuntimeError(f"{app} is not there yet: symbolication attributes a crash of the *product*, so run "
                           f"`dev.py {'export-macos-release' if release else 'export-macos'}` first")
    binary = product_executable(app)
    manifest = LOGS / ("deployment-release.json" if release else "deployment.json")
    if not manifest.exists():
        raise RuntimeError(f"{manifest} is missing; run `dev.py {'build-release' if release else 'build'}` first")
    deployment = json.loads(manifest.read_text())
    expected_uuid = deployment["release_uuid" if release else "debug_uuid"]
    # The product has to be the one this library went into; otherwise the report's UUID and the deployed .dSYM
    # still match each other while the binary on disk answers for an older build of the same source file.
    exported = json.loads((LOGS / ("macos-release-export.json" if release else "macos-export.json")).read_text())
    if exported.get("deployed_dylib_sha256") != deployment["dylib_sha256"]:
        raise RuntimeError(f"the {variant} product was exported from {exported.get('deployed_dylib_sha256')} but the "
                           f"deployed library is {deployment['dylib_sha256']} — re-run "
                           f"`dev.py {'export-macos-release' if release else 'export-macos'}`")
    # The driver that arms the crash is packed GDScript, not the library, so a product exported before the current
    # project state would run an old scene — and an old scene is how a missing marker line gets blamed on symbolics.
    if exported.get("project_state") != project_state():
        raise RuntimeError(f"the {variant} product packs a different project state "
                           f"({(exported.get('project_state') or 'unrecorded')[:16]}) than the working tree "
                           f"({project_state()[:16]}) — re-run "
                           f"`dev.py {'export-macos-release' if release else 'export-macos'}`")
    dsym = PROJECT / "addons/godot-kotlin/bin" / variant / (LIB_NAME + ".dSYM")
    dwarf = dsym / "Contents/Resources/DWARF" / LIB_NAME
    if not dwarf.exists():
        raise RuntimeError(f"{dwarf} is missing: `build`/`build-release` deploy the DWARF beside the library, and "
                           "without it a released crash stays a list of offsets")
    dsym_uuid = re.search(r"UUID: ([0-9A-Fa-f-]+) \(arm64\)",
                          execute(["dwarfdump", "--uuid", str(dwarf)], f"{variant}-symbolicate-dsym-uuid")).group(1).upper()
    if dsym_uuid != expected_uuid:
        raise RuntimeError(f"the {variant} .dSYM is {dsym_uuid} but the deployed {variant} library is "
                           f"{expected_uuid}: the crash report could not be attributed to this build")

    env = os.environ.copy()
    for key in ("GODOT_KOTLIN_PROBE", "GODOT_KOTLIN_ACCEPTANCE_EXIT", "GODOT_KOTLIN_MANUAL_LOADER",
                "GODOT_KOTLIN_EDITOR_PROBE", "GODOT_KOTLIN_LEAK", "GODOT_KOTLIN_FAULT"):
        env.pop(key, None)
    env["GODOT_KOTLIN_PROBE"] = CRASH_SCENE
    env["GODOT_KOTLIN_FAULT"] = CRASH_MODE
    # ReportCrash writes asynchronously, so the set of files before the run is the only reliable way to tell this
    # crash's report from the hundreds already in the directory.
    seen = set(DIAGNOSTIC_REPORTS.glob("*.ips"))
    started = time.monotonic()
    result = subprocess.run([str(binary), "--headless", "--quit-after", "6000"], cwd=ROOT, env=env, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
    log = LOGS / f"{variant}-product-crash.log"
    log.write_text("\n".join(line.rstrip() for line in (result.stdout or "").splitlines())
                   + f"\nDEVELOPMENT_EXIT_CODE={result.returncode}\n")
    if result.returncode >= 0:
        raise RuntimeError(f"the armed memory fault exited {result.returncode} instead of killing the product; "
                           f"see {log}")
    if "FAULT_CRASH_ARMED" not in result.stdout or "FAULT_CRASH_SURVIVED" in result.stdout:
        raise RuntimeError(f"the crash was not reached through {CRASH_SCENE} mode {CRASH_MODE}: the driver printed "
                           "no arming line, or printed the line after the call that should never return")

    report = None
    while report is None:
        found = list(read_crash_reports(seen, expected_uuid))
        if len(found) > 1:
            raise RuntimeError(f"{len(found)} fresh reports carry the {variant} library; the run cannot say which "
                               "crash it is attributing")
        if found:
            report = found[0]
        elif time.monotonic() - started > REPORT_WAIT_SECONDS:
            raise RuntimeError(f"no crash report naming {LIB_NAME} {expected_uuid} appeared within "
                               f"{REPORT_WAIT_SECONDS}s; see {log}")
        else:
            time.sleep(0.5)
    path, doc, (image_index, image) = report
    if doc.get("procName") != binary.stem:
        raise RuntimeError(f"{path.name} belongs to {doc.get('procName')!r}, not the product {binary.stem!r}")
    exception = doc.get("exception") or {}
    # Read the address as a number: whether ReportCrash pads it to sixteen digits is its formatting choice, not
    # something the injected read should have to agree with.
    faulted = re.search(r"at 0x([0-9a-fA-F]+)", exception.get("subtype") or "")
    if exception.get("type") != "EXC_BAD_ACCESS" or not faulted or int(faulted.group(1), 16) != CRASH_ADDRESS:
        raise RuntimeError(f"{path.name} reports {exception.get('type')} / {exception.get('subtype')}, expected "
                           f"EXC_BAD_ACCESS at {CRASH_ADDRESS_TEXT} — that is not the injected read")

    frames = list(thread_frames(doc, image_index))
    if not frames:
        raise RuntimeError(f"{path.name} blames no frame inside {LIB_NAME}; the product died somewhere else")
    # Two different things the shipped image can tell the OS by itself. Names come free — 10 of 10 here and 3 of 3
    # in release, because both dylibs keep a symbol table. Lines do not: this report has none, which is the whole
    # reason the pass exists. On the variant that ships without debug info in the image the absence is asserted,
    # because a release report that already carried a line would be resolving what it already knew.
    named_by_os = sum(1 for frame in frames if frame.get("symbol"))
    lined_by_os = sum(1 for frame in frames if frame.get("sourceLine"))
    if release and lined_by_os:
        raise RuntimeError(f"the release report already carries a source line for {lined_by_os} of its frames, so "
                           "the .dSYM was not needed to attribute this crash and the pass proves nothing")
    base = image["base"]
    addresses = [hex(base + frame["imageOffset"]) for frame in frames]
    resolved = execute(["atos", "-o", str(dwarf), "-arch", "arm64", "-l", hex(base), *addresses],
                       f"{variant}-symbolicate-atos", timeout=120)
    missing = [name for name in CRASH_FRAMES[variant] if name not in resolved]
    if missing:
        raise RuntimeError(f"the {variant} .dSYM resolved {len(addresses)} frames but not {missing}; see "
                           f"logs/development/{variant}-symbolicate-atos.log")
    # The name alone would survive a stale bundle, so the line is what is actually asserted: the DWARF has to
    # answer with the line the deployed source has for that statement right now.
    call_site = source_line(CRASH_CALL_SITE)
    read_line = source_line(CRASH_READ)
    if call_site is None or read_line is None:
        raise RuntimeError(f"{CRASH_SOURCE} no longer says {CRASH_CALL_SITE!r} / {CRASH_READ!r}; the injected crash "
                           "and the frame expectations are edited together or not at all")
    expect = [f"(fault_probe.kt:{call_site})"] + ([f"(fault_probe.kt:{read_line})"] if variant == "debug" else [])
    absent = [line for line in expect if line not in resolved]
    if absent:
        raise RuntimeError(f"the {variant} .dSYM named the chain but not the source lines {absent}; the deployed "
                           f"source has {CRASH_CALL_SITE!r} on line {call_site} and {CRASH_READ!r} on line "
                           f"{read_line} — see logs/development/{variant}-symbolicate-atos.log")
    # The negative control: `atos` never checks the UUID it was handed, so the wrong bundle still answers with
    # *some* name for the same offset. Measured, it answers with the wrong story: the release offsets resolved
    # against the debug bundle name `ScriptCallFrame#returnObjectList`, an `exportholder` property closure and a
    # `SignalArgs` lambda, and the debug offsets against the release bundle name `MainGCThread::PerformFullGC`.
    # Neither says a word about `FaultProbe`, so the UUID match above is what makes the attribution true.
    other_dsym = PROJECT / "addons/godot-kotlin/bin" / ("debug" if release else "release") / (LIB_NAME + ".dSYM")
    other_dwarf = other_dsym / "Contents/Resources/DWARF" / LIB_NAME
    other_uuid = None
    wrong = ""
    if other_dwarf.exists():
        other_uuid = re.search(r"UUID: ([0-9A-Fa-f-]+) \(arm64\)",
                               execute(["dwarfdump", "--uuid", str(other_dwarf)],
                                       f"{variant}-symbolicate-other-dsym-uuid")).group(1).upper()
        wrong = execute(["atos", "-o", str(other_dwarf), "-arch", "arm64", "-l", hex(base), *addresses],
                        f"{variant}-symbolicate-wrong-dsym", timeout=120)
        if all(name in wrong for name in CRASH_FRAMES[variant]) or any(line in wrong for line in expect):
            raise RuntimeError(f"{other_dsym.name} resolved the same frames as the {variant} bundle even though its "
                               f"UUID ({other_uuid}) is not the report's ({expected_uuid}) — the two .dSYM sets are "
                               "not distinguishable by address, so this pass cannot claim to attribute a crash")
    return {
        "variant": variant,
        "app": str(app.relative_to(ROOT)),
        "binary": binary.name,
        "deployment_uuid": expected_uuid,
        "dsym_uuid": dsym_uuid,
        "other_variant_dsym_uuid": other_uuid,
        "report": path.name,
        "exception": exception.get("subtype"),
        "signal": exception.get("signal"),
        "exit_signal": -result.returncode,
        "crash_log": f"logs/development/{variant}-product-crash.log",
        "frames_in_library": len(frames),
        "frames_named_by_the_os": named_by_os,
        "frames_with_source_line_in_the_report": lined_by_os,
        "frames_named_by_the_dsym": sum(1 for line in resolved.splitlines() if "(in " in line),
        "resolved_frames": CRASH_FRAMES[variant],
        "resolved_source_lines": expect,
        "crash_frame": next((line for line in resolved.splitlines() if CRASH_FRAMES[variant][0] in line), ""),
        "crash_frame_resolved_by_the_wrong_dsym": next(
            (line for line in wrong.splitlines() if CRASH_FRAMES[variant][0] in line), ""),
    }


def thread_frames(doc, image_index):
    """The frames of the crashing thread that fall inside our library, innermost first."""
    for thread in doc.get("threads") or []:
        if thread.get("triggered"):
            for frame in thread.get("frames") or []:
                if frame.get("imageIndex") == image_index:
                    yield frame


def symbolicate():
    """Attribute one real crash of each exported product back to Kotlin through its own `.dSYM`."""
    evidence = [symbolicate_product("debug"), symbolicate_product("release")]
    if evidence[0]["deployment_uuid"] == evidence[1]["deployment_uuid"]:
        raise RuntimeError("both variants report the same library UUID, so the two .dSYM bundles cannot be told apart")
    for item in evidence:
        if item["crash_frame_resolved_by_the_wrong_dsym"]:
            raise RuntimeError(f"the {item['other_variant_dsym_uuid']} bundle named {item['crash_frame'][:60]} for the "
                               f"{item['variant']} product's own offset, so naming is not what separates the two")
    if evidence[1]["frames_with_source_line_in_the_report"]:
        raise RuntimeError(f"the release report carried a source line for "
                           f"{evidence[1]['frames_with_source_line_in_the_report']} frames by itself, so the .dSYM was "
                           "not the thing that attributed this crash")
    summary = LOGS / "product-symbolication.json"
    summary.write_text(json.dumps({"crash_scene": CRASH_SCENE, "crash_mode": CRASH_MODE,
                                   "crash_address": CRASH_ADDRESS_TEXT, "products": evidence}, indent=2) + "\n")
    for item in evidence:
        print(f"{item['variant']} product: {item['frames_in_library']} frames in {LIB_NAME}, "
              f"{item['frames_named_by_the_os']} named and {item['frames_with_source_line_in_the_report']} line-named "
              f"by the shipped binary, {item['deployment_uuid']} -> {item['crash_frame'][:110]}")
    print(f"crash reports and .dSYM attribution for both variants -> {summary.relative_to(ROOT)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("build", "build-release", "run", "preview", "check", "verify-failure",
                                            "verify-rebuild", "verify-editor", "verify-generator", "export-macos",
                                            "export-macos-release", "symbolicate"))
    args = parser.parse_args()
    # The debug variant first, always: the scenes run from the source project, and the source project — including
    # the reference smoke run inside an export — is the one the editor loads, which selects `macos.debug.arm64`.
    build()
    if args.command == "build-release":
        build(release=True)
    elif args.command == "run":
        run_scene("automatic_loader", "automatic-loader", expected="AUTOMATIC_LOADER_RESULT failures=0")
    elif args.command == "preview":
        subprocess.run([str(ENGINE), "--path", str(PROJECT), "res://scene/preview.tscn"], check=True)
    elif args.command == "verify-failure":
        verify_failed_build()
        verify_failed_build(type_error=True)
    elif args.command == "verify-rebuild":
        verify_rebuild()
    elif args.command == "verify-editor":
        verify_editor()
    elif args.command == "verify-generator":
        verify_generator()
    elif args.command == "export-macos":
        export_macos()
    elif args.command == "export-macos-release":
        build(release=True)
        export_macos(release=True)
    elif args.command == "symbolicate":
        symbolicate()
    elif args.command == "check":
        run_scene("defect_probe", "defect-probe", expected="DEFECT_RESULT failures=0 cases=5")
        run_scene("ownership_smoke", "ownership-smoke", expected="OWNERSHIP_RESULT failures=0")
        run_scene("preview_smoke", "preview-smoke", expected="PREVIEW_RESULT failures=0")
        run_scene("typed_node", "typed-node", expected="TYPED_NODE_RESULT failures=0")
        run_scene("creation_smoke", "creation-smoke", expected="CREATION_RESULT failures=0")
        run_scene("array_probe", "array-probe", expected="ARRAY_RESULT failures=0")
        run_scene("object_list_probe", "object-list-probe", expected="OBJLIST_RESULT failures=0")
        run_scene("boundary_probe", "boundary-probe", expected="BOUNDARY_RESULT failures=0")
        run_scene("member_probe", "member-probe", expected="MEMBER_RESULT failures=0")
        run_scene("refcount_probe", "refcount-probe", expected="REFCOUNT_RESULT failures=0")
        run_scene("closure_probe", "closure-probe", expected="CLOSURE_RESULT failures=0")
        run_scene("callable_probe", "callable-probe", expected="CALLABLE_RESULT failures=0")
        run_scene("signal_probe", "signal-probe", expected="SIGNAL_RESULT failures=0")
        run_scene("signal_args_probe", "signal-args-probe", expected="ARGS_RESULT failures=0")
        run_scene("stress_probe", "stress-probe", expected="STRESS_RESULT failures=0")
        run_scene("thread_ref", "thread-ref", expected="THREADREF_RESULT failures=0")
        run_scene("threaded_load", "threaded-load", expected="THREADED_RESULT failures=0")
        run_scene("export_probe", "export-probe", expected="EXPORT_RESULT failures=0")
        run_scene("api_probe", "api-probe", expected="API_RESULT failures=0")
        # #50: the source-side acceptance. A script written with multi-line signatures, lambdas, character literals,
        # a triple-quoted string and interpolation containing quotes has to compile, generate the table its source
        # declares, and answer the values that table promises.
        run_scene("syntax_probe", "syntax-probe", expected="SYNTAX_RESULT failures=0")
        # #50 second half: three script classes in three files, one chain. The leaf's table has to carry the union,
        # answer with the leaf's overrides, and keep the ancestor's private helper out of every list.
        run_scene("chain_probe", "chain-probe", expected="CHAIN_RESULT failures=0")
        # #52: the two halves of a default argument, and an overload set the dispatch tells apart by argument count.
        # A table that published the values but never substituted them answers every short call as TOO_FEW, so the
        # `defaults_applied` cell and the driver's own count of short calls are the proof the branch ran.
        run_scene("arity_probe", "arity-probe", expected="ARITY_RESULT failures=0")
        # B6b: `_exists` answers from the compiled registry, so the same scene has to read the same way on a project
        # whose `.kt` are on disk and on a package whose are not. A2 asserts that difference from inside the process.
        run_scene("sourceless_probe", "sourceless-probe", expected="SOURCELESS_RESULT failures=0")
        # #32: each of these is its own process, because the question is what the *shutdown* does with the
        # residue, and a crash in one shape of leak must not be reported as a clean exit for the others.
        for case, counts in LEAK_RESIDUE.items():
            run_scene("leak_probe", "leak-" + case, expected="LEAK_RESULT case=" + case + " failures=0",
                      extra_env={"GODOT_KOTLIN_LEAK": case}, residue=counts)
        for armed in ("", "1", "2", "3"):
            run_scene("fault_probe", "fault-probe" + ("-baseline" if armed == "" else "-" + armed),
                      expected="FAULT_RESULT failures=0", extra_env={"GODOT_KOTLIN_FAULT": armed})
        for i in range(6):
            run_scene("automatic_loader", f"automatic-loader-{i + 1}", expected="AUTOMATIC_LOADER_RESULT failures=0")
        run_scene("Main", "regression-Main", manual=True, expected="PHASE1_OK")
        for suffix in ("b", "c", "d", "e", "f", "g", "h", "i", "j", "k", "l"):
            run_scene("phase1" + suffix, "regression-1" + suffix, manual=True,
                      expected="PHASE1" + suffix.upper() + "_RESULT failures=0")
        for i in range(3):
            env = os.environ.copy()
            env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
            env.pop("GODOT_KOTLIN_EDITOR_PROBE", None)
            output = execute([str(ENGINE), "--headless", "--path", str(PROJECT), "--editor", "--quit"],
                             f"editor-{i + 1}", env=env)
            if re.search(r"(?:SCRIPT )?ERROR:|Leaked instance|leaked at exit", output):
                raise RuntimeError("Unexpected error in editor startup/shutdown")
            print(f"editor-{i + 1}: passed")
        verify_editor()


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, subprocess.CalledProcessError) as error:
        print("FAILED:", error, file=sys.stderr)
        sys.exit(1)
