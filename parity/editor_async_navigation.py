#!/usr/bin/env python3
"""Gate an actual compiler host answer to verify CodeEdit stale-result and cancellation behavior."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import zipfile

import editor_tooling as probe

ATTACHMENT_OVERLOAD_CASE = "overload-attachment-after-receipt"
AFTER_RECEIPT_CASES = ("overload-after-receipt", "overload-workspace-after-receipt", ATTACHMENT_OVERLOAD_CASE)
DESTINATION_CASES = ("destination-match", "destination-stale", "destination-overlay",
                     "destination-cache-match", "destination-cache-stale")
REPLACEMENT_CASE = "replace-lookup"
TEMPLATE_CASE = "template-lookup"
TEMPLATE_SHORT_CASE = "template-short-lookup"
TEMPLATE_ESCAPED_CASE = "template-escaped-lookup"
TEMPLATE_CASES = (TEMPLATE_CASE, TEMPLATE_SHORT_CASE, TEMPLATE_ESCAPED_CASE)
PROPERTY_READ_CASE = "property-read-lookup"
SAME_PACKAGE_CASE = "same-package-overload-lookup"
MEMBER_PROPERTY_CASE = "member-property-lookup"
MEMBER_PROPERTY_THIS_CASE = "member-property-this-lookup"
MEMBER_PROPERTY_CHAIN_CASE = "member-property-chain-lookup"
MEMBER_PROPERTY_SUPER_CASE = "member-property-super-lookup"
MEMBER_PROPERTY_OBJECT_CASE = "member-property-object-lookup"
MEMBER_PROPERTY_MUTATION_CASE = "member-property-mutation-lookup"
EXTENSION_PROPERTY_CASE = "extension-property-lookup"
MEMBER_CALL_RECEIVER_CASE = "member-call-receiver-lookup"
INVALID_CALL_INPUT_CASE = "invalid-call-input-lookup"
AUTHORED_TARGET_CASES = (MEMBER_PROPERTY_CASE, MEMBER_PROPERTY_THIS_CASE, MEMBER_PROPERTY_CHAIN_CASE,
                         MEMBER_PROPERTY_SUPER_CASE, MEMBER_PROPERTY_OBJECT_CASE, MEMBER_PROPERTY_MUTATION_CASE, EXTENSION_PROPERTY_CASE,
                         MEMBER_CALL_RECEIVER_CASE, INVALID_CALL_INPUT_CASE)
COMPLETE_SCOPE_CASES = (*TEMPLATE_CASES, PROPERTY_READ_CASE, SAME_PACKAGE_CASE, *AUTHORED_TARGET_CASES)
TEMPLATE_DEPENDENCIES = ("dependency-template-static", "dependency-template-any", "dependency-template-replace")
CASES = ("control", *TEMPLATE_DEPENDENCIES, REPLACEMENT_CASE, *DESTINATION_CASES, "overload-added", "overload-workspace-added", *AFTER_RECEIPT_CASES, "unsealed-answer", "overload-ignored-added", "disk-replace", "dependency-static", "dependency-replace",
         "dependency-workspace-static", "dependency-workspace-replace", "buffer-edit", "switch-tab", "close-tab", "repath-tab", "disable-editor", "shutdown", "expired", "late-exit")
GATE = '''#!/usr/bin/env python3
import hashlib,json,os,subprocess,sys,time
from pathlib import Path
gate=Path(os.environ["GODOT_KOTLIN_ASYNC_GATE"])
if sys.argv[1]=="--verify-inputs":
    status = subprocess.call([os.environ["GODOT_KOTLIN_ASYNC_REAL_HOST"], *sys.argv[1:]])
    mode = sys.argv[-1]
    receipt = Path(sys.argv[5])
    accepted = receipt.is_file() and receipt.read_text() == sys.argv[6]
    if mode in ("--source-stamp", "--source-scope-only"):
        with Path(str(gate) + ".receipts").open("a") as receipts:
            receipts.write(mode + " " + ("accepted" if accepted else "refused") + chr(10))
    if (mode == "--source-stamp" and accepted
            and os.environ["GODOT_KOTLIN_ASYNC_CASE"].endswith("-after-receipt")):
        target = Path(sys.argv[4]) / "nav_async/Target.kt"
        competitor = Path(os.environ["GODOT_KOTLIN_ASYNC_ADDED_OVERLOAD"])
        original = hashlib.sha256(target.read_bytes()).hexdigest()
        attachment_manifest = os.environ.get("GODOT_KOTLIN_ASYNC_REPLACEMENT_MANIFEST")
        attachment_state = {}
        if attachment_manifest:
            live = Path(os.environ["GODOT_KOTLIN_COMPLETION_LIBRARY_ATTACHMENTS"])
            old_manifest = hashlib.sha256(live.read_bytes()).hexdigest()
            replacement = Path(attachment_manifest)
            replacement.replace(live)
            attachment_state = {"manifest_before": old_manifest, "manifest_after": hashlib.sha256(live.read_bytes()).hexdigest()}
        else:
            competitor.write_text("package async.boundary" + chr(10) + "fun asyncTarget(value: Int): Int = 29" + chr(10))
        Path(str(gate) + ".mutation").write_text(json.dumps({
            "first_receipt_accepted": accepted,
            "old_declaration_unchanged": hashlib.sha256(target.read_bytes()).hexdigest() == original,
            "new_overload": competitor.read_text(),
            **attachment_state,
        }))
    raise SystemExit(status)
source,response=map(Path,sys.argv[1:3])
if os.environ.get("GODOT_KOTLIN_AUTHORED_ROWS") == "1":
    lookup = next((arg for arg in sys.argv if arg.startswith("--lookup=")), None)
    if not lookup:
        real = os.environ["GODOT_KOTLIN_ASYNC_REAL_HOST"]
        os.execv(real, [real, *sys.argv[1:]])
    start = int(lookup.split("=", 1)[1].split(":")[0])
    line = source.read_bytes().decode().encode("utf-16-le")[:start*2].decode("utf-16-le").count(chr(10))
    gate = Path(str(gate) + ".row-" + str(line))
if os.environ.get("GODOT_KOTLIN_ASYNC_CASE")=="replace-lookup":
    lookup=next(arg for arg in sys.argv if arg.startswith("--lookup="))
    start,end=map(int,lookup.split("=",1)[1].split(":"))
    name=source.read_text().encode("utf-16-le")[start*2:end*2].decode("utf-16-le")
    label={"asyncTarget":"first","asyncReplacement":"second"}[name]
    with Path(str(gate)+".requests").open("a") as requests:
        requests.write(label+chr(10))
    gate=Path(str(gate)+"."+label)
Path(str(gate)+".started").touch()
code=subprocess.call([os.environ["GODOT_KOTLIN_ASYNC_REAL_HOST"],*sys.argv[1:]])
answer=response.read_bytes() if response.is_file() else b""
case=os.environ.get("GODOT_KOTLIN_ASYNC_CASE")
if case=="unsealed-answer" and answer:
    proof = tuple(prefix + bytes([9]) for prefix in (b"ROOTS", b"ATTACHMENTS", b"GUARD"))
    rows = answer.splitlines()
    if any(row.startswith(proof) for row in rows):
        response.write_bytes(bytes([10]).join(row for row in rows if not row.startswith(proof)))
        Path(str(gate) + ".unsealed").write_text("removed")
shutdown=case=="shutdown"
ready=time.monotonic()
tab=bytes([9])
guards=[row.rsplit(tab,1)[-1] for row in answer.splitlines() if row.startswith(b"GUARD"+tab)]
Path(str(gate)+".ready").write_text(json.dumps({"exit":code,"answer_bytes":len(answer),"sha256":hashlib.sha256(answer).hexdigest(),"has_source":b"SOURCE\\t" in answer,"has_library":(b"LIB"+tab) in answer,"has_overlay":b" overlay-0.kt " in answer,"has_dependency_guard":b"res://nav_async/Dependency.kt" in guards,"has_workspace_guard":b"library/workspace-root-1/Dependency.kt" in guards,"request_dir":str(source.parent)}))
while source.is_file() and not Path(str(gate)+".release").exists():
    if shutdown and time.monotonic()-ready>25:
        break
    time.sleep(.02)
if shutdown:
    Path(str(gate)+".elapsed").write_text(str(time.monotonic()-ready))
if os.environ.get("GODOT_KOTLIN_ASYNC_CASE")=="late-exit":
    time.sleep(21)
Path(str(gate)+".finished").write_text("released" if source.is_file() else "cancelled")
raise SystemExit(code)
'''


def prepare_attachment_overload(scratch, env):
    source = scratch / "Attached.kt"
    source.write_text("package async.boundary\nfun asyncTarget(value: Int): Int = 29\n")
    compiler, compiler_env = probe.compiler_toolchain(env)
    binary = scratch / "attached.klib"
    subprocess.run([compiler, "-produce", "library", "-module-name", "async_overload_probe",
                    f"-Xklib-relative-path-base={scratch}", source, "-o", binary],
                   check=True, env=compiler_env, timeout=45)
    archive = scratch / "sources.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.write(source, source.name)
    live = scratch / "attachments.json"
    replacement = scratch / "replacement.json"
    live.write_text('{"version":1,"libraries":[]}')
    replacement.write_text(json.dumps({"version": 1, "libraries": [{
        "id": "race", "klib": str(binary), "klib_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
        "sources": str(archive), "sources_sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
    }]}))
    env.update(GODOT_KOTLIN_COMPLETION_LIBRARY_ATTACHMENTS=str(live),
               GODOT_KOTLIN_ASYNC_REPLACEMENT_MANIFEST=str(replacement),
               GODOT_KOTLIN_ASYNC_ADDED_OVERLOAD=str(source))


def attachment_replacement_selects(scratch, project, env):
    buffer = scratch / "buffer.kt"
    response = scratch / "replacement-answer"
    code = "package test.project\nimport async.boundary.asyncTarget\nfun inspect() = asyncTarget(7)\n"
    buffer.write_text(code)
    symbol = "asyncTarget"
    start = code.rfind(symbol)
    subprocess.run([env["GODOT_KOTLIN_ASYNC_REAL_HOST"], buffer, response, project, f"--lookup={start}:{start + len(symbol)}"],
                   check=True, env=env, timeout=20)
    return any(line.startswith("LIB\tlibrary/race/Attached.kt\t2\t") for line in response.read_text().splitlines())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log-dir", type=Path, default=probe.ROOT / "logs/development")
    parser.add_argument("--case", action="append", choices=(*CASES, *COMPLETE_SCOPE_CASES))
    args = parser.parse_args()
    args.log_dir.mkdir(parents=True, exist_ok=True)
    # A timeout must never leave a previous run's green report at this path.
    report = args.log_dir / "editor-async-navigation.json"
    report.write_text(json.dumps({"passed": False, "state": "running", "cases": args.case or CASES}) + "\n")
    records, failures = [], []
    for case in args.case or CASES:
        with tempfile.TemporaryDirectory(prefix="godot-kotlin-async-navigation-") as directory:
            scratch = Path(directory).resolve()
            app = scratch / "Godot.app"
            subprocess.run(["cp", "-cR", probe.ROOT / "tools/Godot.app", app], check=True)
            (scratch / "_sc_").touch()
            project = scratch / "project"
            project.mkdir()
            probe.prepare_analysis_project(project)
            saved = project / "scripts/debug_store.kt"
            saved_hash = hashlib.sha256(saved.read_bytes()).hexdigest()
            if case in COMPLETE_SCOPE_CASES:
                indexed = project / "scripts/TemplateTargets.kt"
            else:
                indexed = project / ("scripts/chain_middle.kt" if case in DESTINATION_CASES else "nav_async/Target.kt")
            old_destination = indexed.read_text() if case in DESTINATION_CASES else None
            if case not in DESTINATION_CASES and case not in COMPLETE_SCOPE_CASES:
                indexed.parent.mkdir()
            if case in DESTINATION_CASES:
                if case in ("destination-match", "destination-cache-match"):
                    indexed.write_text(old_destination + "\nfun asyncTarget(): Int = 17\n")
            elif case.startswith("overload-"):
                indexed.write_text("package async.boundary\nfun asyncTarget(value: Any): Int = 17\n")
                competing_directory = scratch / "workspace" if case.startswith("overload-workspace-") else indexed.parent
                if case == "overload-ignored-added":
                    competing_directory = competing_directory / "ignored"
                competing_directory.mkdir(exist_ok=True)
                if case == "overload-ignored-added":
                    (competing_directory / ".gdignore").touch()
                competing = competing_directory / "Competing.kt"
            elif case.startswith("dependency-"):
                indexed.write_text("package async.boundary\nfun asyncTarget(value: Int): Int = 17\n"
                                   "fun asyncTarget(value: Any): Int = 29\n")
                if case.startswith("dependency-workspace-"):
                    workspace = scratch / "workspace"
                    workspace.mkdir()
                    dependency = workspace / "Dependency.kt"
                else:
                    dependency = indexed.with_name("Dependency.kt")
                value_type = "Any" if case == "dependency-template-any" else "Int"
                dependency.write_text(f"package async.boundary\nfun asyncDependency(): {value_type} = 7\n")
                dependency_hash = hashlib.sha256(dependency.read_bytes()).hexdigest()
            else:
                indexed.write_text("package async.boundary\nfun asyncTarget(): Int = 17\n")
            if case == REPLACEMENT_CASE:
                with indexed.open("a") as target:
                    target.write("fun asyncReplacement(): Int = 29\n")
            if case == TEMPLATE_CASE:
                indexed.write_text("package async.boundary\nfun asyncTarget(value: Any): Int = 29\n"
                                   "fun asyncTarget(value: Int): Int = 17\n")
            if case == TEMPLATE_SHORT_CASE:
                indexed.write_text('package async.boundary\nval asyncLabel: String get() = "indexed value"\n')
            if case == TEMPLATE_ESCAPED_CASE:
                indexed.write_text("package async.boundary\nfun `target name`(value: Any): Int = 29\n"
                                   "fun `target name`(value: Int): Int = 17\n")
            if case == PROPERTY_READ_CASE:
                indexed.write_text('package async.boundary\nval descriptor: String = "answer"\nvar readings: Int = 17\n')
            if case == SAME_PACKAGE_CASE:
                indexed.write_text("package test.project\nfun samePackageTarget(value: String): Int = 29\n"
                                   "fun samePackageTarget(value: Int): Int = 17\n")
            if case in AUTHORED_TARGET_CASES:
                indexed.write_text("package async.boundary\n"
                                   "open class LookupBase {\n"
                                   "    open val label: String get() = \"base\"\n"
                                   "    val inherited: Int get() = 61\n"
                                   "    private val hidden: Int = 7\n"
                                   "}\n"
                                   "class LookupReceiver(val serial: Int) : LookupBase() {\n"
                                   "    override val label: String get() = \"derived\"\n"
                                   "    var state: Int = 17\n"
                                   "}\n"
                                   "class PropertyHolder(val child: LookupReceiver, val nested: NestedHolder) {\n"
                                   "    val state: Int = 41\n"
                                   "}\n"
                                   "class NestedHolder(val child: LookupReceiver) {\n"
                                   "    val state: Int = 59\n"
                                   "}\n"
                                   "open class LookupSuper {\n"
                                   "    protected open val badge: Int get() = 17\n"
                                   "    private val hidden: Int = 5\n"
                                   "}\n"
                                   "interface LookupLeft {\n"
                                   "    val badge: Int get() = 21\n"
                                   "}\n"
                                   "interface LookupRight {\n"
                                   "    val badge: Int get() = 31\n"
                                   "}\n"
                                   "object NavigationRegistry {\n"
                                   "    val code: Int get() = 171\n"
                                   "    private val hidden: Int = 7\n"
                                   "}\n"
                                   "class NavigationCatalog {\n"
                                   "    companion object Named {\n"
                                   "        val code: Int get() = 239\n"
                                   "    }\n"
                                   "}\n")
            if case == MEMBER_PROPERTY_MUTATION_CASE:
                indexed.write_text("package async.boundary\n"
                                   "var mutableSetting: Int = 17\n"
                                   "class MutationTarget {\n"
                                   "    var updated: Int = 23\n"
                                   "    val view: Int = 41\n"
                                   "    val edits = EditCounter()\n"
                                   "}\n"
                                   "class EditCounter { operator fun plusAssign(value: Int) { check(value >= 0) } }\n")
            if case == EXTENSION_PROPERTY_CASE:
                indexed.write_text("package async.boundary\n"
                                   "class ExtensionReceiver(var stored: Int = 17)\n"
                                   "class ExtensionHolder(val receiver: ExtensionReceiver)\n"
                                   "var ExtensionReceiver.setting: Int\n"
                                   "    get() = stored\n"
                                   "    set(value) { stored = value }\n"
                                   "val ExtensionReceiver.readonly: Int get() = stored\n")
            if case == MEMBER_CALL_RECEIVER_CASE:
                indexed.write_text("""package async.boundary
open class CallBase {
    protected open fun resolve(value: Int): Int = value + 11
    fun describe(value: Int): Int = value + 17
    fun describe(value: String): Int = value.length + 23
    private fun hidden(value: Int): Int = value
}
class CallChild : CallBase()
class CallHolder(val child: CallChild)
interface CallLeft {
    fun choose(value: Int): Int = value + 37
}
interface CallRight {
    fun choose(value: Int): Int = value + 41
}
object CallRegistry {
    fun select(value: Int): Int = value + 53
}
fun CallChild.encoded(value: Int): Int = value + 61
""")
            if case == INVALID_CALL_INPUT_CASE:
                indexed.write_text("""package async.boundary
fun choose(value: Int): String = "exact"
fun choose(value: Any): String = "wider"
fun number(mode: Int): Int = mode
fun singleton(mode: Int): InputSelector = InputSelector()
class InputSelector {
    fun picked(arg: Int): Int = arg
}
""")
            source_hash = hashlib.sha256(indexed.read_bytes()).hexdigest()
            gate = scratch / "gate"
            wrapper = scratch / "gated-host.py"
            wrapper.write_text(GATE)
            wrapper.chmod(0o755)
            env = {key: value for key, value in os.environ.items() if not key.startswith("GODOT_KOTLIN_COMPLETION_")}
            env.update(GODOT_KOTLIN_EDITOR_PROBE="kasyncnavigation", GODOT_KOTLIN_ASYNC_CASE=case,
                       GODOT_KOTLIN_ASYNC_GATE=str(gate),
                       GODOT_KOTLIN_ASYNC_REAL_HOST=str(probe.ROOT / "binding/compiler-tools/editor-completion/host.py"),
                       GODOT_KOTLIN_COMPLETION_HOST=str(wrapper),
                       GODOT_KOTLIN_COMPLETION_BUILD_DIR=str(probe.ROOT / "binding/build"),
                       GODOT_KOTLIN_COMPLETION_SOURCE_ROOTS="nav_async",
                       GODOT_KOTLIN_TEST_OPENER=str(scratch / "opener.log"))
            analysis_dir = (os.environ.get("GODOT_KOTLIN_COMPLETION_ANALYSIS_API_DIR")
                            if case in COMPLETE_SCOPE_CASES and case != INVALID_CALL_INPUT_CASE else None)
            if case in AUTHORED_TARGET_CASES:
                env["GODOT_KOTLIN_AUTHORED_ROWS"] = "1"
            if case in AUTHORED_TARGET_CASES and env.get("GITHUB_ACTIONS") == "true":
                env["GODOT_KOTLIN_COMPLETION_SLOW_HOST"] = "authored"
            if case in COMPLETE_SCOPE_CASES:
                env.pop("GODOT_KOTLIN_COMPLETION_SOURCE_ROOTS")
                if analysis_dir:
                    env["GODOT_KOTLIN_COMPLETION_ANALYSIS_API_DIR"] = analysis_dir
                    env["GODOT_KOTLIN_COMPLETION_ANALYSIS_API_TRACE"] = "1"
                    env["GODOT_KOTLIN_COMPLETION_ANALYSIS_HOSTED"] = env.get("GITHUB_ACTIONS", "")
            if case.startswith("overload-"):
                env["GODOT_KOTLIN_ASYNC_ADDED_OVERLOAD"] = str(competing)
            if case == ATTACHMENT_OVERLOAD_CASE:
                prepare_attachment_overload(scratch, env)
            if case.startswith("overload-workspace-"):
                env.update(GODOT_KOTLIN_COMPLETION_EXTERNAL_PROJECT=str(project),
                           GODOT_KOTLIN_COMPLETION_EXTERNAL_SOURCE_ROOTS=str(competing_directory))
            if case.startswith("dependency-workspace-"):
                env.update(GODOT_KOTLIN_COMPLETION_EXTERNAL_PROJECT=str(project),
                           GODOT_KOTLIN_COMPLETION_EXTERNAL_SOURCE_ROOTS=str(workspace),
                           GODOT_KOTLIN_ASYNC_WORKSPACE_DEPENDENCY=str(dependency))
            result = subprocess.run([app / "Contents/MacOS/Godot", "--headless", "--editor", "--max-fps", "60", "--path", project,
                                     "--log-file", scratch / "engine.log"], capture_output=True, text=True,
                                    env=env, timeout=500 if env.get("GODOT_KOTLIN_COMPLETION_SLOW_HOST") == "authored" else 90)
            output = result.stdout + result.stderr
            ready = Path(str(gate) + (".second.ready" if case == REPLACEMENT_CASE else ".ready"))
            if case in AUTHORED_TARGET_CASES:
                ready = max(scratch.glob("gate.row-*.ready"), key=lambda p: int(p.stem.split("-")[-1]), default=ready)
            answer = json.loads(ready.read_text()) if ready.exists() else {}
            replacement = None
            if case == REPLACEMENT_CASE:
                first_answer = Path(str(gate) + ".first.ready")
                first_finished = Path(str(gate) + ".first.finished")
                starts = Path(str(gate) + ".requests")
                replacement = {
                    "requests": starts.read_text().splitlines() if starts.is_file() else [],
                    "first_answer": json.loads(first_answer.read_text()) if first_answer.is_file() else {},
                    "first_finished": first_finished.read_text() if first_finished.is_file() else "",
                }
                first_dir = replacement["first_answer"].pop("request_dir", None)
                replacement["first_directory_removed"] = first_dir is not None and not Path(first_dir).exists()
            request_dir = answer.pop("request_dir", None)
            receipt_log = Path(str(gate) + ".receipts")
            receipts = receipt_log.read_text().splitlines() if receipt_log.is_file() else []
            mutation_log = Path(str(gate) + ".mutation")
            mutation = json.loads(mutation_log.read_text()) if mutation_log.is_file() else {}
            if case == ATTACHMENT_OVERLOAD_CASE and mutation:
                mutation["replacement_overload_selected"] = attachment_replacement_selects(scratch, project, env)
            unsealed = Path(str(gate) + ".unsealed").is_file()
            restored = indexed.is_file() and hashlib.sha256(indexed.read_bytes()).hexdigest() == source_hash
            if case.startswith("dependency-"):
                restored = restored and dependency.is_file() and hashlib.sha256(dependency.read_bytes()).hexdigest() == dependency_hash
            if case.startswith("overload-"):
                restored = restored and not competing.exists()
            shutdown = None
            if case == "shutdown":
                finished = Path(str(gate) + ".finished")
                elapsed = Path(str(gate) + ".elapsed")
                deadline = time.monotonic() + 2
                while not finished.exists() and time.monotonic() < deadline:
                    time.sleep(.02)
                shutdown = {
                    "host_observed_cancellation": finished.exists() and finished.read_text() == "cancelled",
                    "request_directory_removed": request_dir is not None and not Path(request_dir).exists(),
                    "saved_buffer_unchanged": saved.is_file() and saved_hash == hashlib.sha256(saved.read_bytes()).hexdigest(),
                    "cancel_seconds": float(elapsed.read_text()) if elapsed.exists() else None,
                }
        log = args.log_dir / f"editor-async-navigation-{case}.log"
        log.write_text(output + f"\n[exit {result.returncode}]\n")
        unexpected = [line for line in output.splitlines() if "ERROR:" in line or "leaked at exit" in line
                      or "Leaked instance" in line or ("[godot-kotlin] save " in line and not line.endswith(" result=0"))]
        if case == MEMBER_PROPERTY_OBJECT_CASE:
            has_expected_answer = not any(answer.get(key) for key in ("has_source", "has_overlay", "has_library"))
        elif case in AUTHORED_TARGET_CASES:
            has_expected_answer = not answer.get("answer_bytes")
        else:
            has_expected_answer = answer.get("has_overlay" if case == "destination-overlay" else "has_source")
        passed = (result.returncode == 0 and "KOTLIN_ASYNC_NAVIGATION_RESULT failures=0" in output
                  and not unexpected and answer.get("exit") == 0 and restored
                  and has_expected_answer)
        if case in TEMPLATE_DEPENDENCIES:
            stale = case == "dependency-template-replace"
            expected_line = 0 if stale else (3 if case == "dependency-template-any" else 2)
            expected = (["--source-stamp refused"] if stale else
                        ["--source-stamp accepted", "--source-scope-only accepted"])
            passed = (passed and answer.get("has_dependency_guard") is True and receipts == expected
                      and output.splitlines().count("KOTLIN_ASYNC_LITERAL started=false") == 1
                      and f"readonly=true unchanged=true line={expected_line}\n" in output
                      and (not stale or "KOTLIN_ASYNC_NAVIGATION_DEPENDENCY target_unchanged=true same_size=true" in output))
        if case in ("control", REPLACEMENT_CASE, *DESTINATION_CASES):
            passed = passed and receipts == ["--source-stamp accepted", "--source-scope-only accepted"]
        if case in COMPLETE_SCOPE_CASES:
            expected_lookups = {
                TEMPLATE_ESCAPED_CASE: 4, PROPERTY_READ_CASE: 2, SAME_PACKAGE_CASE: 2,
                MEMBER_PROPERTY_CASE: 5, MEMBER_PROPERTY_THIS_CASE: 3, MEMBER_PROPERTY_CHAIN_CASE: 3,
                MEMBER_PROPERTY_SUPER_CASE: 3, MEMBER_PROPERTY_OBJECT_CASE: 5, MEMBER_PROPERTY_MUTATION_CASE: 6, EXTENSION_PROPERTY_CASE: 5, MEMBER_CALL_RECEIVER_CASE: 9, INVALID_CALL_INPUT_CASE: 3,
            }.get(case, 3)
            pair = ["--source-stamp accepted", "--source-scope-only accepted"]
            expected_receipts = [pair * expected_lookups]
            if case == MEMBER_PROPERTY_OBJECT_CASE and answer.get("answer_bytes"):
                # FIR can retain lookup metadata without a navigation coordinate.
                expected_receipts.append(pair * (expected_lookups + 1))
            passed = passed and receipts in expected_receipts
            if analysis_dir:
                trace_prefix = "KOTLIN_ANALYSIS_CODEEDIT "
                traces = [line.removeprefix(trace_prefix) for line in output.splitlines()
                          if line.startswith(trace_prefix)]
                if case == MEMBER_PROPERTY_MUTATION_CASE:
                    passed = passed and traces == ["selected indexed"] * (expected_lookups - 1) + ["declined"] * 2
                elif case in AUTHORED_TARGET_CASES:
                    passed = passed and traces == ["selected indexed"] * expected_lookups + ["declined"] * 2
                else:
                    passed = passed and traces.count("selected indexed") == expected_lookups
        if replacement is not None:
            passed = (passed and replacement["requests"] == ["first", "second"]
                      and replacement["first_answer"].get("exit") == 0
                      and replacement["first_answer"].get("has_source") is True
                      and replacement["first_finished"] == "cancelled"
                      and replacement["first_directory_removed"])
        if case == "unsealed-answer":
            passed = passed and unsealed and not receipts
        if case in AFTER_RECEIPT_CASES:
            passed = (passed and receipts == ["--source-stamp accepted", "--source-scope-only refused"]
                      and mutation.get("first_receipt_accepted") is True
                      and mutation.get("old_declaration_unchanged") is True
                      and "asyncTarget(value: Int)" in mutation.get("new_overload", ""))
        if case == ATTACHMENT_OVERLOAD_CASE:
            passed = (passed and mutation.get("replacement_overload_selected") is True
                      and mutation.get("manifest_before") != mutation.get("manifest_after"))
        if case.startswith("dependency-workspace-"):
            passed = passed and answer.get("has_workspace_guard") is True
        if shutdown is not None:
            passed = passed and shutdown["host_observed_cancellation"] and shutdown["request_directory_removed"] \
                and shutdown["saved_buffer_unchanged"] and shutdown["cancel_seconds"] is not None \
                and shutdown["cancel_seconds"] < 4 and "KOTLIN_ASYNC_NAVIGATION_SHUTDOWN pending=true" in output
        if not passed:
            failures.append(case)
        records.append({"case": case, "passed": passed, "log": log.name, "compiler_answer": answer,
                        "indexed_source_restored": restored, "delivery_receipts": receipts,
                        **({"replacement": replacement} if replacement is not None else {}),
                        **({"proof_removed": unsealed} if case == "unsealed-answer" else {}),
                        **({"after_receipt_mutation": mutation} if mutation else {}),
                        **({"shutdown": shutdown} if shutdown is not None else {}),
                        "sha256": hashlib.sha256(log.read_bytes()).hexdigest(),
                        "witness": [line for line in output.splitlines() if line.startswith(("KOTLIN_ASYNC_NAVIGATION_", "KOTLIN_ASYNC_NAVIGATION case=", "KOTLIN_ASYNC_DESTINATION ", "KOTLIN_ASYNC_NAVIGATION_REOPEN ", "KOTLIN_ASYNC_NAVIGATION_SHUTDOWN ",
                                                                                                   "KOTLIN_ASYNC_NAVIGATION_DISABLED ", "KOTLIN_ASYNC_NAVIGATION_REPATH ", "KOTLIN_ASYNC_NAVIGATION_REPLACEMENT ",
                                                                                                   "KOTLIN_ASYNC_NAVIGATION_TEMPLATE ", "KOTLIN_ASYNC_NAVIGATION_PROPERTY_READ "))]})
        if not passed:
            print(f"ASYNC_NAVIGATION_FAILURE case={case} exit={result.returncode} "
                  f"receipts={receipts} witness={records[-1]['witness']}", flush=True)
        print(f"ASYNC_NAVIGATION case={case} passed={bool(passed)}", flush=True)
    report.write_text(json.dumps({"passed": not failures, "state": "finished",
        "headless": True, "records": records, "failures": failures,
        "engine_version": subprocess.check_output([probe.ROOT / "tools/Godot.app/Contents/MacOS/Godot", "--version"], text=True).strip(),
        "native_library_sha256": hashlib.sha256((probe.ROOT / "test-project/addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib").read_bytes()).hexdigest()}, indent=2) + "\n")
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
