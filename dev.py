#!/usr/bin/env python3
"""Build, deploy, run and verify the development preview without extra Python dependencies."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import sys
import time
import zipfile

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
    if "--editor" in command:
        reset_editor_session()
        env = with_test_opener(env)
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


# P1-8: the classes the compiled tables publish with `@GlobalClass`, as `ProjectSettings.get_global_class_list()` has
# to carry them. Only the editor's filesystem scan writes that cache, and it asks this binding's language
# (`get_global_class_name(path)`), so the entry is the binding's answer, not a file this script writes.
EXPECTED_GLOBAL_CLASSES = {
    "SyntaxStore": {"path": "res://scripts/syntax_store.kt", "base": "Object", "icon": "res://icon.svg",
                    "language": "Kotlin"},
    # P3-2a: a Kotlin custom Resource — the base is the script's own engine class, which is what lets the editor's
    # "New Resource" picker and a `Resource`-typed export offer it.
    "KotlinItem": {"path": "res://scripts/kotlin_item.kt", "base": "Resource", "icon": "", "language": "Kotlin"},
    # P5-202: a Kotlin EditorScript — the Command Palette lists the global classes that inherit EditorScript.
    "KotlinEditorScriptProbe": {"path": "res://scripts/kotlin_editor_script.kt", "base": "EditorScript", "icon": "",
                                "language": "Kotlin"},
}


# P5-3 — the 4.8 editor can crash while *exiting* an `--import` run, after the import has completed: the
# editor-help doc cache load (global, ~/Library/Caches/Godot/editor_doc_cache-4.8.res) queues `_gen_extensions_docs`
# with call_deferred (editor/doc/editor_help.cpp:3116); a quick `--import` quits first, the EditorNode destructor runs
# `EditorHelp::cleanup_doc()` (editor/editor_node.cpp:9886, doc = nullptr), and Main::cleanup's CallQueue flush then
# runs `doc->generate(EXTENSION_CLASSES_ONLY)` on null — which only writes once it reaches an extension class, so it
# takes a loaded GDExtension to crash. Symbolized on a self-built editor of the same commit:
# handle_crash ← HashMap<String, ClassDoc>::operator[] ← DocTools::generate ← EditorHelp::_gen_extensions_docs ←
# CallQueue::flush ← Main::cleanup (logs/qoder-parity/p5-3-first-import-crash.log). Timing decides it: a small project
# imports fast enough to quit before the deferred call runs. Measured on 4.8-beta2; the mechanism is line-identical
# in the 4.8-beta3 source, so the guard stays. Keep import's first-scan wait, but override its
# one-frame exit so the editor can process deferred documentation work before shutdown. The engine stays pinned.
def import_project(project, name):
    command = [str(ENGINE), "--headless", "--path", str(project), "--import", "--quit-after", "120"]
    try:
        return execute(command, name, timeout=300)
    except RuntimeError:
        log = (LOGS / (name + ".log")).read_text(errors="replace")
        finished = "loading_editor_layout" in log and "handle_crash" in log
        if not finished:
            raise
        (LOGS / (name + "-exit-crash.log")).write_text(log)
        print(f"{name}: the editor crashed while exiting after the import finished (4.8 "
              f"_gen_extensions_docs after cleanup_doc, see dev.import_project); rerunning the import once")
        output = execute(command, name, timeout=300)
        if "handle_crash" in output:
            raise RuntimeError(f"{name}: the rerun crashed too; see logs/development/{name}.log")
        return output


def refresh_global_classes():
    """Run the editor's import scan so `.godot/global_script_class_cache.cfg` reflects the current tables, then
    check it carries exactly the expected Kotlin entries — a stale cache would let a scene pass on the last build's
    answer."""
    output = import_project(PROJECT, "global-class-import")
    if re.search(r"(?:SCRIPT )?ERROR:", output):
        raise RuntimeError("global-class-import: the import scan printed an engine error")
    text = (PROJECT / ".godot" / "global_script_class_cache.cfg").read_text()
    found = {}
    for block in re.findall(r"\{(.*?)\}", text, re.S):
        fields = dict(re.findall(r'"(\w+)":\s*&?"([^"]*)"', block))
        if fields.get("language") == "Kotlin":
            found[fields.get("class")] = {k: fields.get(k) for k in ("path", "base", "icon", "language")}
    if found != EXPECTED_GLOBAL_CLASSES:
        raise RuntimeError(f"global-class-import: the cache carries Kotlin classes {found}, expected "
                           f"{EXPECTED_GLOBAL_CLASSES}")
    print(f"global-class-import: cache carries {', '.join(sorted(found))}")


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


# P5-4 — Gradle steps get 900 s on a warm machine; a clean checkout first downloads Gradle and the Kotlin/Native
# toolchain (hundreds of MB), which measured longer than that on a slow link. ci.py raises it for clean runs.
GRADLE_TIMEOUT = int(os.environ.get("GODOT_KOTLIN_BUILD_TIMEOUT", "900"))


def java_env():
    env = os.environ.copy()
    fallback = Path("/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home")
    if not env.get("JAVA_HOME") and fallback.exists():
        env["JAVA_HOME"] = str(fallback)
    return env


def editor_environment(env=None):
    env = java_env() if env is None else dict(env)
    env.setdefault("GODOT_KOTLIN_COMPLETION_HOST", str(BINDING / "compiler-tools/editor-completion/host.py"))
    env.setdefault("GODOT_KOTLIN_COMPLETION_LARGE_INDEX", "1")
    env.setdefault("GODOT_KOTLIN_COMPLETION_LARGE_INDEX_MIB", "12")
    env["GODOT_KOTLIN_EDITOR_LAUNCHER"] = "1"
    return env


LSOF = None


def lsof():
    global LSOF
    if LSOF is None:
        LSOF = shutil.which("lsof") or "/usr/sbin/lsof"
    return LSOF


def library_holders(path):
    """Every pid holding `path` open or mapped — the set an in-place rewrite of a dylib would poison.

    `lsof -t` exits 1 with no output when nothing holds the file, so only any other status is a real failure:
    a lookup that silently returned nothing would read as "safe to write" on a machine where lsof is broken.
    """
    busy = subprocess.run([lsof(), "-t", str(path)], text=True, capture_output=True)
    if busy.returncode not in (0, 1):
        raise RuntimeError("Could not check whether Godot is using the deployed library: " + busy.stderr)
    return [int(pid) for pid in busy.stdout.split()]


def mapped_inodes(pid, lib_name=LIB_NAME):
    """Every inode `pid` holds under `lib_name`, read from `lsof -p PID -Fn -F i`.

    The name lsof prints comes from the vnode, so it does not follow a rename: the only field that says which
    generation a running process actually mapped is the inode. Records are split on their `f` (descriptor) line
    because `i` and `n` do not arrive in a documented order.
    """
    listing = subprocess.run([lsof(), "-p", str(pid), "-Fn", "-F", "i"], text=True, capture_output=True)
    inodes, record = set(), {}
    stem, suffix = Path(lib_name).stem, Path(lib_name).suffix

    def holds(name):
        # P5-16 — a staged deploy publishes `hot/<stem>.<stamp><suffix>` behind the deployed symlink.
        base = os.path.basename(name)
        return lib_name in name or (base.startswith(stem + ".") and base.endswith(suffix))
    for line in listing.stdout.splitlines():
        if line.startswith("f"):
            if holds(record.get("n", "")):
                inodes.add(record.get("i"))
            record = {}
        elif line.startswith("i") and line[1:].isdigit():
            record["i"] = int(line[1:])
        elif line.startswith("n"):
            record["n"] = line[1:]
    if holds(record.get("n", "")):
        inodes.add(record.get("i"))
    return {inode for inode in inodes if inode is not None}


def macho_uuid(path):
    """The `LC_UUID` dwarfdump reports — the only link between a dylib and the dSYM that can symbolicate it.

    A dSYM is a bundle, and dwarfdump only unwraps one when the path ends in `.dSYM`; a staged or backed-up copy is
    named `…dSYM.staged`/`…dSYM.old`, so the UUID is read from the bundle's DWARF member instead of its directory.
    """
    path = Path(path)
    if path.is_dir():
        members = sorted((path / "Contents/Resources/DWARF").iterdir())
        if len(members) != 1:
            raise RuntimeError(f"{path.name} holds {len(members)} DWARF members, so it does not name one image")
        path = members[0]
    return subprocess.check_output(["/usr/bin/dwarfdump", "--uuid", str(path)], text=True).split()[1]


def copy_fsync(source, target):
    """Write `source`'s bytes to `target` and flush them to the volume before the rename that publishes them."""
    with open(source, "rb") as reader, open(target, "wb") as writer:
        shutil.copyfileobj(reader, writer)
        writer.flush()
        os.fsync(writer.fileno())


SCRIPT_SOURCES = BINDING / "src/scripts/kotlin"
SCRIPT_COPIES = PROJECT / "scripts"


def deploy_state(deployed=DEPLOYED):
    """Everything a failed deploy has to leave alone: library, symbols, script copies, manifest, temp siblings."""
    dsym = Path(str(deployed) + ".dSYM")
    scanned = (deployed.parent, SCRIPT_COPIES, BUILT.parent)
    return {
        "library": digest(deployed) if deployed.exists() else None,
        "inode": deployed.stat().st_ino if deployed.exists() else None,
        "lib_uuid": macho_uuid(deployed) if deployed.exists() else None,
        "dsym": digest(dsym / "Contents/Info.plist") if dsym.exists() else None,
        "dsym_uuid": macho_uuid(dsym) if dsym.exists() else None,
        "scripts": {p.name: digest(p) for p in SCRIPT_COPIES.glob("*.kt")},
        "manifest": digest(LOGS / "deployment.json") if (LOGS / "deployment.json").exists() else None,
        "leftovers": sorted(p.name for directory in scanned if directory.exists() for p in directory.iterdir()
                            if p.name.endswith((".staged", ".old"))),
    }


def staged_deploy(built=BUILT, deployed=DEPLOYED):
    """Publish library, symbols and script copies as one transaction, by rename, never into a mapped inode.

    `deployDebugMacos` is a Gradle `Copy`, so it opens the destination and rewrites its bytes. Measured on this
    machine (`verify-editor-rebuild`, phase 6): with a live Godot holding that inode, the write is not refused,
    the running process prints nothing — and the *next* process to map the path is killed by the page validator
    (`EXC_BAD_ACCESS`, `SIGKILL (Code Signature Invalid)`, `termination {namespace: CODESIGNING, indicator:
    Invalid Page}`). A copy to a sibling followed by `os.replace` publishes the same bytes through a new inode,
    which is the one thing a live process cannot observe. Returns (inode before, inode after).

    The three parts are one unit because the loader reads all three: the `.kt` copies describe the classes the
    dylib's permanent tables were compiled from, and the dSYM is what turns the dylib's UUID back into a file and
    line. Publishing them one at a time is how a project ends up holding a library whose symbols belong to the
    previous build — nothing prints, and the mistake is only noticed much later by `symbolicate`. So every part is
    first copied to a `.staged` sibling and proved to be the build product, the destinations are then swapped over
    with the old ones renamed to `.old`, and any failure after the first rename puts the `.old` bytes back.

    P5-16 — the library itself is published as `bin/debug/hot/<name>.<stamp>.dylib` (with its own dSYM beside it)
    and the deployed path becomes a **symlink** to it. An editor reloads a changed library on focus-in
    (`GDExtensionManager::reload_extensions`), and dyld answers a second `dlopen` of a path it already loaded with
    the image it already has — measured: a new inode at the same path still gave the old code back — so the only
    way a reload can reach the new code is a path whose real file is new. The `.gdextension` keeps naming the same
    path, and an export still copies a file of that name. The newest three versioned files are kept.
    """
    built_dsym = Path(str(built) + ".dSYM")
    dsym = Path(str(deployed) + ".dSYM")
    staged_lib = deployed.with_name(deployed.name + ".staged")
    staged_dsym = Path(str(dsym) + ".staged")
    old_lib = deployed.with_name(deployed.name + ".old")
    old_dsym = Path(str(dsym) + ".old")
    if not built_dsym.exists():
        raise RuntimeError(f"{built_dsym.name} is missing, so the link that just succeeded produced no symbols; "
                           "publishing that library would leave the project holding a dylib nobody can symbolicate")
    wanted = {p.name: p.read_bytes() for p in SCRIPT_SOURCES.glob("*.kt")}
    try:
        # Stage — nothing under the project has moved, so a failure here costs a rebuild and nothing else.
        copy_fsync(built, staged_lib)
        shutil.copytree(built_dsym, staged_dsym)
        if digest(staged_lib) != digest(built):
            raise RuntimeError("the staged library is not byte-for-byte the build output")
        staged_uuid = macho_uuid(staged_lib)
        if macho_uuid(staged_dsym) != staged_uuid:
            raise RuntimeError("the staged dSYM does not carry the staged library's UUID, so the pair would not "
                               "symbolicate")
        before = deployed.stat().st_ino if deployed.exists() else None
        previous = {p.name: p.read_bytes() for p in SCRIPT_COPIES.glob("*.kt")}
        try:
            # Publish — rename the destinations out of the way first, so no step ever writes into a mapped inode.
            hot = deployed.parent / "hot"
            hot.mkdir(exist_ok=True)
            versioned = hot / f"{deployed.stem}.{time.time_ns()}{deployed.suffix}"
            os.replace(staged_lib, versioned)
            shutil.copytree(staged_dsym, Path(str(versioned) + ".dSYM"))
            link = deployed.with_name(deployed.name + ".link")
            link.unlink(missing_ok=True)
            os.symlink(f"hot/{versioned.name}", link)
            if deployed.exists() or deployed.is_symlink():
                os.replace(deployed, old_lib)
            os.replace(link, deployed)
            if dsym.exists():
                os.rename(dsym, old_dsym)
            os.rename(staged_dsym, dsym)
            for name in sorted(wanted):
                target = SCRIPT_COPIES / name
                if not target.exists() or target.read_bytes() != wanted[name]:
                    target.write_bytes(wanted[name])
            for stale in sorted(set(previous) - set(wanted)):
                (SCRIPT_COPIES / stale).unlink()
        except BaseException:
            # Roll back: the `.old` renames are the backup, and the script copies are put back byte for byte. A
            # destination whose bytes already match is left alone, which is what lets this succeed when the file
            # that failed the publish is itself untouched (a read-only copy, a full volume).
            if deployed.exists() or deployed.is_symlink():
                deployed.unlink()
            if old_lib.exists() or old_lib.is_symlink():
                os.replace(old_lib, deployed)
            if dsym.exists():
                shutil.rmtree(dsym)
            if old_dsym.exists():
                os.rename(old_dsym, dsym)
            for added in sorted(set(wanted) - set(previous)):
                (SCRIPT_COPIES / added).unlink(missing_ok=True)
            for name in sorted(previous):
                target = SCRIPT_COPIES / name
                if not target.exists() or target.read_bytes() != previous[name]:
                    target.write_bytes(previous[name])
            raise
    finally:
        for leftover in (staged_lib, old_lib, deployed.with_name(deployed.name + ".link")):
            leftover.unlink(missing_ok=True)
        for tree in (staged_dsym, old_dsym):
            if tree.exists():
                shutil.rmtree(tree)
        prune_hot_libraries(deployed)
    return before, deployed.stat().st_ino


def prune_hot_libraries(deployed=DEPLOYED, keep=3):
    """Drop all but the newest `keep` versioned libraries (P5-16), never the one the deployed symlink names.

    Unlinking a file a running editor still maps is safe — the mapping keeps the inode alive — so an editor that has
    not reloaded yet loses nothing."""
    hot = deployed.parent / "hot"
    if not hot.is_dir():
        return
    current = deployed.resolve() if deployed.is_symlink() else None
    versions = sorted(hot.glob(f"{deployed.stem}.*{deployed.suffix}"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old in versions[keep:]:
        if current is not None and old.resolve() == current:
            continue
        old.unlink(missing_ok=True)
        if Path(str(old) + ".dSYM").exists():
            shutil.rmtree(Path(str(old) + ".dSYM"))
    # A dSYM whose library is gone serves nothing (measured: 46 orphaned bundles, ~600 MB, after a day of builds).
    for bundle in hot.glob(f"{deployed.stem}.*{deployed.suffix}.dSYM"):
        if not Path(str(bundle)[:-len(".dSYM")]).exists():
            shutil.rmtree(bundle)


def link_debug(name="build", sources=True):
    """Compile the debug library, and by default also refresh the deployed `.kt` copies.

    Both tasks are ones `deployDebugMacos` already depends on, so the staged path compiles byte-for-byte what the
    Copy path compiles; only the publication of the result differs.

    `sources=False` is the transactional shape. `deployScriptSources` is a Gradle `Copy`, so it publishes the `.kt`
    set before the library it belongs to exists — and a library publish that then fails leaves the project holding
    new sources against an old dylib, which the loader reads as one class list. `staged_deploy` publishes library,
    symbols and sources as one unit, so it asks for the link alone.
    """
    tasks = ["linkDebugSharedMacosArm64"] + (["deployScriptSources"] if sources else [])
    execute([str(BINDING / "gradlew"), "-p", str(BINDING), "--console=plain", *tasks], name,
            env=java_env(), timeout=GRADLE_TIMEOUT)


def build(release=False, staged=False):
    """Compile and deploy one variant, then prove the project loads exactly what Gradle produced.

    The two variants are not two names for one file: `.gdextension` carries `macos.debug.arm64` and
    `macos.release.arm64`, and the library selected at runtime is whichever entry's tags all match
    `OS::has_feature` with the longest tag list (core/extension/gdextension_library_loader.cpp:83-115, :295),
    so a debug product and a release product load different bytes. Each variant therefore gets its own
    deployment manifest — `debug_uuid` / `release_uuid` — and the export pass compares its product against
    the one for its own variant.

    `staged` is the editor-open path: the library reaches the project through a rename instead of through the
    destination's bytes, so a running Godot keeps the image it loaded while the next one gets the new one. It is
    debug-only because the debug library is the only one a resident editor maps (`debug` is a feature of the
    editor binary), and it is the only shape that does not need the developer to close the editor first. It is
    also a transaction over all three deployed parts — see [staged_deploy] — so a failure leaves the previous
    library, dSYM and `.kt` set together rather than a mixture of two builds.
    """
    if staged and release:
        raise RuntimeError("Staged deployment covers the debug library, the one a resident editor maps; "
                           "a release deploy has no live mapper to work around")
    task = "deployReleaseMacos" if release else "deployDebugMacos"
    built = RELEASE_BUILT if release else BUILT
    deployed = RELEASE_DEPLOYED if release else DEPLOYED
    uuid_key = "release_uuid" if release else "debug_uuid"
    manifest_name = "deployment-release.json" if release else "deployment.json"
    holders = library_holders(deployed) if deployed.exists() else []
    # A game a previous step started may still be exiting when the next step deploys (measured: P5-85's check
    # failed right after editor-loop on a pid that was gone a moment later). Give such a holder a short grace to
    # exit; one still holding the library after it is a real resident process and is refused as before.
    for _ in range(20):
        if not holders or staged:
            break
        time.sleep(0.5)
        holders = library_holders(deployed) if deployed.exists() else []
    if holders and not staged:
        raise RuntimeError(f"Godot (pid {' '.join(map(str, holders))}) is using the deployed library. "
                           "Close that Godot process before deploying, or use `dev.py build-staged`.")
    env = java_env()
    if staged:
        # Link only — `staged_deploy` publishes the sources with the library, so nothing lands before it decides to.
        link_debug(sources=False)
        staged_deploy(built, deployed)
    else:
        # The deployment task's source-copy dependency also waits for a successful link.
        execute([str(BINDING / "gradlew"), "-p", str(BINDING), "--console=plain", task],
                "build-release" if release else "build", env=env, timeout=GRADLE_TIMEOUT)
    if digest(built) != digest(deployed):
        raise RuntimeError(f"Deployed {task} dylib differs from the build output")
    originals = {p.name: digest(p) for p in SCRIPT_SOURCES.glob("*.kt")}
    copies = {p.name: digest(p) for p in SCRIPT_COPIES.glob("*.kt")}
    if originals != copies:
        raise RuntimeError("Deployed Kotlin sources differ from build inputs")
    dsym = Path(str(deployed) + ".dSYM")
    lib_uuid = macho_uuid(deployed)
    if macho_uuid(dsym) != lib_uuid:
        raise RuntimeError("dSYM UUID differs from the deployed dylib")
    manifest = {"dylib_sha256": digest(deployed), uuid_key: lib_uuid, "scripts": originals}
    (LOGS / manifest_name).write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"{'Release' if release else 'Build'} and deployment verified:", manifest["dylib_sha256"][:16])
    if not release:
        # Only the debug library is ever what the editor loads (`debug` is a feature of the editor binary), so
        # the extension cache the first editor run builds belongs to the debug variant and re-running it after
        # a release deploy would import nothing new.
        ensure_editor_import()


def with_test_opener(env):
    """P5-138 — every automated editor run records external-editor opens instead of launching anything.

    Without a configured `godot_kotlin/editor/external_command` the language used to call `OS.shellOpen` on the `.kt`,
    and macOS answered each debugger stop, frame click and Errors double-click with a modal "no application to open
    break_store.kt" dialog on the user's desktop. `GODOT_KOTLIN_TEST_OPENER` makes the language and the build panel
    append `file:line:col` to a log instead (a run that needs its own file sets the variable itself).
    """
    env = dict(os.environ if env is None else env)
    env.setdefault("GODOT_KOTLIN_TEST_OPENER", str(LOGS / "editor-opener.log"))
    return env


def reset_editor_session():
    """Forgets the scenes the editor would restore, so the scene named on the command line is the edited one.

    `editor_layout.cfg` (git-ignored, written at every editor exit) keeps `[EditorNode] open_scenes`/`current_scene`,
    and the editor restores them *over* the scene passed on the command line: one standalone `editor-tool` run left
    `current_scene="res://scene/tool_preview.tscn"`, and the next `editor-placeholder` step edited `ToolPreview` and
    failed on `Node not found: "Player"`, and `editor-hot-reload` then parked the restored ToolPreview's tool instance
    as a second one (P5-104 validation). Every editor launch therefore starts here ([execute] and the two direct
    `Popen` launches). Only those two keys are dropped; the dock layout stays.
    """
    layout = PROJECT / ".godot/editor/editor_layout.cfg"
    if not layout.exists():
        return
    lines = layout.read_text().splitlines(keepends=True)
    kept = [line for line in lines if not line.startswith(("open_scenes=", "current_scene="))]
    if kept != lines:
        layout.write_text("".join(kept))


def verify_native_extension_coexistence():
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-native-coexistence-") as directory:
        project = Path(directory)
        extension = Path("addons/godot-kotlin/godot_kotlin.gdextension")
        for relative in (extension, DEPLOYED.relative_to(PROJECT), Path("scripts/kotlin_item.kt")):
            target = project / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(PROJECT / relative, target)
        cache = project / ".godot"
        cache.mkdir()
        (cache / "extension_list.cfg").write_text(f"res://{extension.as_posix()}\n")
        (project / "project.godot").write_text(
            'config_version=5\n[application]\nconfig/name="Native coexistence"\n'
            '[godot_kotlin]\nscripts/package="test.project"\n'
            '[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
        shutil.copy2(ROOT / "parity/native_coexistence_driver.gd", project / "driver.gd")
        (project / "fixture.gdextension").write_text(
            '[configuration]\nentry_symbol="coexistence_fixture_init"\ncompatibility_minimum="4.8"\n'
            '[libraries]\nmacos.arm64="res://libcoexistence.dylib"\n')
        execute(["xcrun", "clang", "-dynamiclib", "-arch", "arm64",
                 "-I", str(ROOT / "godot-api/4.8-beta3"),
                 str(ROOT / "parity/native_coexistence_fixture.c"), "-o", str(project / "libcoexistence.dylib")],
                "native-coexistence-build")
        env = os.environ.copy()
        env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
        output = execute([str(ENGINE), "--headless", "--path", str(project), "--quit-after", "60",
                          "--script", "res://driver.gd"], "native-coexistence", env=env)
    markers = [line for line in output.splitlines() if line.startswith("COEXISTENCE_NATIVE ")]
    if (markers != ["COEXISTENCE_NATIVE initialize", "COEXISTENCE_NATIVE deinitialize"]
            or "NATIVE_COEXISTENCE_RESULT failures=0" not in output
            or engine_diagnostic_lines(output) or "leaked at exit" in output):
        raise RuntimeError("Native extension coexistence failed; see logs/development/native-coexistence.log")
    print("native-coexistence: passed")


def verify_main_loop_virtuals():
    # Main::iteration runs physics before process, and still processes the final frame on a physics exit.
    # A fixed frame rate gives physics time to advance without depending on how fast the headless host runs.
    name = "main-loop-virtuals"
    for exit_from in ("process", "physics"):
        log = f"{name}-{exit_from}"
        env = dict(os.environ, GODOT_KOTLIN_MAIN_LOOP_EXIT=exit_from)
        output = execute([str(ENGINE), "--headless", "--path", str(PROJECT), "--fixed-fps", "30",
                          "--quit-after", "20", "--script", "res://scripts/kotlin_probe_main_loop.kt"], log, env=env)
        actual = [line.strip() for line in output.splitlines() if line.startswith("KOTLIN_MAIN_LOOP ")]
        physics_exit = str(exit_from == "physics").lower()
        final = (r"KOTLIN_MAIN_LOOP finalized frames=(?:[1-9]|1[0-9]) initialized=true "
                 r"physics_frames=3 valid_physics_delta=true" if exit_from == "physics" else
                 r"KOTLIN_MAIN_LOOP finalized frames=2 initialized=true "
                 r"physics_frames=[1-9][0-9]* valid_physics_delta=true")
        process_rows = actual[1:-1]
        complete = (len(actual) >= 3 and actual[0] == f"KOTLIN_MAIN_LOOP initialized physics_exit={physics_exit}"
                    and re.fullmatch(final, actual[-1])
                    and actual[-1].startswith(f"KOTLIN_MAIN_LOOP finalized frames={len(process_rows)} ")
                    and process_rows == [f"KOTLIN_MAIN_LOOP process frame={i} initialized=true"
                                         for i in range(1, len(process_rows) + 1)])
        if not complete or engine_diagnostic_lines(output):
            raise RuntimeError(f"{log}: unexpected lifecycle trace {actual}; see {LOGS / (log + '.log')}")
    print(f"{name}: passed")


def run_scene(scene, name, *, manual=False, expected=None, extra_env=None, residue=None, error_lines=None,
              quit_after=600, debugger=False):
    env = os.environ.copy()
    env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
    env.update(extra_env or {})
    if manual:
        env["GODOT_KOTLIN_MANUAL_LOADER"] = "1"
    debug_args = ["--debug"] if debugger else []
    output = execute([str(ENGINE), "--headless", *debug_args, "--path", str(PROJECT), "--quit-after", str(quit_after),
                      "res://scene/" + scene + ".tscn"], name, env=env, timeout=60)
    validate_scene_output(scene, name, output, expected=expected, extra_env=extra_env, residue=residue,
                          error_lines=error_lines)


def validate_scene_output(scene, name, output, *, expected=None, extra_env=None, residue=None, error_lines=None):
    if expected and expected not in output:
        raise RuntimeError(f"{name}: missing success marker {expected!r}")
    failure = (r"failures=[1-9]\d*|"
               r"(?:PHASE\w+|AUTOMATIC_LOADER|CREATION\w+|OWNERSHIP|TYPED_NODE|PREVIEW|THREADED|FAULT|DEFECT|"
               r"REFCOUNT|CLOSURE|CALLABLE|STRESS|THREADREF|ARRAY|OBJLIST|BOUNDARY|MEMBER|LEAK|EXPORT|API|SYNTAX|SOURCELESS|REBUILD|DEBUGGER)_FAIL|ERROR: automatic")
    if residue is None:
        failure = r"Leaked instance|leaked at exit|" + failure
    elif re.search(r"Leaked instance", output):
        raise RuntimeError(f"{name}: the engine named a leaked instance, which the leak case did not ask for")
    if re.search(failure, output):
        raise RuntimeError(f"{name}: failed checks or leaked objects; see {LOGS / (name + '.log')}")
    expected_errors = {
        "mesh_texture_virtuals_probe": [
            r"Required virtual method Mesh::_get_blend_shape_name must be overridden before calling\.",
            r"Required virtual method Mesh::_surface_get_array_index_len must be overridden before calling\.",
            r"Required virtual method Mesh::_surface_set_material must be overridden before calling\.",
            r"Required virtual method Mesh::_get_aabb must be overridden before calling\.",
            r"Required virtual method Texture2D::_get_width must be overridden before calling\.",
            r"Required virtual method Texture2D::_get_height must be overridden before calling\.",
        ],
        # P5-116 — the engine refusing a running game's extension reload: a tools build that is not the editor says
        # reloading is disabled, an export template that it needs an editor build (gdextension_manager.cpp:161-165).
        "reload_limit_probe": [r"GDExtension reloading is disabled\.", r"GDExtensions can only be reloaded in an editor build\."],
        "extension_virtuals_probe": [
            r"Error calling method from 'callv': 'ImageFormatLoaderExtension\(kotlin_image_format_loader\.kt\)::kotlin_echo_flags': Cannot convert argument 1 from float to int",
            r"Error calling method from 'callv': 'ImageFormatLoaderExtension\(kotlin_image_format_loader\.kt\)::kotlin_optional_flags': Cannot convert argument 1 from String to int",
            r"Error calling method from 'callv': 'ImageFormatLoaderExtension\(kotlin_image_format_loader\.kt\)::kotlin_nullable_default_flags': Cannot convert argument 1 from String to int",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_reverse_errors': Cannot convert argument 1 from Array to Array",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_echo_flag_map': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_reverse_nullable_errors': Cannot convert argument 1 from Array to Array",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_echo_nullable_flag_map': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_int_key_flags': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_int_key_nullable_flags': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_longs': Cannot convert argument 1 from Array to Array",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_long_names': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_long_indices': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_doubles': Cannot convert argument 1 from Array to Array",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_double_names': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_double_indices': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_booleans': Cannot convert argument 1 from Array to Array",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_boolean_names': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_boolean_indices': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_strings': Cannot convert argument 1 from Array to Array",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_string_names': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_string_indices': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_string_names_list': Cannot convert argument 1 from Array to Array",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_string_name_values': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_string_name_indices': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_node_paths': Cannot convert argument 1 from Array to Array",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_vector2s': Cannot convert argument 1 from Array to Array",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_vector2is': Cannot convert argument 1 from Array to Array",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_long_rows': Cannot convert argument 1 from Array to Array",
            r"Error calling method from 'callv': 'GLTFDocumentExtension\(kotlin_gltf_extension\.kt\)::_import_node': Cannot convert argument 3 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'GLTFDocumentExtension\(kotlin_gltf_extension\.kt\)::_parse_node_extensions': Cannot convert argument 3 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'GLTFDocumentExtension\(kotlin_gltf_extension\.kt\)::_parse_texture_json': Cannot convert argument 2 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_long_rows': Cannot convert argument 1 from Array to Array",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_string_rows': Cannot convert argument 1 from Array to Array",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_boolean_rows': Cannot convert argument 1 from Array to Array",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_(named|indexed)_(nullable_)?boolean_rows': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_long_row_map': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_long_row_map': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_int_key_long_row_map': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_int_key_nullable_long_row_map': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_echo_named_error_rows': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_echo_indexed_flag_rows': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_echo_nonnull_enum_rows': Cannot convert argument 1 from Array to Array",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_echo_named_nonnull_error_rows': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_echo_indexed_nonnull_flag_rows': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_boolean_rows': Cannot convert argument 1 from Array to Array",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_packed_string_rows': Cannot convert argument 1 from Array to Array",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_node_path_names': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_vector2_names': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_vector2i_names': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_node_path_indices': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_vector2_indices': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_vector2i_indices': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_ints': Cannot convert argument 1 from Array to Array",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_int_names': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_int_indices': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_(shorts|bytes|ubytes|ushorts|uints)': Cannot convert argument 1 from Array to Array",
            r"Error calling method from 'callv': 'Resource\(kotlin_resource_lifecycle\.kt\)::kotlin_nullable_(short|byte|ubyte|ushort|uint)_(names|indices)': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error loading image: 'user://p5-231-bad-[0-9]+\.kpix'",
            r"Error calling method from 'callv': 'MultiplayerPeerExtension\(kotlin_packet_peer\.kt\)::kotlin_echo_packet': Cannot convert argument 1 from PackedInt32Array to PackedByteArray",
            r"Error calling method from 'callv': 'AnimationNodeExtension\(kotlin_animation_extension\.kt\)::kotlin_echo_float64': Cannot convert argument 1 from PackedFloat32Array to PackedFloat64Array",
        ],
        # P3-2c — case B hands a Node2D to a `CharacterBody2D?` parameter on purpose; `Object::callv` reports the
        # refusal with an ERR_FAIL that is not debug-gated, so both variants print this one line.
        "base_probe": [r"Error calling method from 'callv': 'Control\(hud_panel\.kt\)::kotlin_body_name': Cannot convert argument 1 from Object to Object",
                       r"Error calling method from 'callv': 'Node2D\(loadout\.kt\)::kotlin_equip': Cannot convert argument 1 from Object to Object",
                       r"Error calling method from 'callv': 'Node2D\(loadout\.kt\)::kotlin_icon_widths': Cannot convert argument 1 from Array to Array",
                       r"Error calling method from 'callv': 'Node2D\(loadout\.kt\)::kotlin_items_power': Cannot convert argument 1 from Array to Array",
                       r"Error calling method from 'callv': 'Node2D\(loadout\.kt\)::kotlin_maybe_count': Cannot convert argument 1 from String to int",
                       r"Error calling method from 'callv': 'Node2D\(loadout\.kt\)::kotlin_total_width': Cannot convert argument 2 from Object to Object",
                       # P5-14 — group H hands an ordinal the enum lacks; the refusal names the INT it expected.
                       r"Error calling method from 'callv': 'Node2D\(loadout\.kt\)::kotlin_next_stance': Cannot convert argument 1 from int to int",
                       # P5-30 — group H hands kotlin_int_math an INT outside Int's range.
                       r"Error calling method from 'callv': 'Node2D\(loadout\.kt\)::kotlin_int_math': Cannot convert argument 1 from int to int",
                       # Matrix 2.6 — group H hands Short/Byte parameters an INT outside their range.
                       r"Error calling method from 'callv': 'Node2D\(loadout\.kt\)::kotlin_short_sum': Cannot convert argument 1 from int to int",
                       r"Error calling method from 'callv': 'Node2D\(loadout\.kt\)::kotlin_byte_negate': Cannot convert argument 1 from int to int",
                       # Matrix 2.6 — narrow numeric containers with one out-of-range element.
                       r"Error calling method from 'callv': 'Node2D\(loadout\.kt\)::kotlin_int_list_sum': Cannot convert argument 1 from Array to Array",
                       r"Error calling method from 'callv': 'Node2D\(loadout\.kt\)::kotlin_byte_list_double': Cannot convert argument 1 from Array to Array",
                       r"Error calling method from 'callv': 'Node2D\(loadout\.kt\)::kotlin_short_map_bump': Cannot convert argument 1 from Dictionary to Dictionary",
                       # Matrix 2.6 — a non-null value for `Int?` still has to fit Int.
                       r"Error calling method from 'callv': 'Node2D\(loadout\.kt\)::kotlin_maybe_int': Cannot convert argument 1 from int to int",
                       # Matrix 2.6 (P5-86) — group H hands unsigned parameters a negative or too-large INT.
                       r"Error calling method from 'callv': 'Node2D\(loadout\.kt\)::kotlin_uint_add': Cannot convert argument 1 from int to int",
                       r"Error calling method from 'callv': 'Node2D\(loadout\.kt\)::kotlin_ubyte_next': Cannot convert argument 1 from int to int",
                       r"Error calling method from 'callv': 'Node2D\(loadout\.kt\)::kotlin_ulong_half': Cannot convert argument 1 from int to int",
                       # Matrix 2.6 (P5-97) — out-of-range unsigned elements, and a ULong element above Long.MAX in a return.
                       r"Error calling method from 'callv': 'Node2D\(loadout\.kt\)::kotlin_ubyte_list_next': Cannot convert argument 1 from Array to Array",
                       r"Error calling method from 'callv': 'Node2D\(loadout\.kt\)::kotlin_ulong_map_half': Cannot convert argument 1 from Dictionary to Dictionary",
                       r"Error calling method from 'callv': 'Node2D\(loadout\.kt\)::kotlin_ulong_list_overflow': Method not found",
                       # Matrix 1.13 — group H hands a GodotSignal parameter a Callable.
                       r"Error calling method from 'callv': 'Node2D\(loadout\.kt\)::kotlin_signal_info': Cannot convert argument 1 from Callable to Signal"],
        "nullable_ulong_probe": [
            r"Error calling method from 'callv': 'Resource\(kotlin_nullable_ulong_store\.kt\)::kotlin_values': Cannot convert argument 1 from Array to Array",
            r"Error calling method from 'callv': 'Resource\(kotlin_nullable_ulong_store\.kt\)::kotlin_(names|indices)': Cannot convert argument 1 from Dictionary to Dictionary",
            r"Error calling method from 'callv': 'Resource\(kotlin_nullable_ulong_store\.kt\)::kotlin_overflow_(values|names|indices)': Method not found",
        ],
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
        # Matrix 5.7 — a Kotlin script method that throws is also reported as an engine script error naming the
        # `.kt` declaration (`print_script_error`, not debug-gated): one more line per deliberate throw in these five.
        "ownership_smoke": [r"Kotlin script \w+\.\S+ failed: ", r"Error calling deferred method: 'Node2D\(player\.kt\)::kotlin_use_captured': Method not found"],
        "fault_probe": [r"Kotlin script \w+\.\S+ failed: ", r"Invalid call\. Nonexistent function 'kotlin_(state|ping) \(via call\)' in base 'Node2D \(fault_probe\.kt\)'"],
        "refcount_probe": [r"Invalid type in function 'kotlin_(take_node|count) \(via call\)"],
        # P5-326 (matrix 2.8) — the ONE refusal this driver asks for: NIL handed to the NON-NULL `Node` spelling.
        # Wording observed in logs/development/null-semantics-probe.log, not guessed. "argument 2" is the `call`
        # builtin's own offset: gdscript_vm.cpp:1983-1984 adds 1 because argument 1 is the method name. The whole
        # report block (:1964-2016) is `#ifdef DEBUG_ENABLED`, so a release template prints nothing here.
        "null_semantics_probe": [r"Invalid type in function 'kotlin_take_node \(via call\)' in base 'Resource \(null_semantics_store\.kt\)'\. Cannot convert argument 2 from Nil to Object\."],
        # P5-327 (matrix 6.3) — the THREE duplicate-connect refusals this driver asks for: the same method callable
        # twice, a second bind of one method, and the GDScript twin twice. Wording observed in
        # logs/development/signal-ownership-probe.log, not guessed. `ERR_FAIL_V_MSG` (core/object/object.cpp:1630) is
        # NOT inside `#ifdef DEBUG_ENABLED` — the only nearby conditional is TOOLS_ENABLED at :1608-1615 — so a
        # release template prints the same three, pinned in `RELEASE_ERROR_LINES`.
        "signal_ownership_probe": [r"Signal 'kotlin_ping' is already connected to given callable 'Node\(signal_ownership_store\.kt\)::kotlin_(on_ping|plain)' in that object\.",
                                   r"Signal 'twin_ping' is already connected to given callable 'Node\(signal_ownership_probe\.gd\)::_tally_ping' in that object\."],
        # A-h hands nine arguments the container boundary refuses. Each one is the engine reporting a refusal we
        # asked for; the wording for an ARRAY/DICTIONARY-vs-ARRAY miss is gdscript_vm.cpp:138-143's own.
        "array_probe": [r"Invalid type in function 'kotlin_\w+ \(via call\)'"],
        # F hands five element mismatches and G hands an array holding a freed node. Both are refusals the driver
        # asks for; the wording is GDScript's `_get_call_error` again, and J's refused *return* prints nothing.
        "object_list_probe": [r"Invalid type in function 'kotlin_\w+ \(via call\)'"],
        # D hands an INT to a StringName parameter, H three element/key misses, I three typed arrays whose element
        # fails the class test. M then asks a name getter for an INT *inside* a closure, which raises at the boundary
        # and is reported by `emit_signalp`. All are refusals this driver asks for.
        "boundary_probe": [r"Kotlin script \w+\.\S+ failed: ", r"Invalid type in function 'kotlin_\w+ \(via call\)'",
                           r"Error calling from signal 'gd_\w+' to callable"],
        # The leak cases leave a `Script` pinned by the instance that never got its siFree, so the engine
        # reports one resource still in use. `residue` below pins the count, so listing it here cannot hide a
        # wrong number.
        "leak_probe": [r"\d+ resources? still in use at exit"],
        # G deliberately faults a connected closure twice — wrong arity, then a handler that throws — and H
        # connects a signal that does not exist. Each one is the engine reporting a refusal it made itself.
        "closure_probe": [r"Kotlin script \w+\.\S+ failed: ", r"Error calling from signal 'kotlin_damaged' to callable",
                          r"Attempt to connect nonexistent signal 'no_such_signal'"],
        # D hands an INT where the table declares a `Callable`; K calls a handout whose owner already died, which
        # `Callable::callp` refuses before the function pointer (core/variant/callable.cpp:51-58). Both wordings
        # are GDScript's `_get_call_error` (modules/gdscript/gdscript_vm.cpp:122-154).
        # O (P5-95) hands an INT inside a `List<Callable>`, refused as the whole argument.
        # Q (P5-98) hands an INT as a `vararg hooks: Callable` element.
        "callable_probe": [r"Invalid type in function 'kotlin_fire(?:_all|_each)? \(via call\)'",
                           r"Attempt to call function '<CallableCustom> \(Callable\)' on a null instance"],
        # F asks a typed getter for the wrong shape and G1 emits zero arguments at a legacy closure. Each refusal is
        # raised in Kotlin, and `emit_signalp` reports the callable that answered an error.
        "signal_args_probe": [r"Kotlin script \w+\.\S+ failed: ", r"Error calling from signal 'gd_\w+' to callable"],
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
        # w5 asks a Kotlin method to throw after it has written an exported field: the boundary catches it, answers
        # INVALID_METHOD, and the engine reports the deferred call it could not complete. The lease the write took has
        # to survive that unwind, which is what the case measures.
        "export_probe": [r"Kotlin script \w+\.\S+ failed: ", r"Error calling deferred method: 'Node2D\(export_holder\.kt\)::kotlin_write_then_fail': Method not found"],
        # J asks for a hash this engine has no bind for, and the engine itself prints the miss before our reader turns
        # it into "Missing Godot method". M4 asks for the same stale triple with nothing else in the call, so the
        # miss prints twice — once per lookup. Nothing else may error: the first run of this case also carried 24
        # `Getting Variant conversion function with invalid type` lines, which were this binding asking the engine for
        # a NIL conversion function on every `void` return. The count below pins that these two are the only lines.
        # P5-144 — X9's negative write of a String into a typed RID array, once from Kotlin and once from GDScript:
        # the engine refuses each element conversion (core/variant/array.cpp `assign`) with one line apiece.
        "api_probe": [r"Method 'Label\.get_text' has changed and no compatibility fallback has been provided",
                      r"Unable to convert array index 0 from 'String' to 'RID'"],
        # Case C hands eleven counts that fall outside every window under the name and case I three values the
        # declared type refuses. Each line is GDScript's `_get_call_error` for a call this driver asked for; the
        # "(via call)" ones carry an argument index one higher than the direct twin (gdscript_vm.cpp:1984) and
        # `callv` reports through `Object::callv`'s own wrapper because that wrapper keeps its `CallError` local.
        # P2-1 case E: a Vector3 handed to a Vector2 parameter, refused at its index (debug-only `_get_call_error`).
        "math_probe": [r"Invalid type in function 'kotlin_add \(via call\)' in base 'Node \(math_store\.kt\)'\. Cannot convert argument 2 from Vector3 to Vector2"],
        "arity_probe": [
            r"Invalid call to function 'arity_\w+( \(via call\))?' in base 'Node2D \(arity_store\.kt\)'\. Expected [12] argument",
            r"Invalid call to function 'Node2D\(arity_store\.kt\)::arity_greet \(Callable\)'\. Expected 2 argument",
            r"Error calling method from 'callv': 'Node2D\(arity_store\.kt\)::arity_plain': Method expected 1 argument",
            r"Invalid type in function 'arity_\w+( \(via call\))?' in base 'Node2D \(arity_store\.kt\)'\. Cannot convert argument [23] from (Nil|String) to int",
            # P1-6 group N: a RefCounted handed to a `Node?` parameter is still the wrong class.
            r"Invalid type in function 'arity_maybe_node \(via call\)' in base 'Node2D \(arity_store\.kt\)'\. The Object-derived class of argument 2 \(RefCounted\) is not a subclass of the expected argument class",
        ],
        # D asks for the one load the registry refuses, and the engine prints the refusal twice — `_load`'s own
        # "Failed loading resource" and `ResourceLoader`'s wrapper. The count below pins that these two are the only
        # lines, so a third failure elsewhere cannot hide behind them.
        "sourceless_probe": [r"Failed loading resource: res://scripts/no_such_script\.kt",
                             r"Error loading resource: 'res://scripts/no_such_script\.kt'"],
        # B7a's mixed state: the `.kt` is on disk but the mapped image's registry never recorded it, so the load is
        # refused and the engine prints that refusal once. The `before` run passes `error_lines=1` for exactly this
        # line (unlike `sourceless_probe`, whose loader failure adds a wrapper line); the `after` run passes
        # `error_lines=0`, which is what makes the pair a claim about the image rather than about the file.
        "animation_node_children_probe": [r'Condition "E\.name\.is_empty\(\)" is true\. Continuing\.'],
        "editor_rebuild_probe": [r"Failed loading resource: res://scripts/late_probe\.kt"],
        # B7b asks for two lines in a debug engine and no more. Case E's `push_error` is the only way to make the
        # engine's own print path ask a language for its frames (`_err_print_error` →
        # `ScriptServer::capture_script_backtraces(false)`, core/error/error_macros.cpp:126), so the error is the
        # instrument, not an accident. Case F calls a method whose Kotlin body throws; `siCall` answers
        # INVALID_METHOD for it and GDScript's `_get_call_error` words that as a nonexistent function
        # (modules/gdscript/gdscript_vm.cpp:122-154) — the same wording fault_probe whitelists. That second line is
        # debug-only, so a release template prints one; the per-variant count is pinned below and in
        # `RELEASE_ERROR_LINES`, so a third failure cannot ride along in either.
        # Matrix 6.11 — case E's bound handler throws on purpose, once per emission (two emissions); the engine's
        # emit loop prints it with an ERR_PRINT that is not debug-gated and carries on to the next connection.
        "bind_probe": [r"Kotlin script \w+\.\S+ failed: ", r"Error calling from signal 'pinged' to callable: 'Object\(bind_store\.kt\)::kotlin_bound_throw': Method not found\."],
        "lazy_debug_probe": [r"Kotlin script LazyFailedStore\.<init> failed: lazy-constructor-deliberate-failure"],
        "debugger_probe": [r"Kotlin script \w+\.\S+ failed: ", r"debugger_probe: deliberate engine error inside a Kotlin frame",
                           r"Invalid call\. Nonexistent function 'debug_throw \(via call\)' in base 'Node \(debug_store\.kt\)'"],
        # P5-331 (matrix 6.5): exactly one refusal is asked for — the missing-file cell of the background-loading
        # driver — and it is a PAIR, not the line a first reading of _load predicts. The base
        # ResourceFormatLoader::recognize_path matches by extension (core/io/resource_loader.cpp:62-80), so the text
        # loader claims .tres, :285-288 sets found = true and :317's ERR_FAIL_COND_V_MSG(found, …) fires before the
        # `Resource file not found` branch at :325 is ever reached. Measured in logs/development/threaded-probe.log:
        # the inner `Cannot open file '<path>'.` (scene/resources/resource_format_text.cpp:1404) and the outer
        # `Failed loading resource: <path>.` (:317). The path stays `user://…` in both projects — the engine prints
        # the resource path, not the localized one — so these patterns are project-stable. Every other cell is
        # silent: token erasure and unknown-path lookups are print_verbose (resource_loader.cpp:893-896, :941-948)
        # and the scripting get wrapper drops the Error (core/core_bind.cpp:73-77).
        "threaded_probe": [r"Cannot open file 'user://thr_probe/missing\.tres'\.",
                           r"Failed loading resource: user://thr_probe/missing\.tres\."],
    }
    # Both scans below go through `engine_diagnostic_lines`, so a diagnostic the merged stdout/stderr pipe glued to
    # the tail of another line is counted here exactly where the release table counted it.
    reported = engine_diagnostic_lines(output)
    for line in reported:
        if not any(re.search(pattern, line) for pattern in expected_errors.get(scene, [])):
            raise RuntimeError(f"{name}: unexpected engine error: {line}")
    reported = len(reported)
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
        # P1-5 adds group V's two (a short vararg call and a wrong-shaped vararg element), P1-6 group N's one (a
        # wrong class for a nullable object parameter).
        if reported != 17:
            raise RuntimeError(f"{name}: {reported} refusal lines, expected the seventeen the cases ask for")
    elif scene == "math_probe":
        if reported != 1:
            raise RuntimeError(f"{name}: {reported} engine error lines, expected the one wrong-kind refusal of case E")
    elif scene == "sourceless_probe":
        # Exactly the two lines the refused path asks for. A registered path that fell into the refusal branch would
        # add its own pair here, which is what makes this more than a whitelist.
        if reported != 2:
            raise RuntimeError(f"{name}: {reported} engine error lines, expected the two the refused path asks for")
    elif scene == "api_probe":
        # Case J and case M4 each ask for a stale `Label.get_text` hash, and the engine prints the miss for each;
        # X9 (P5-144) asks for two refused typed-array element conversions.
        if reported != 4:
            raise RuntimeError(f"{name}: {reported} engine error lines, expected the two stale-hash lookups and the two X9 refusals")
    elif scene == "signal_ownership_probe":
        # P5-327 (matrix 6.3): exactly the three duplicate-connect refusals the cases ask for. The count is what
        # makes the whitelist say "identity was exercised three times" rather than "a refusal happened somewhere":
        # a driver that skipped `_bind_identity` or `_twin_identity` would still print `failures=0`.
        if reported != 3:
            raise RuntimeError(f"{name}: {reported} engine error lines, expected the three duplicate-connect refusals")
    if scene == "api_probe":
        # M is the Variant-slot accounting case, and the markers are what make it load-bearing — a driver that never
        # reached them would still print `failures=0`. The arithmetic is re-derived here rather than trusted from the
        # scene's own `_check`s, because the claim is about the binding, not about the driver.
        #
        # There are two kinds of marker, and the split is not decoration. `API_SLOTS` is the *process-wide* ledger;
        # one `store.call(...)` from GDScript spends on the order of a hundred slots in the dispatch path before
        # `callGenerated` carves its single return slot, so a process-wide delta around one call measures the
        # boundary. Per-call attribution therefore comes from `API_SLOT_CALL`, whose `slots=`/`ret=` suffixes
        # `api_store.kt`'s `measured` takes around the one `EngineCall` it wrapped, inside Kotlin.
        number = r"\d+(?:\.\d+)?"
        ledger = re.findall(
            rf"^API_SLOTS (M\d+) alloc=({number}) destroyed=({number}) skipped=({number}) "
            rf"repeat=({number}) ret=({number}) ret_unconstructed=({number})$", output, re.MULTILINE)
        if [found[0] for found in ledger] != ["M0", "M7"]:
            raise RuntimeError(f"{name}: the slot ledger printed {[found[0] for found in ledger]}, expected M0 and M7")
        if any(float(found[3]) or float(found[4]) or float(found[6]) for found in ledger):
            raise RuntimeError(f"{name}: a Variant slot was released unconstructed or twice: {ledger}")
        calls = re.findall(
            rf"^API_SLOT_CALL (M\d) slots=(\d+)/(\d+)/(\d+)/(\d+) ret=(\d+)/(\d+) answer=(.*)$",
            output, re.MULTILINE)
        if [found[0] for found in calls] != ["M1", "M2", "M3", "M4", "M5", "M6"]:
            raise RuntimeError(f"{name}: the measured calls printed {[found[0] for found in calls]}, expected M1..M6")
        # M1 is the positive and M5 the engine's own refusal; both reach `object_method_bind_call`, which
        # placement-constructs its return unconditionally (core/extension/gdextension_interface.cpp:1341), so each
        # owes exactly one carve and one release of the *return* slot. M5's three total slots are its own argument:
        # a `StringName` is written through a String Variant intermediate (two slots, the intermediate destroyed
        # inside the writer) plus the return. M2 (wrong class), M3 (dead receiver), M4 (stale hash) and M6 (arity)
        # are refused by `objectOf`/`method`/`callGenerated`'s own guard, all of which resolve before the slot
        # exists, so no return slot is carved at all. "It did not crash" is not the evidence and cannot be: a NIL
        # Variant is four zero bytes on a single-precision build, a `memScoped` frame usually leaves zeros, and
        # `variant_destroy` over zeros destroys a NIL and prints nothing — so the old order was invisible rather
        # than merely survivable.
        #
        # `ret` is what carries that, not `slots`: a stale hash makes the engine `ERR_PRINT`, `_err_print_error` asks
        # every registered language for its backtrace (core/error/error_macros.cpp:126), and this binding's own
        # `debug_*` virtuals carve nine slots getting there. All nine are constructed and released and none is a
        # return slot, so M4 pins `ret` and the two invariants below rather than a `carved` that belongs to the
        # diagnostic path.
        for case, carved, released, skipped, repeated, ret, ret_unconstructed, answer in calls:
            if int(skipped) or int(repeated) or int(ret_unconstructed):
                raise RuntimeError(f"{name}: {case} released a slot nothing constructed, or one twice, or a "
                                   f"generated return slot unconstructed: slots={carved}/{released}/{skipped}/"
                                   f"{repeated} ret={ret}/{ret_unconstructed} answer={answer!r}")
            if int(carved) != int(released):
                raise RuntimeError(f"{name}: {case} carved {carved} slots and released {released} around one "
                                   f"generated call that answered {answer!r}")
        returns = {found[0]: int(found[5]) for found in calls}
        carved_by_case = {found[0]: int(found[1]) for found in calls}
        expected = {"M1": (1, 1), "M2": (0, 0), "M3": (0, 0), "M5": (3, 1), "M6": (0, 0)}
        for case, (want_carved, want_returned) in expected.items():
            if returns[case] != want_returned or carved_by_case[case] != want_carved:
                raise RuntimeError(f"{name}: {case} carved {carved_by_case[case]} slots and {returns[case]} return "
                                   f"slots around one generated call, expected {want_carved} and {want_returned}")
        if returns["M4"] != 0:
            raise RuntimeError(f"{name}: M4 carved {returns['M4']} return slots — a stale-hash refusal reached "
                               f"`object_method_bind_call`")
        # M6 is the case the engine cannot answer: `MethodBind::call` reaches `call_with_variant_args_dv`, whose
        # TOO_MANY/TOO_FEW guards are inside `#ifdef DEBUG_ENABLED` (core/variant/binder_common.h:177-183,
        # :188-194), so on a release template an under-arity bind call indexes the bind's empty default-argument
        # vector at -1 (:201) instead of refusing. Measured, not argued: the release macOS product died there with
        # EXC_BREAKPOINT/SIGTRAP (logs/qoder-parity/p0-5-release-arity-before.log). The counter is what says the
        # refusal came from this binding rather than from the engine or from nothing at all.
        #
        # Read from the scene's own short marker rather than out of `API_TAIL_STATE`, because the iOS unified log
        # truncates a message that long mid-line (the `<…>` in logs/development/ios-api_probe.log is the channel's
        # marker) and this cell sits near the end of it: on the simulator the first version of this check reported
        # "no api_call_arity_refused cell" against a binary that had one. `-?` so a binary built before the cell
        # existed answers -1 here and fails, instead of the line simply not matching.
        arity = re.search(r"^API_ARITY_REFUSED=(-?\d+)$", output, re.MULTILINE)
        if arity is None:
            raise RuntimeError(f"{name}: the scene printed no API_ARITY_REFUSED marker, so the running binary's "
                               f"arity counter was never read independently of its own `_check`")
        if int(arity.group(1)) != 1:
            raise RuntimeError(f"{name}: the arity guard accounted for {arity.group(1)} refusals, expected the one "
                               f"M6 deliberately makes")
        # The bracket over the whole block, which is the only place a slot the per-call suffix forgot to count can
        # still be seen: everything carved between M0 and M7 — the four slots the two calls that reached the proc
        # spent, the nine the stale-hash diagnostic spent, plus whatever the dispatch path costs — was released
        # inside the same window.
        before, after = ledger
        carved_total = float(after[1]) - float(before[1])
        released_total = float(after[2]) - float(before[2])
        if carved_total != released_total or carved_total < 13:
            raise RuntimeError(f"{name}: the measured block carved {carved_total} slots and released "
                               f"{released_total}, expected the same number and at least the four the two calls "
                               f"that reached the proc spent plus the nine the stale-hash diagnostic spent")
        if float(after[5]) - float(before[5]) != 2:
            raise RuntimeError(f"{name}: the measured block carved {float(after[5]) - float(before[5])} return "
                               f"slots, expected the two generated calls that reached the proc")
        # B4's cross-check: the running binary prints the surface its own generated table carries, and that line has
        # to be the surface `:generateEngineApi` wrote into the coverage report. A dylib built from one table and
        # tested against another is the failure this batch would rather not discover by reading two files. It runs in
        # every variant: the table is compiled in, so the release dylib is a second target for the same claim.
        stats = re.search(r"API_STATS=classes=(\d+) methods=(\d+) properties=(\d+) skipped=(\d+)"
                          r" manifest=([0-9a-f]{16})", output)
        if stats is None:
            raise RuntimeError(f"{name}: the binary printed no API_STATS line")
        report = json.loads((LOGS / "api-coverage.json").read_text())
        totals = report["totals"]
        expected_stats = (str(totals["classes"]), str(totals["methodsGenerated"]),
                          str(totals["propertiesGenerated"]),
                          str(totals["methodsSkipped"] + totals["propertiesSkipped"]),
                          report["manifest"]["generated"][:16])
        if stats.groups() != expected_stats:
            raise RuntimeError(f"{name}: the binary reports classes={stats.group(1)} methods={stats.group(2)} "
                               f"properties={stats.group(3)} skipped={stats.group(4)} manifest={stats.group(5)} "
                               f"but api-coverage.json says {' '.join(expected_stats)} — rebuild the dylib from the "
                               f"current table")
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
    if scene == "debugger_probe":
        # B7b's developer-visible half. The driver's own assertions read `ScriptBacktrace` through GDScript, which
        # proves the answers; this proves the *engine* consumed them on the path a developer actually reads:
        # `Logger::log_error` prints `backtrace->format(3)` for every language and skips an empty one
        # (core/io/logger.cpp:72-76), so the block below can only appear because `_debug_get_current_stack_info`
        # answered a real frame while case E's `push_error` was being printed.
        #
        # The count is variant-aware here rather than pinned at two: a release template has no
        # `GDScriptFunction::_get_call_error` (modules/gdscript/gdscript_vm.cpp:121-176, `#ifdef DEBUG_ENABLED`), so
        # case F's `SCRIPT ERROR:` line is not compiled into it and `RELEASE_ERROR_LINES` carries the measured one.
        # When `error_lines` was passed the generic branch above already made exactly this compare.
        # Matrix 5.7 — case F's throw also prints the Kotlin script error itself (`print_script_error`), so three.
        if error_lines is None and reported != 3:
            raise RuntimeError(f"{name}: {reported} engine error lines, expected the three cases E and F ask for")
        # Which half of the line-number proof this run could make. The two cells must disagree: an export packs no
        # `.kt` (B6b's subject) and the source project has one, so `packed == source_text` means one half is being
        # reported as the other and everything below about "the product" or "the editor" is describing the wrong run.
        source = re.search(r"^DEBUGGER_SOURCE packed=(\d) source_text=(\d)$", output, re.MULTILINE)
        if source is None:
            raise RuntimeError(f"{name}: the scene printed no DEBUGGER_SOURCE marker, so nothing says whether case B "
                               f"could re-derive the declaration line or had to hand that to this validator")
        packed, source_text = int(source.group(1)), int(source.group(2))
        if packed == source_text:
            raise RuntimeError(f"{name}: DEBUGGER_SOURCE packed={packed} source_text={source_text} — an export packs "
                               f"no `.kt` and the source project has one, so the two cells must disagree")
        frame = re.search(r"DEBUGGER_B frames=1 func=debug_capture file=res://scripts/debug_store\.kt "
                          r"line=(\d+) declared=(-?\d+)", output)
        if frame is None:
            raise RuntimeError(f"{name}: the driver printed no case-B frame line")
        if source_text:
            if frame.group(1) != frame.group(2):
                raise RuntimeError(f"{name}: the driver read `fun debug_capture(` back as line {frame.group(2)} and "
                                   f"the frame reported {frame.group(1)}")
        elif frame.group(2) != "-1":
            raise RuntimeError(f"{name}: a sourceless run reported declared={frame.group(2)}, so the driver found "
                               f"`.kt` text the export is not supposed to pack")
        # The independent re-derivation, and in a product the only one. The frame's line comes out of the table the
        # build generated; reading the declaration back out of the *build input* on the host is a different process,
        # a different file and a different direction, so it also catches a library compiled from an older source —
        # which the driver's own read cannot do in either half, since it reads the deployed copy.
        host_capture = source_line("fun debug_capture(", SCRIPT_SOURCES / "debug_store.kt")
        host_throw = source_line("fun debug_throw(", SCRIPT_SOURCES / "debug_store.kt")
        if host_capture is None or host_throw is None:
            raise RuntimeError(f"{SCRIPT_SOURCES / 'debug_store.kt'} no longer declares `fun debug_capture(` and "
                               f"`fun debug_throw(`; the driver and this validator are edited with it or not at all")
        if int(frame.group(1)) != host_capture:
            raise RuntimeError(f"{name}: the running binary reported debug_capture on line {frame.group(1)} but "
                               f"{SCRIPT_SOURCES / 'debug_store.kt'} declares it on {host_capture} — the table "
                               f"compiled into this library was generated from a different source than the one on disk")
        printed = re.compile(r"^ {3}Kotlin backtrace \(most recent call first\):\n"
                             r" {7}\[0\] debug_capture \(res://scripts/debug_store\.kt:" + frame.group(1) + r"\)$",
                             re.MULTILINE)
        if printed.search(output) is None:
            raise RuntimeError(f"{name}: the engine printed no Kotlin backtrace for the error raised inside a Kotlin frame; "
                               f"see {LOGS / (name + '.log')}")
        # P5-338 — the delegated member rows, and the reason the marker is required here: the scene lists them, and the
        # only thing that distinguishes "a row naming the field" from "a row that read the field" is whether the
        # delegate's own `getValue` ran. `debug_delegate_reads` counts exactly that, and the rows are what the panel
        # actually received rather than what the expectation says they should be.
        delegate = re.search(r"^DEBUGGER_B_DELEGATE reads=(\d+) rows=(\[.*\])$", output, re.MULTILINE)
        if delegate is None:
            raise RuntimeError(f"{name}: case B printed no delegate marker, so the delegated fields were never listed")
        if delegate.group(1) != "0":
            raise RuntimeError(f"{name}: listing the member rows ran a delegated getter {delegate.group(1)} time(s) — "
                               f"a breakpoint is not a place to run the author's code")
        if delegate.group(2) != '[["counted", "<delegated value>"], ["hidden", "<delegated value>"]]':
            raise RuntimeError(f"{name}: the two last member rows are {delegate.group(2)}, expected the public and the "
                               f"private delegated field each showing the marker instead of a value")
        # Case F's own marker, and the reason it is required rather than left to the driver's `failures=0`. The
        # engine refuses the throwing call and GDScript's VM aborts the function that made it, so when that call sat
        # inline among its assertions the case printed `failures=0` having run none of them — measured, in
        # logs/qoder-parity/b7b-debugger-after.log, where the whole B7b pass has no `DEBUGGER_F` runtime line at
        # all. The marker is what turns "no failure was reported" into "the assertions ran".
        thrown_frame = re.search(r"^DEBUGGER_F frames=(\d+) line=(-?\d+) case_b_line=(-?\d+)$", output, re.MULTILINE)
        if thrown_frame is None:
            raise RuntimeError(f"{name}: case F printed no frame marker, which is what a run looks like when the "
                               f"throwing call and its assertions share a GDScript function: the VM aborts that "
                               f"function at the refused call and `failures=0` arrives with none of them having run")
        if (thrown_frame.group(1), thrown_frame.group(2), thrown_frame.group(3)) != ("1", str(host_throw), str(host_capture)):
            raise RuntimeError(f"{name}: case F reported frames={thrown_frame.group(1)} line={thrown_frame.group(2)} "
                               f"case_b_line={thrown_frame.group(3)}, expected 1 and the {host_throw}/{host_capture} "
                               f"that {SCRIPT_SOURCES / 'debug_store.kt'} declares")
        thrown = len(re.findall(r"\[godot-kotlin\] Kotlin script DebugStore\.debug_throw failed: debug-boom", output))
        if thrown != 1:
            raise RuntimeError(f"{name}: {thrown} throw diagnostics, expected the one case F asks for")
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

# The imports every case file carries, whether it uses them or not: an unused import is a warning in Kotlin and a
# refusal in this generator would be a bug in the wrong file.
CASE_HEADER = (
    "package test.project\n\n"
    "import godot.scripting.Export\n"
    "import godot.scripting.GodotScript\n"
    "import godot.scripting.Signal\n\n"
)

# (case, file body, phrase the refusal has to carry[, companion files the case derives its chain from
#  [, how many refusal lines the case's own files may carry]]).
#
# Each phrase is matched inside a single output line, so Gradle cannot satisfy it by accident and the line it names
# is the line the developer has to edit. The phrases quote the rule, not the failure: `is required after a defaulted
# one` tells you what to change, "BUILD FAILED" does not.
#
# The optional count is the other half of a refusal's correctness: a rule that refuses the declaration it named *and*
# three ordinary lines around it is not a narrower rule, it is a louder one. Where the count is given, the case's own
# files have to carry exactly that many refusal lines — which is how `refused-same-named-factory` proves the shadow
# rule fires on the `RefCounted` call and leaves the plain `mutableListOf()` two lines below it alone.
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
    ("syntax-highlighting-outside-virtual", """
import godot.scripting.SyntaxHighlighting
class WrongSyntaxHighlightingReturn : GodotScript() {
    fun colors(): SyntaxHighlighting = SyntaxHighlighting(emptyMap())
}
""", "SyntaxHighlighting requires _get_line_syntax_highlighting(line: Long) on SyntaxHighlighter, "
       "or on a @Tool EditorSyntaxHighlighter"),
    # P5-345 — the runtime `SyntaxHighlighter` answers the same virtual as the editor's `@Tool` subclass, so the base is
    # no longer enough: `GDVIRTUAL1RC(Dictionary, _get_line_syntax_highlighting, int)`
    # (scene/resources/syntax_highlighter.h:52) is what the engine asks for, and `get_line_syntax_highlighting` falls
    # back to `_get_line_syntax_highlighting_impl` for anything else (:37-53). A runtime highlighter that colours the
    # engine's payload under another name is a method no caller has, so the gate keys on the spelling too.
    ("syntax-highlighting-runtime-name", """
import godot.api.SyntaxHighlighter
import godot.scripting.SyntaxHighlighting
class WrongSyntaxHighlightingName : SyntaxHighlighter() {
    fun colors(line: Long): SyntaxHighlighting = SyntaxHighlighting(emptyMap())
}
""", "SyntaxHighlighting requires _get_line_syntax_highlighting(line: Long) on SyntaxHighlighter, "
       "or on a @Tool EditorSyntaxHighlighter"),
    ("syntax-highlighting-argument", """
import godot.scripting.SyntaxHighlighting
class WrongSyntaxHighlightingArgument : GodotScript() {
    fun colors(value: SyntaxHighlighting) {}
}
""", "SyntaxHighlighting is a return-only value: it answers _get_line_syntax_highlighting on SyntaxHighlighter "
       "or on a @Tool EditorSyntaxHighlighter, and is never a parameter"),
    # P5-346b — the three refusals below are the same rule seen from its three triggers
    # (binding/script-tables.gradle.kts:6886-6900). `CodeCompletionOptions` names the engine's
    # `GDVIRTUAL1RC(TypedArray<Dictionary>, _filter_code_completion_candidates, TypedArray<Dictionary>)`
    # (scene/gui/code_edit.h:377, bound at scene/gui/code_edit.cpp:3223), and the engine routes that virtual by *name*
    # alone: `GDVIRTUAL_IS_OVERRIDDEN` (:3874) decides whether the internal branch runs, and the call at :3897 hands the
    # array it just built (:3882-3892) to whatever answers. So:
    #  * the *name* has to carry the *shape* — a `_filter_code_completion_candidates(flag: Boolean)` would be asked an
    #    `Array[Dictionary]` it cannot read, and the only thing that would say so is a runtime argument refusal;
    #  * the shape has to stay on a CodeEdit chain, where :3897 is the only caller it was written for;
    #  * a plain helper may not take the type either — the reader/writer pair is mounted for that one call site, and a
    #    `kotlin_remember(candidates)` would publish a method with no marshalling behind it.
    # `syntax-highlighting-argument` is the same shape of refusal for the P5-345 base.
    ("code-completion-filter-argument", """
import godot.api.CodeEdit
class WrongCompletionFilterArgument : CodeEdit() {
    fun _filter_code_completion_candidates(flag: Boolean) {}
}
""", "CodeCompletionOptions is the parameter and the return of CodeEdit._filter_code_completion_candidates"
       "(candidates: CodeCompletionOptions), and a method of that name or of that type has to keep that whole shape "
       "on a CodeEdit chain", [], 1),
    ("code-completion-options-outside-code-edit", """
import godot.scripting.CodeCompletionOptions
class WrongCompletionFilterOutsideCodeEdit : GodotScript() {
    fun _filter_code_completion_candidates(candidates: CodeCompletionOptions): CodeCompletionOptions = candidates
}
""", "CodeCompletionOptions is the parameter and the return of CodeEdit._filter_code_completion_candidates"
       "(candidates: CodeCompletionOptions), and a method of that name or of that type has to keep that whole shape "
       "on a CodeEdit chain", [], 1),
    ("code-completion-options-parameter", """
import godot.api.CodeEdit
import godot.scripting.CodeCompletionOptions
class WrongCompletionOptionsParameter : CodeEdit() {
    fun kotlin_remember(candidates: CodeCompletionOptions) {}
}
""", "CodeCompletionOptions is the parameter and the return of CodeEdit._filter_code_completion_candidates"
       "(candidates: CodeCompletionOptions), and a method of that name or of that type has to keep that whole shape "
       "on a CodeEdit chain", [], 1),
    ("multiplayer-rpc-payload-wrong-method", """
import godot.scripting.MultiplayerRpcPayload
class WrongRpcPayload : GodotScript() {
    fun receive(payload: MultiplayerRpcPayload) {}
}
""", "MultiplayerRpcPayload requires MultiplayerAPIExtension._rpc", [], 1),
    ("mesh-blend-shape-carrier-in-other-method", """
import godot.api.Mesh
import godot.scripting.MeshBlendShapeArrays
class WrongBlendShapeMethod : Mesh() {
    fun other(index: Long): MeshBlendShapeArrays = MeshBlendShapeArrays(0, emptyList())
}
""", "MeshBlendShapeArrays requires Mesh._surface_get_blend_shape_arrays(surface: Long): MeshBlendShapeArrays", [], 1),
    ("textserver-font-glyph-contours-wrong-result", """
import godot.api.TextServerExtension
import godot.scripting.RID
class WrongGlyphContours : TextServerExtension() {
    fun _font_get_glyph_contours(font: RID, size: Long, index: Long): Map<String, Long> = emptyMap()
}
""", "FontGlyphContours requires TextServerExtension._font_get_glyph_contours(font: RID, size: Long, index: Long): FontGlyphContours", [], 1),
    ("textserver-variation-axes-outside-virtual", """
import godot.scripting.FontVariationAxes
class WrongVariationAxes : GodotScript() {
    fun axes(): FontVariationAxes = FontVariationAxes(emptyList())
}
""", "FontVariationAxes requires TextServerExtension._font_supported_variation_list(font: RID): FontVariationAxes", [], 1),
    ("textserver-font-size-cache-info-wrong-result", """
import godot.api.TextServerExtension
import godot.scripting.RID
class WrongFontCacheInfo : TextServerExtension() {
    fun _font_get_size_cache_info(font: RID): List<Long> = emptyList()
}
""", "FontSizeCacheInfo requires TextServerExtension._font_get_size_cache_info(font: RID): FontSizeCacheInfo", [], 1),
    ("textserver-font-kerning-list-wrong-result", """
import godot.api.TextServerExtension
import godot.scripting.RID
class WrongFontKerningList : TextServerExtension() {
    fun _font_get_kerning_list(font: RID, size: Long): List<Long> = emptyList()
}
""", "TextServerExtension._font_get_kerning_list requires (font: RID, size: Long): List<Vector2i>", [], 1),
    ("visual-shader-code-wrong-port-type", """
import godot.api.Shader
import godot.api.VisualShader
import godot.api.VisualShaderNodeCustom
import godot.scripting.PackedStringArray
class WrongVisualShaderCode : VisualShaderNodeCustom() {
    fun _get_code(inputs: PackedStringArray, outputs: List<String>, mode: Shader.Mode, stage: VisualShader.Type): String = ""
}
""", "VisualShaderNodeCustom._get_code requires (List<String>, List<String>, Shader.Mode, VisualShader.Type): String", [], 1),
    ("visual-shader-options-wrong-result", """
import godot.api.VisualShaderNodeCustom
class WrongVisualShaderOptions : VisualShaderNodeCustom() {
    fun _get_property_options(index: Long): List<String> = emptyList()
}
""", "VisualShaderNodeCustom._get_property_options requires (index: Long): PackedStringArray", [], 1),
    ("visual-shader-global-wrong-mode", """
import godot.api.VisualShaderNodeCustom
class WrongVisualShaderGlobal : VisualShaderNodeCustom() {
    fun _get_global_code(mode: Long): String = ""
}
""", "VisualShaderNodeCustom._get_global_code requires (mode: Shader.Mode): String", [], 1),
    ("visual-shader-function-wrong-stage", """
import godot.api.Shader
import godot.api.VisualShaderNodeCustom
class WrongVisualShaderFunction : VisualShaderNodeCustom() {
    fun _get_func_code(mode: Shader.Mode, stage: Long): String = ""
}
""", "VisualShaderNodeCustom._get_func_code requires (mode: Shader.Mode, stage: VisualShader.Type): String", [], 1),
    ("gltf-convert-scene-node-wrong-result", """
import godot.api.GLTFDocumentExtension
import godot.api.GLTFNode
import godot.api.GLTFState
import godot.scripting.Node
class WrongGltfConvertSceneNode : GLTFDocumentExtension() {
    fun _convert_scene_node(state: GLTFState, gltfNode: GLTFNode, sceneNode: Node): Long = 1L
}
""", "GLTFDocumentExtension._convert_scene_node requires (state: GLTFState, gltfNode: GLTFNode, sceneNode: Node): Unit", [], 1),
    ("gltf-export-post-convert-wrong-root", """
import godot.api.GLTFDocumentExtension
import godot.api.GLTFState
import godot.api.GodotError
import godot.scripting.Node
class WrongGltfPostConvertRoot : GLTFDocumentExtension() {
    fun _export_post_convert(state: GLTFState, root: Node?): GodotError = GodotError.OK
}
""", "GLTFDocumentExtension._export_post_convert requires (state: GLTFState, root: Node): GodotError", [], 1),
    ("gltf-export-preserialize-wrong-result", """
import godot.api.GLTFDocumentExtension
import godot.api.GLTFState
class WrongGltfPreserializeResult : GLTFDocumentExtension() {
    fun _export_preserialize(state: GLTFState): Long = 0L
}
""", "GLTFDocumentExtension._export_preserialize requires (state: GLTFState): GodotError", [], 1),
    ("editor-import-output-wrong-method", """
import godot.scripting.EditorImportOutput
import godot.scripting.Node
class WrongImportOutput : Node() {
    fun remember(files: EditorImportOutput) {}
}
""", "EditorImportOutput requires EditorImportPlugin._import with both output arrays and a GodotError return", [], 1),
    ("gltf-import-post-parse-wrong-result", """
import godot.api.GLTFDocumentExtension
import godot.api.GLTFState
class WrongGltfImportResult : GLTFDocumentExtension() {
    fun _import_post_parse(state: GLTFState): Long = 0L
}
""", "GLTFDocumentExtension._import_post_parse requires (state: GLTFState): GodotError", [], 1),
    ("gltf-import-post-parse-wrong-state", """
import godot.api.GLTFDocumentExtension
import godot.api.GLTFState
import godot.api.GodotError
class WrongGltfImportState : GLTFDocumentExtension() {
    fun _import_post_parse(state: GLTFState?): GodotError = GodotError.OK
}
""", "GLTFDocumentExtension._import_post_parse requires (state: GLTFState): GodotError", [], 1),
    # P5-347a — `AnimationNodeParameters` names the engine's `GDVIRTUAL0RC(Array, _get_parameter_list)`
    # (scene/animation/animation_tree.h:193, bound at scene/animation/animation_tree.cpp:579, asked at :46). Unlike the
    # trio above it is never an argument — the reader/writer pair mounted for it only ever *answers* that call — so the
    # gate fires on the type rather than on the name (binding/script-tables.gradle.kts:6909-6939). Keying on the type is
    # what keeps the already-accepted `KotlinAudioParameters._get_parameter_list(): AudioStreamParameters` legal: the
    # name is shared by two engine classes with two different readers (`AudioStream`'s requires a seventh key,
    # `default_value`, scene/resources/audio/audio_stream.cpp:319-326), so the name alone pins nothing.
    ("animation-node-parameters-as-argument", """
import godot.scripting.AnimationNodeParameters
class WrongParametersArgument : GodotScript() {
    fun kotlin_remember(parameters: AnimationNodeParameters) {}
}
""", "AnimationNodeParameters is a return type only", [], 1),
    ("animation-node-parameters-on-audio-stream", """
import godot.api.AudioStream
import godot.scripting.AnimationNodeParameters
class WrongParametersBase : AudioStream() {
    fun _get_parameter_list(): AnimationNodeParameters = AnimationNodeParameters(emptyList())
}
""", "AnimationNodeParameters requires AnimationNode._get_parameter_list()", [], 1),
    # The name-negative: right chain, right type, another name. `AnimationNode::get_parameter_list` reaches the script
    # only through the bound virtual (:46), so a renamed answer is a method no caller has — and, unlike P5-346b's filter,
    # there is no renamed carrier to accept here: an argument-less return-only type cannot carry its shape without
    # claiming the call site, which is what `kotlin_custom_animation_node_unbound.kt` is for.
    ("animation-node-parameters-renamed", """
import godot.api.AnimationNode
import godot.scripting.AnimationNodeParameters
class WrongParametersName : AnimationNode() {
    fun kotlin_parameters(): AnimationNodeParameters = AnimationNodeParameters(emptyList())
}
""", "AnimationNodeParameters requires AnimationNode._get_parameter_list()", [], 1),
    # P5-347b — `AnimationNodeChildren` names the engine's `GDVIRTUAL0RC(Dictionary, _get_child_nodes)`
    # (scene/animation/animation_tree.h:192, bound at scene/animation/animation_tree.cpp:578, asked at :98 from the C++
    # reader `AnimationNode::get_child_nodes` (:96-105) that the hub calls at :857). The same two-part rule as the block
    # above, with the opposite reason in each half: the argument trigger fires because the *engine* never hands a script a
    # child table — `get_child_nodes` is not `bind_method`-ed, the only name in `_bind_methods` is the `GDVIRTUAL_BIND` —
    # so a reader for the type could not be mounted even if a caller existed; the base-class trigger fires because four
    # C++ classes replace the reader *without* chaining to the base (animation_blend_tree.cpp:1584,
    # animation_node_state_machine.cpp:1390, animation_blend_space_1d.cpp:153, animation_blend_space_2d.cpp:59), so a
    # script hung on one of those answers a call the hub can never reach. Requiring the literal `AnimationNode` base keeps
    # the spelling to the class this round drove; a non-shadowing subclass (an `AnimationNodeOneShot` script) would be
    # asked too and is deliberately not accepted until a driver shows it.
    ("animation-node-children-as-argument", """
import godot.scripting.AnimationNodeChildren
class WrongChildrenArgument : GodotScript() {
    fun kotlin_remember(children: AnimationNodeChildren) {}
}
""", "AnimationNodeChildren is a return type only", [], 1),
    ("animation-node-children-on-blend-tree", """
import godot.api.AnimationNodeBlendTree
import godot.scripting.AnimationNodeChildren
class WrongChildrenBase : AnimationNodeBlendTree() {
    fun _get_child_nodes(): AnimationNodeChildren = AnimationNodeChildren(emptyList())
}
""", "AnimationNodeChildren requires AnimationNode._get_child_nodes()", [], 1),
    # The name-negative: right chain, right type, another name — and, as in the quartet above, no renamed carrier can be
    # accepted instead, because a return-only argument-less type cannot carry its shape without claiming the call site.
    ("animation-node-children-renamed", """
import godot.api.AnimationNode
import godot.scripting.AnimationNodeChildren
class WrongChildrenName : AnimationNode() {
    fun kotlin_children(): AnimationNodeChildren = AnimationNodeChildren(emptyList())
}
""", "AnimationNodeChildren requires AnimationNode._get_child_nodes()", [], 1),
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
    ("engine-enum-default-wrong-owner",
     "class TmpEngineEnumDefaultWrongOwner : GodotScript() {\n"
     "    fun kotlin_error(result: godot.api.GodotError = godot.api.Key.A): Long = result.value\n"
     "}\n",
     "must name a constant as"),
    ("export-collection-default-computed-element",
     "class TmpExportCollectionDefaultComputedElement : GodotScript() {\n"
     "    @Export var values: List<Long> = listOf(1L + 2L)\n"
     "}\n",
     "must separate literal values with commas"),
    ("export-collection-default-unsigned-overflow",
     "class TmpExportCollectionDefaultUnsignedOverflow : GodotScript() {\n"
     "    @Export var values: Map<String, ULong> = mapOf(\"big\" to 9223372036854775808uL)\n"
     "}\n",
     "at most Long.MAX_VALUE"),
    ("export-collection-default-unsigned-long-suffix",
     "class TmpExportCollectionDefaultUnsignedLongSuffix : GodotScript() {\n"
     "    @Export var values: List<UInt> = listOf(1uL)\n"
     "}\n",
     "must be UInt literal in range"),
    ("export-collection-default-name-interpolation",
     "class TmpExportCollectionDefaultNameInterpolation : GodotScript() {\n"
     "    @Export var values: List<StringName> = listOf(StringName(\"name$word\"))\n"
     "    private val word = \"computed\"\n"
     "}\n",
     "with a plain string literal"),
    ("export-collection-default-narrow-overflow",
     "class TmpExportCollectionDefaultNarrowOverflow : GodotScript() {\n"
     "    @Export var values: Map<String, Byte> = mapOf(\"big\" to 128)\n"
     "}\n",
     "must be Byte literal in range"),
    ("engine-enum-collection-default-wrong-owner",
     "class TmpEngineEnumCollectionDefaultWrongOwner : GodotScript() {\n"
     "    @Export var errors: List<godot.api.GodotError> = listOf(godot.api.Key.A)\n"
     "}\n",
     "must name a constant as"),
    ("engine-enum-collection-default-computed-key",
     "class TmpEngineEnumCollectionDefaultComputedKey : GodotScript() {\n"
     "    @Export var errors: Map<String, godot.api.GodotError> = mapOf(key() to godot.api.GodotError.ERR_BUSY)\n"
     "    private fun key(): String = \"runtime\"\n"
     "}\n",
     "needs a plain string key followed by"),
    ("nullable-ulong-list-default-overflow",
     "class TmpPrimitiveCollectionExportNullableElement : GodotScript() {\n"
     "    @Export var values: List<ULong?> = listOf(null, 9223372036854775808uL)\n"
     "}\n",
     "must be ULong literal in range"),
    ("ulong-row-default-overflow",
     "class TmpULongRowDefaultOverflow : GodotScript() {\n"
     "    @Export var values: List<List<ULong>> = listOf(listOf(18446744073709551616uL))\n"
     "}\n",
     "requires a decimal ULong row cell"),
    ("nullable-int-collection-default-overflow",
     "class TmpNullableIntCollectionDefaultOverflow : GodotScript() {\n"
     "    @Export var values: List<Int?> = listOf(null, 2147483648)\n"
     "}\n",
     "must be Int literal in range"),
    ("nullable-short-collection-default-overflow",
     "class TmpNullableShortCollectionDefaultOverflow : GodotScript() {\n"
     "    @Export var values: List<Short?> = listOf(null, 32768)\n"
     "}\n",
     "must be Short literal in range"),
    ("nullable-byte-collection-default-underflow",
     "class TmpNullableByteCollectionDefaultUnderflow : GodotScript() {\n"
     "    @Export var values: Map<Long, Byte?> = mapOf(0L to null, 1L to -129)\n"
     "}\n",
     "must be Byte literal in range"),
    ("nullable-ubyte-collection-default-signed",
     "class TmpNullableUByteCollectionDefaultSigned : GodotScript() {\n"
     "    @Export var values: List<UByte?> = listOf(null, 1)\n"
     "}\n",
     "must be UByte literal in range"),
    ("nullable-ushort-collection-default-overflow",
     "class TmpNullableUShortCollectionDefaultOverflow : GodotScript() {\n"
     "    @Export var values: Map<String, UShort?> = mapOf(\"unset\" to null, \"large\" to 65536u)\n"
     "}\n",
     "must be UShort literal in range"),
    ("nullable-uint-collection-default-overflow",
     "class TmpNullableUIntCollectionDefaultOverflow : GodotScript() {\n"
     "    @Export var values: Map<Long, UInt?> = mapOf(0L to null, 1L to 4294967296u)\n"
     "}\n",
     "must be UInt literal in range"),
    ("nullable-string-collection-default-interpolated",
     "class TmpNullableStringCollectionDefaultInterpolated : GodotScript() {\n"
     "    private val suffix = \"sample\"\n"
     "    @Export var values: List<String?> = listOf(null, \"text $suffix\")\n"
     "}\n",
     "must be a plain string literal"),
    ("nullable-string-name-collection-default-interpolated",
     "class TmpNullableStringNameCollectionDefaultInterpolated : GodotScript() {\n"
     "    private val suffix = \"sample\"\n"
     "    @Export var values: List<StringName?> = listOf(null, StringName(\"name $suffix\"))\n"
     "}\n",
     "with a plain string literal"),
    ("nullable-node-path-collection-default-interpolated",
     "class TmpNullableNodePathCollectionDefaultInterpolated : GodotScript() {\n"
     "    private val suffix = \"sample\"\n"
     "    @Export var values: List<NodePath?> = listOf(null, NodePath(\"child/$suffix\"))\n"
     "}\n",
     "with a plain string literal"),
    ("nullable-vector2-collection-default-computed",
     "class TmpNullableVector2CollectionDefaultComputed : GodotScript() {\n"
     "    private val x = 1.0\n"
     "    @Export var values: List<Vector2?> = listOf(null, Vector2(x, 0.0))\n"
     "}\n",
     "decimal literal"),
    ("nullable-vector2i-collection-default-computed",
     "class TmpNullableVector2iCollectionDefaultComputed : GodotScript() {\n"
     "    private val x = 1\n"
     "    @Export var values: List<Vector2i?> = listOf(null, Vector2i(x, 0))\n"
     "}\n",
     "integer literal"),
    ("nullable-boolean-collection-default-integer",
     "class TmpNullableBooleanCollectionDefaultInteger : GodotScript() {\n"
     "    @Export var values: Map<Long, Boolean?> = mapOf(0L to null, 1L to 0L)\n"
     "}\n",
     "must be a literal of type Boolean"),
    ("nullable-double-collection-default-integer",
     "class TmpNullableDoubleCollectionDefaultInteger : GodotScript() {\n"
     "    @Export var values: List<Double?> = listOf(null, 1L)\n"
     "}\n",
     "must be a decimal literal"),
    ("nullable-double-int-key-collection-default-integer",
     "class TmpNullableDoubleIntKeyCollectionDefaultInteger : GodotScript() {\n"
     "    @Export var values: Map<Long, Double?> = mapOf(0L to null, 1L to 2L)\n"
     "}\n",
     "must be a decimal literal"),
    ("nullable-long-collection-default-expression",
     "class TmpNullableLongCollectionDefaultExpression : GodotScript() {\n"
     "    @Export var values: List<Long?> = listOf(null, 1L + 2L)\n"
     "}\n",
     "must separate literal values with commas"),
    ("engine-enum-collection-export-nullable-list-wrong-owner",
     "class TmpEngineEnumCollectionExportNullableListWrongOwner : GodotScript() {\n"
     "    @Export var errors: List<godot.api.GodotError?> = listOf(null, godot.api.Key.A)\n"
     "}\n",
     "must name a constant as"),
    ("engine-enum-collection-export-int-key-text",
     "class TmpEngineEnumCollectionExportIntKeyText : GodotScript() {\n"
     "    @Export var errors: Map<Long, godot.api.GodotError> = mapOf(\"0\" to godot.api.GodotError.ERR_BUSY)\n"
     "}\n",
     "must be an integer literal"),
    ("engine-enum-collection-export-nullable-int-key-wrong-owner",
     "class TmpEngineEnumCollectionExportNullableIntKeyWrongOwner : GodotScript() {\n"
     "    @Export var flags: Map<Long, godot.api.ImageFormatLoader.LoaderFlags?> = mapOf(0L to godot.api.Key.A)\n"
     "}\n",
     "must name a constant as"),
    ("engine-enum-collection-export-nullable-string-key-wrong-owner",
     "class TmpEngineEnumCollectionExportNullableStringKeyWrongOwner : GodotScript() {\n"
     "    @Export var flags: Map<String, godot.api.ImageFormatLoader.LoaderFlags?> = mapOf(\"unset\" to null, \"wrong\" to godot.api.Key.A)\n"
     "}\n",
     "must name a constant as"),
    ("engine-bitfield-export-or-wrong-owner",
     "class TmpEngineBitfieldExportOrWrongOwner : GodotScript() {\n"
     "    @Export var flags: godot.api.ImageFormatLoader.LoaderFlags = "
     "godot.api.ImageFormatLoader.LoaderFlags.FORCE_LINEAR or godot.api.Key.A\n"
     "}\n",
     "must name a constant as"),
    ("engine-bitfield-export-or-expression",
     "class TmpEngineBitfieldExportOrExpression : GodotScript() {\n"
     "    @Export var flags: godot.api.ImageFormatLoader.LoaderFlags = "
     "godot.api.ImageFormatLoader.LoaderFlags.FORCE_LINEAR or "
     "godot.api.ImageFormatLoader.LoaderFlags.CONVERT_COLORS and godot.api.ImageFormatLoader.LoaderFlags.FORCE_LINEAR\n"
     "}\n",
     "supports only named bitfield constants joined by"),
    ("engine-bitfield-default-expression",
     "class TmpEngineBitfieldDefaultExpression : GodotScript() {\n"
     "    fun kotlin_flags(flags: godot.api.ImageFormatLoader.LoaderFlags = "
     "godot.api.ImageFormatLoader.LoaderFlags.FORCE_LINEAR and "
     "godot.api.ImageFormatLoader.LoaderFlags.CONVERT_COLORS): Long = flags.value\n"
     "}\n",
     "supports only named bitfield constants joined by"),
    ("engine-bitfield-default-wrong-owner",
     "class TmpEngineBitfieldDefaultWrongOwner : GodotScript() {\n"
     "    fun kotlin_flags(flags: godot.api.ImageFormatLoader.LoaderFlags? = "
     "godot.api.ImageFormatLoader.LoaderFlags.FORCE_LINEAR or godot.api.Key.A): Long = flags?.value ?: 0L\n"
     "}\n",
     "must name a constant as"),
    ("engine-bitfield-collection-default-wrong-owner",
     "class TmpEngineBitfieldCollectionDefaultWrongOwner : GodotScript() {\n"
     "    @Export var flags: List<godot.api.ImageFormatLoader.LoaderFlags> = listOf("
     "godot.api.ImageFormatLoader.LoaderFlags.FORCE_LINEAR or godot.api.Key.A)\n"
     "}\n",
     "must name a constant as"),
    ("engine-bitfield-collection-default-expression",
     "class TmpEngineBitfieldCollectionDefaultExpression : GodotScript() {\n"
     "    @Export var flags: Map<String, godot.api.ImageFormatLoader.LoaderFlags> = mapOf("
     "\"disk\" to (godot.api.ImageFormatLoader.LoaderFlags.FORCE_LINEAR and "
     "godot.api.ImageFormatLoader.LoaderFlags.CONVERT_COLORS))\n"
     "}\n",
     "must close the named bitfield value"),
    ("engine-bitfield-collection-default-ungrouped-pair",
     "class TmpEngineBitfieldCollectionDefaultUngroupedPair : GodotScript() {\n"
     "    @Export var flags: Map<String, godot.api.ImageFormatLoader.LoaderFlags> = mapOf("
     "\"disk\" to godot.api.ImageFormatLoader.LoaderFlags.FORCE_LINEAR or "
     "godot.api.ImageFormatLoader.LoaderFlags.CONVERT_COLORS)\n"
     "}\n",
     "must parenthesize a bitfield combination"),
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
    # P5-31 — on a *script* class an unknown annotation is still refused (on a helper class it is Kotlin's own).
    ("unknown-annotation-on-script-class",
     "@Tagged(\"x\")\n"
     "class TmpUnknownAnnotationOnScript : GodotScript() {\n"
     "    fun kotlin_one(): Long = 1L\n"
     "}\n",
     "`@Tagged` is not one of the annotations this generator reads"),
    # A real Kotlin annotation this generator does not read (P1-9/P1-10 made `@Tool` and `@Rpc` real).
    ("unknown-annotation",
     "class TmpUnknownAnnotation : GodotScript() {\n"
     "    @Throws(IllegalStateException::class) fun kotlin_sync(): String = \"x\"\n"
     "}\n",
     "`@Throws` is not one of the annotations this generator reads"),
    ("second-script-class",
     "class TmpFirst : GodotScript() {\n"
     "    fun kotlin_one(): Long = 1L\n"
     "}\n"
     "\n"
     "class TmpSecond : GodotScript() {\n"
     "    fun kotlin_two(): Long = 2L\n"
     "}\n",
     "a second script class in one file is outside the subset"),
    # P1-11: a class with no script annotation and an unknown base is ordinary Kotlin (the compiler names an
    # unresolved base at file:line), so this case carries the `@Export` that makes it an attempted script.
    ("chain-missing-base",
     "class TmpChainMissingBase : TmpChainNothingHere() {\n"
     "    @Export var level: Long = 1\n"
     "    fun kotlin_child(): Long = 1L\n"
     "}\n",
     "which is neither an engine base (GodotScript or a wrapped engine class) nor a script class in",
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
    # P1-11: like chain-missing-base, the `@Export` is what marks this as an attempted script; a bare cycle of plain
    # classes is the Kotlin compiler's error.
    ("chain-cycle",
     "open class TmpChainCycleA : TmpChainCycleB() {\n"
     "    @Export var level: Long = 1\n"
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
    # #63: the other half of the same rule. An `override` is open *implicitly*, so the layer that closes a chain is
    # the one that says `final override` — and the refusal has to name that spelling rather than "is not `open`",
    # because the member the leaf is looking at does carry `override`. Three files, because "which layer closed it?"
    # is not a question one file can answer: the root is `open`, the middle closes, the leaf tries anyway.
    ("chain-override-final-implicit",
     "class TmpChainOverrideFinalImplicit : TmpChainImplicitMiddle() {\n"
     "    override fun kotlin_layer(): Long = 3L\n"
     "}\n",
     "is marked `final override`, which closes the chain",
     [("tmp_chain_implicit_middle.kt",
       "open class TmpChainImplicitMiddle : TmpChainImplicitRoot() {\n"
       "    final override fun kotlin_layer(): Long = 2L\n"
       "}\n"),
      ("tmp_chain_implicit_root.kt",
       "open class TmpChainImplicitRoot : GodotScript() {\n"
       "    open fun kotlin_layer(): Long = 1L\n"
       "}\n")],
     1),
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
    # The exported-property channel answers the same question with the same rule, so it gets its own three-layer case:
    # a `final override var` in the middle is what closes it, and the leaf's `@Export override var` is the attempt.
    ("chain-export-final-implicit",
     "class TmpChainExportFinalImplicit : TmpChainExportImplicitMiddle() {\n"
     "    @Export override var depth: Long = 3\n"
     "}\n",
     "is marked `final override`, which closes the chain",
     [("tmp_chain_export_implicit_middle.kt",
       "open class TmpChainExportImplicitMiddle : TmpChainExportImplicitRoot() {\n"
       "    @Export final override var depth: Long = 2\n"
       "}\n"),
      ("tmp_chain_export_implicit_root.kt",
       "open class TmpChainExportImplicitRoot : GodotScript() {\n"
       "    @Export open var depth: Long = 1\n"
       "}\n")],
     1),
    ("abstract-script-class",
     "abstract class TmpAbstractScriptClass : GodotScript() {\n"
     "    fun kotlin_one(): Long = 1L\n"
     "}\n",
     "cannot be mounted",
     []),
    ("exact-int64-inspector-wrong-type",
     "class TmpExactInt64WrongType : GodotScript() {\n"
     "    @Export(exactInt64Inspector = true) var rows: List<Long> = listOf()\n"
     "}\n",
     "exactInt64Inspector requires a writable nullable Int64 list"),
    ("exact-int64-inspector-read-only",
     "class TmpExactInt64ReadOnly : GodotScript() {\n"
     "    @Export(exactInt64Inspector = true) val rows: List<Long?> = listOf()\n"
     "}\n",
     "exactInt64Inspector requires a writable nullable Int64 list"),
    ("exact-int64-inspector-wrong-map-key",
     "class TmpExactInt64WrongMapKey : GodotScript() {\n"
     "    @Export(exactInt64Inspector = true) var rows: Map<Int, Long?> = mapOf()\n"
     "}\n",
     "exactInt64Inspector requires a writable nullable Int64 list"),
    ("exact-int64-inspector-wrong-map-value",
     "class TmpExactInt64WrongMapValue : GodotScript() {\n"
     "    @Export(exactInt64Inspector = true) var rows: Map<Long, Int?> = mapOf()\n"
     "}\n",
     "exactInt64Inspector requires a writable nullable Int64 list"),
    ("exact-int64-row-map-inspector-read-only",
     "class TmpExactInt64RowMapReadOnly : GodotScript() {\n"
     "    @Export(exactInt64Inspector = true) val rows: Map<Long, List<Long?>> = mapOf()\n"
     "}\n", "exactInt64Inspector requires a writable nullable Int64 list"),
    ("exact-int64-inspector-wrong-row-type",
     "class TmpExactInt64WrongRowType : GodotScript() {\n"
     "    @Export(exactInt64Inspector = true) var rows: List<List<Double?>> = listOf()\n"
     "}\n",
     "exactInt64Inspector requires a writable nullable Int64 list"),
    ("nonnull-int64-row-map-inspector-read-only",
     "class TmpNonnullInt64RowMapReadOnly : GodotScript() {\n"
     "    @Export(exactInt64Inspector = true) val rows: Map<Long, List<Long>> = mapOf()\n"
     "}\n", "exactInt64Inspector requires a writable nullable Int64 list"),
    ("exact-int64-inspector-nonnullable-enum-list",
     "class TmpExactInt64NonnullableEnumList : GodotScript() {\n"
     "    @Export(exactInt64Inspector = true) var rows: List<GodotError> = listOf()\n"
     "}\n",
     "exactInt64Inspector requires a writable nullable Int64 list"),
    ("exact-int64-inspector-nonnullable-enum-map",
     "class TmpExactInt64NonnullableEnumMap : GodotScript() {\n"
     "    @Export(exactInt64Inspector = true) var rows: Map<String, GodotError> = mapOf()\n"
     "}\n",
     "exactInt64Inspector requires a writable nullable Int64 list"),
    ("exact-int64-inspector-nonnullable-key-enum-map",
     "class TmpExactInt64NonnullableKeyEnumMap : GodotScript() {\n"
     "    @Export(exactInt64Inspector = true) var rows: Map<Long, GodotError> = mapOf()\n"
     "}\n",
     "exactInt64Inspector requires a writable nullable Int64 list"),
    ("nonnull-value-rows-inspector-read-only",
     "class TmpNonnullValueRowsReadOnly : GodotScript() {\n"
     "    @Export(valueRowsInspector = true) val rows: List<List<Boolean>> = listOf()\n"
     "}\n", "valueRowsInspector requires a writable List<List<Boolean?>> or List<List<String?>>"),
    ("nonnull-boolean-rows-nil-default",
     "class TmpBooleanRowsNil : GodotScript() {\n"
     "    @Export var rows: List<List<Boolean>> = listOf(listOf(null))\n"
     "}\n", "must be a literal of type Boolean"),
    ("packed-string-rows-too-many-cells",
     "class TmpPackedStringRowsTooMany : GodotScript() {\n"
     "    @Export var rows: List<List<String>> = listOf(listOf(" + ", ".join(['\"x\"'] * 257) + "))\n"
     "}\n", "exceeds 256 entries in the outer collection or a row"),
    ("primitive-mesh-arrays-outside-callback",
     "import godot.scripting.PrimitiveMeshArrays\n"
     "class TmpPrimitiveMeshArraysOutside : GodotScript() {\n"
     "    fun kotlin_mesh(): PrimitiveMeshArrays = error(\"not a mesh callback\")\n"
     "}\n",
     "PrimitiveMeshArrays is only a return type for PrimitiveMesh._create_mesh_array()"),
    ("primitive-mesh-arrays-argument",
     "import godot.api.BoxMesh\nimport godot.scripting.PrimitiveMeshArrays\n"
     "class TmpPrimitiveMeshArraysArgument : BoxMesh() {\n"
     "    fun _create_mesh_array(value: PrimitiveMeshArrays): PrimitiveMeshArrays = value\n"
     "}\n",
     "PrimitiveMeshArrays is only a return type for PrimitiveMesh._create_mesh_array()"),
    ("generated-string-row-map-wrong-key",
     "class TmpGeneratedStringRowMapWrongKey : GodotScript() {\n"
     "    @Export(valueRowsInspector = true) var rows: Map<GodotError, List<String>> = mapOf(ImageFormatLoader.LoaderFlags.CONVERT_COLORS to listOf(\"bad\"))\n"
     "}\n",
     "must name a constant as `GodotError.<CONSTANT>`"),
    ("generated-boolean-row-map-wrong-key",
     "class TmpGeneratedBooleanRowMapWrongKey : GodotScript() {\n"
     "    @Export var rows: Map<GodotError, List<Boolean>> = mapOf(ImageFormatLoader.LoaderFlags.CONVERT_COLORS to listOf(true))\n"
     "}\n",
     "must name a constant as `GodotError.<CONSTANT>`"),
    ("generated-flag-key-row-map-wrong-owner",
     "class TmpGeneratedFlagKeyRowMapWrongOwner : GodotScript() {\n"
     "    @Export var rows: Map<ImageFormatLoader.LoaderFlags, List<GodotError?>> = mapOf(GodotError.ERR_BUSY to listOf(null))\n"
     "}\n",
     "must name a constant as `ImageFormatLoader.LoaderFlags.<CONSTANT>`"),
    ("generated-enum-key-map-wrong-value-owner",
     "class TmpGeneratedEnumKeyMapWrongValueOwner : GodotScript() {\n"
     "    @Export var rows: Map<GodotError, GodotError> = mapOf(GodotError.ERR_BUSY to Node.ProcessMode.PROCESS_MODE_ALWAYS)\n"
     "}\n",
     "must name a constant as `GodotError.<CONSTANT>`"),
    ("generated-enum-key-map-wrong-owner",
     "class TmpGeneratedEnumKeyMapWrongOwner : GodotScript() {\n"
     "    @Export var rows: Map<GodotError, Long> = mapOf(Node.ProcessMode.PROCESS_MODE_ALWAYS to 1L)\n"
     "}\n",
     "must name a constant as `GodotError.<CONSTANT>`"),
    ("nested-enum-row-map-wrong-owner",
     "class TmpEnumRowMapWrongOwner : GodotScript() {\n"
     "    @Export var rows: Map<String, List<GodotError?>> = mapOf(\"row\" to listOf(ImageFormatLoader.LoaderFlags.CONVERT_COLORS))\n"
     "}\n", "must name a constant as `GodotError.<CONSTANT>`"),
    ("nested-enum-row-map-too-many-cells",
     "class TmpEnumRowMapTooManyCells : GodotScript() {\n"
     "    @Export var rows: Map<Long, List<GodotError?>> = mapOf(1L to listOf(" + ", ".join(["null"] * 257) + "))\n"
     "}\n", "exceeds 256 entries in the outer collection or a row"),
    ("nonnull-enum-row-map-inspector-read-only",
     "class TmpNonnullEnumRowMapInspectorReadOnly : GodotScript() {\n"
     "    @Export(exactInt64Inspector = true) val rows: Map<Long, List<GodotError>> = mapOf()\n"
     "}\n", "exactInt64Inspector requires a writable nullable Int64 list"),
    ("nonnull-enum-rows-nil-default",
     "class TmpNonnullEnumRowsNil : GodotScript() {\n"
     "    @Export(exactInt64Inspector = true) var rows: List<List<GodotError>> = listOf(listOf(null))\n"
     "}\n", "must name a constant as `GodotError.<CONSTANT>`"),
    ("nullable-enum-row-map-inspector-read-only",
     "class TmpEnumRowMapInspectorReadOnly : GodotScript() {\n"
     "    @Export(exactInt64Inspector = true) val rows: Map<String, List<GodotError?>> = mapOf()\n"
     "}\n", "exactInt64Inspector requires a writable nullable Int64 list"),
    ("nested-enum-rows-export-wrong-owner",
     "class TmpNestedEnumRowsWrongOwner : GodotScript() {\n"
     "    @Export(exactInt64Inspector = true) var rows: List<List<GodotError?>> = listOf(listOf(ImageFormatLoader.LoaderFlags.CONVERT_COLORS))\n"
     "}\n", "must name a constant as `GodotError.<CONSTANT>`"),
    ("nested-enum-rows-export-too-many-rows",
     "class TmpNestedEnumRowsTooMany : GodotScript() {\n"
     "    @Export var rows: List<List<GodotError?>> = listOf(" + ", ".join("listOf(null)" for _ in range(257)) + ")\n"
     "}\n", "exceeds 256 entries"),
    ("value-rows-inspector-wrong-type",
     "class TmpValueRowsWrongType : GodotScript() {\n"
     "    @Export(valueRowsInspector = true) var rows: List<List<Long?>> = listOf()\n"
     "}\n", "valueRowsInspector requires a writable List<List<Boolean?>> or List<List<String?>>"),
    ("value-rows-inspector-read-only",
     "class TmpValueRowsReadOnly : GodotScript() {\n"
     "    @Export(valueRowsInspector = true) val rows: List<List<String?>> = listOf()\n"
     "}\n", "valueRowsInspector requires a writable List<List<Boolean?>> or List<List<String?>>"),
    ("audio-stream-parameters-wrong-callback",
     "class TmpAudioStreamWrongCallback : GodotScript() {\n"
     "    fun kotlin_parameters(): AudioStreamParameters = error(\"unreachable\")\n"
     "}\n",
     "AudioStreamParameters requires AudioStream._get_parameter_list()"),
    ("audio-stream-parameters-argument",
     "class TmpAudioStreamParameterArgument : GodotScript() {\n"
     "    fun kotlin_parameters(value: AudioStreamParameters): Long = 0L\n"
     "}\n",
     "AudioStreamParameters is a return type only"),
    ("gltf-node-json-wrong-method",
     "class TmpGltfNodeJsonWrongMethod : GodotScript() {\n"
     "    fun kotlin_wrong(json: GltfNodeJson): Long = 0L\n"
     "}\n",
     "GltfNodeJson requires GLTFDocumentExtension._import_node"),
    ("gltf-node-json-parse-node-wrong-order",
     "class TmpGltfNodeJsonParseOrder : GLTFDocumentExtension() {\n"
     "    fun _parse_node_extensions(state: GLTFState, extensions: GltfNodeJson, node: GLTFNode): GodotError = GodotError.OK\n"
     "}\n",
     "GltfNodeJson requires GLTFDocumentExtension._import_node"),
    ("gltf-node-json-parse-texture-wrong-order",
     "class TmpGltfNodeJsonTextureOrder : GLTFDocumentExtension() {\n"
     "    fun _parse_texture_json(state: GLTFState, texture: GLTFTexture, json: GltfNodeJson): GodotError = GodotError.OK\n"
     "}\n",
     "GltfNodeJson requires GLTFDocumentExtension._import_node"),
    ("gltf-node-json-return",
     "class TmpGltfNodeJsonReturn : GodotScript() {\n"
     "    fun kotlin_wrong(): GltfNodeJson = error(\"unreachable\")\n"
     "}\n",
     "GltfNodeJson is a glTF callback argument only"),
    ("gltf-node-export-wrong-method",
     "class TmpGltfNodeExportWrongMethod : GLTFDocumentExtension() {\n"
     "    fun kotlin_wrong(json: GltfNodeExport): GodotError = GodotError.OK\n"
     "}\n",
     "GltfNodeExport requires GLTFDocumentExtension._export_node"),
    ("gltf-node-export-nonnullable-node",
     "class TmpGltfNodeExportNonnullable : GLTFDocumentExtension() {\n"
     "    fun _export_node(state: GLTFState, gltfNode: GLTFNode, json: GltfNodeExport, node: Node): GodotError = GodotError.OK\n"
     "}\n",
     "GltfNodeExport requires GLTFDocumentExtension._export_node"),
    ("nested-container",
     "class TmpNestedContainer : GodotScript() {\n"
     "    fun kotlin_rows(grid: Map<Double, List<Long>>): Long = 1L\n"
     "}\n",
     "parameter `grid: Map<Double, List<Long>>` of `kotlin_rows` needs a supported type"),
    ("nested-int64-group-map-nonnull-cell",
     "class TmpNestedInt64GroupMapNonnullCell : GodotScript() {\n"
     "    @Export(exactInt64Inspector = true) var groups: Map<Long, Map<Long, Long>> = mapOf(1L to mapOf(2L to null))\n"
     "}\n",
     "must be an integer literal"),
    ("nested-int64-group-map-wrong-outer-key",
     "class TmpNestedInt64GroupMapWrongOuterKey : GodotScript() {\n"
     "    @Export(exactInt64Inspector = true) var groups: Map<Long, Map<Long, Long?>> = mapOf(\"wrong\" to mapOf(2L to null))\n"
     "}\n",
     "must be an integer literal"),
    ("nested-ulong-group-map-signed-key",
     "class TmpNestedULongGroupMapSignedKey : GodotScript() {\n"
     "    @Export(exactInt64Inspector = true) var groups: Map<String, Map<ULong, ULong>> = mapOf(\"bad\" to mapOf(-1L to 0uL))\n"
     "}\n",
     "requires a decimal ULong row key"),
    ("nested-ulong-group-map-out-of-range-cell",
     "class TmpNestedULongGroupMapOverflow : GodotScript() {\n"
     "    @Export(exactInt64Inspector = true) var groups: Map<String, Map<ULong, ULong?>> = mapOf(\"bad\" to mapOf(1uL to 18446744073709551616uL))\n"
     "}\n",
     "requires a decimal ULong row cell"),
    ("nested-ulong-index-map-signed-key",
     "class TmpNestedULongIndexMapSignedKey : GodotScript() {\n"
     "    @Export(exactInt64Inspector = true) var groups: Map<ULong, Map<ULong, ULong>> = mapOf(-1L to mapOf(0uL to 0uL))\n"
     "}\n",
     "requires a decimal ULong row key"),
    ("int8-row-map-out-of-range-default",
     "class TmpInt8RowMapOutOfRangeDefault : GodotScript() {\n"
     "    @Export(valueRowsInspector = true) var rows: Map<Long, List<Byte>> = mapOf(1L to listOf(128))\n"
     "}\n",
     "must be Byte literal in range"),
    ("uint8-row-map-out-of-range-default",
     "class TmpUInt8RowMapOutOfRangeDefault : GodotScript() {\n"
     "    @Export(valueRowsInspector = true) var rows: Map<Long, List<UByte>> = mapOf(1L to listOf(256u))\n"
     "}\n",
     "must be UByte literal in range"),
    ("float-array-row-overflow-default",
     "class TmpFloatArrayRowOverflowDefault : GodotScript() {\n"
     "    @Export(valueRowsInspector = true) var rows: List<List<Float>> = listOf(listOf(1e39f))\n"
     "}\n",
     "requires finite Float row cells that do not underflow to zero"),
    ("float-array-row-underflow-default",
     "class TmpFloatArrayRowUnderflowDefault : GodotScript() {\n"
     "    @Export(valueRowsInspector = true) var rows: Map<Long, List<Float?>> = mapOf(1L to listOf(5e-46f))\n"
     "}\n",
     "requires finite Float row cells that do not underflow to zero"),
    ("double-array-row-out-of-range-default",
     "class TmpDoubleArrayRowOutOfRangeDefault : GodotScript() {\n"
     "    @Export(valueRowsInspector = true) var rows: List<List<Double?>> = listOf(listOf(1e9999))\n"
     "}\n",
     "requires finite Double row cells"),
    ("int8-row-key-out-of-range-default",
     "class TmpInt8RowKeyOutOfRangeDefault : GodotScript() {\n"
     "    @Export var rows: Map<Byte, List<Long>> = mapOf((-129).toByte() to listOf(1L))\n"
     "}\n",
     "must be Byte literal in range"),
    ("uint8-row-key-out-of-range-default",
     "class TmpUInt8RowKeyOutOfRangeDefault : GodotScript() {\n"
     "    @Export var rows: Map<UByte, List<Long>> = mapOf(256u.toUByte() to listOf(1L))\n"
     "}\n",
     "must be UByte literal in range"),
    ("int16-row-key-out-of-range-default",
     "class TmpInt16RowKeyOutOfRangeDefault : GodotScript() {\n"
     "    @Export var rows: Map<Short, List<Long>> = mapOf((-32769).toShort() to listOf(1L))\n"
     "}\n",
     "must be Short literal in range"),
    ("uint16-row-key-out-of-range-default",
     "class TmpUInt16RowKeyOutOfRangeDefault : GodotScript() {\n"
     "    @Export var rows: Map<UShort, List<Long>> = mapOf(65536u.toUShort() to listOf(1L))\n"
     "}\n",
     "must be UShort literal in range"),
    ("int16-row-map-out-of-range-default",
     "class TmpInt16RowMapOutOfRangeDefault : GodotScript() {\n"
     "    @Export(valueRowsInspector = true) var rows: Map<Long, List<Short>> = mapOf(1L to listOf(32768))\n"
     "}\n",
     "must be Short literal in range"),
    ("uint16-row-map-out-of-range-default",
     "class TmpUInt16RowMapOutOfRangeDefault : GodotScript() {\n"
     "    @Export(valueRowsInspector = true) var rows: Map<Long, List<UShort>> = mapOf(1L to listOf(65536u))\n"
     "}\n",
     "must be UShort literal in range"),
    ("uint32-row-map-out-of-range-default",
     "class TmpUInt32RowMapOutOfRangeDefault : GodotScript() {\n"
     "    @Export(valueRowsInspector = true) var rows: Map<Long, List<UInt>> = mapOf(1L to listOf(4294967296u))\n"
     "}\n",
     "must be UInt literal in range"),
    ("int32-row-array-out-of-range-default",
     "class TmpIntRowsDefault : GodotScript() {\n"
     "    @Export(valueRowsInspector = true) var rows: List<List<Int>> = listOf(listOf(2147483648))\n"
     "}\n", "must be Int literal in range"),
    ("int32-row-map-out-of-range-default",
     "class TmpInt32RowMapOutOfRangeDefault : GodotScript() {\n"
     "    @Export(valueRowsInspector = true) var rows: Map<Long, List<Int>> = mapOf(1L to listOf(2147483648))\n"
     "}\n",
     "must be Int literal in range"),
    ("nested-boolean-row-map-export-null-cell",
     "class TmpNestedBooleanRowMapExportNullCell : GodotScript() {\n"
     "    @Export var rows: Map<String, List<Boolean>> = mapOf(\"yes\" to listOf(true, null))\n"
     "}\n",
     "must be a literal of type Boolean"),
    ("nested-nullable-boolean-row-map-export-wrong-cell",
     "class TmpNestedNullableBooleanRowMapExportWrongCell : GodotScript() {\n"
     "    @Export var rows: Map<Long, List<Boolean?>> = mapOf(0L to listOf(null, 1))\n"
     "}\n",
     "must be a literal of type Boolean"),
    ("nested-int-key-boolean-row-map-export-wrong-key",
     "class TmpNestedIntKeyBooleanRowMapExportWrongKey : GodotScript() {\n"
     "    @Export var rows: Map<Long, List<Boolean>> = mapOf(\"1\" to listOf(false))\n"
     "}\n",
     "must be an integer literal"),
    ("nested-string-row-map-inspector-read-only",
     "class TmpNestedStringRowMapInspectorReadOnly : GodotScript() {\n"
     "    @Export(valueRowsInspector = true) val rows: Map<String, List<String>> = mapOf()\n"
     "}\n",
     "valueRowsInspector requires a writable List"),
    ("nested-boolean-row-map-inspector-read-only",
     "class TmpNestedBooleanRowMapInspectorReadOnly : GodotScript() {\n"
     "    @Export(valueRowsInspector = true) val rows: Map<String, List<Boolean>> = mapOf()\n"
     "}\n",
     "valueRowsInspector requires a writable List"),
    ("nested-int-key-boolean-row-map-inspector-read-only",
     "class TmpNestedIntKeyBooleanRowMapInspectorReadOnly : GodotScript() {\n"
     "    @Export(valueRowsInspector = true) val rows: Map<Long, List<Boolean?>> = mapOf()\n"
     "}\n",
     "valueRowsInspector requires a writable List"),
    ("nested-boolean-row-map-inspector-wrong-cell",
     "class TmpNestedBooleanRowMapInspectorWrongCell : GodotScript() {\n"
     "    @Export(valueRowsInspector = true) var rows: Map<String, List<Long>> = mapOf()\n"
     "}\n",
     "valueRowsInspector requires a writable List"),
    ("nested-boolean-row-map-inspector-wrong-key",
     "class TmpNestedBooleanRowMapInspectorWrongKey : GodotScript() {\n"
     "    @Export(valueRowsInspector = true) var rows: Map<Double, List<Boolean>> = mapOf()\n"
     "}\n",
     "valueRowsInspector requires a writable List"),
    ("nested-int-key-long-row-map-export-computed-key",
     "class TmpNestedIntKeyLongRowMapExportComputedKey : GodotScript() {\n"
     "    private val key = 1L\n"
     "    @Export var rows: Map<Long, List<Long>> = mapOf(key to listOf(0L))\n"
     "}\n",
     "must be an integer literal"),
    ("nested-int-key-long-row-map-export-wrong-key",
     "class TmpNestedIntKeyLongRowMapExportWrongKey : GodotScript() {\n"
     "    @Export var rows: Map<Long, List<Long>> = mapOf(\"1\" to listOf(0L))\n"
     "}\n",
     "must be an integer literal"),
    ("nested-int-key-long-row-map-export-too-many-rows",
     "class TmpNestedIntKeyLongRowMapExportTooManyRows : GodotScript() {\n"
     "    @Export var rows: Map<Long, List<Long>> = mapOf(" + ", ".join(f'{index}L to listOf(0L)' for index in range(257)) + ")\n"
     "}\n",
     "exceeds 256 entries in the outer collection or a row"),
    ("nested-int-key-long-row-map-export-too-many-cells",
     "class TmpNestedIntKeyLongRowMapExportTooManyCells : GodotScript() {\n"
     "    @Export var rows: Map<Long, List<Long>> = mapOf(1L to listOf(" + ", ".join(["0L"] * 257) + "))\n"
     "}\n",
     "exceeds 256 entries in the outer collection or a row"),
    ("nested-int-key-nullable-long-row-map-export-computed-key",
     "class TmpNestedIntKeyNullableLongRowMapExportComputedKey : GodotScript() {\n"
     "    private val key = 1L\n"
     "    @Export var rows: Map<Long, List<Long?>> = mapOf(key to listOf(null))\n"
     "}\n",
     "must be an integer literal"),
    ("nested-int-key-nullable-long-row-map-export-wrong-key",
     "class TmpNestedIntKeyNullableLongRowMapExportWrongKey : GodotScript() {\n"
     "    @Export var rows: Map<Long, List<Long?>> = mapOf(\"1\" to listOf(null))\n"
     "}\n",
     "must be an integer literal"),
    ("nested-int-key-nullable-long-row-map-export-too-many-rows",
     "class TmpNestedIntKeyNullableLongRowMapExportTooManyRows : GodotScript() {\n"
     "    @Export var rows: Map<Long, List<Long?>> = mapOf(" + ", ".join(f'{index}L to listOf(null)' for index in range(257)) + ")\n"
     "}\n",
     "exceeds 256 entries in the outer collection or a row"),
    ("nested-int-key-nullable-long-row-map-export-too-many-cells",
     "class TmpNestedIntKeyNullableLongRowMapExportTooManyCells : GodotScript() {\n"
     "    @Export var rows: Map<Long, List<Long?>> = mapOf(1L to listOf(" + ", ".join(["null"] * 257) + "))\n"
     "}\n",
     "exceeds 256 entries in the outer collection or a row"),
    ("nested-nullable-long-row-map-export-computed-key",
     "class TmpNestedNullableLongRowMapExportComputedKey : GodotScript() {\n"
     "    private val key = \"name\"\n"
     "    @Export var rows: Map<String, List<Long?>> = mapOf(key to listOf(null))\n"
     "}\n",
     "needs a plain string key"),
    ("nested-nullable-long-row-map-export-too-many-rows",
     "class TmpNestedNullableLongRowMapExportTooManyRows : GodotScript() {\n"
     "    @Export var rows: Map<String, List<Long?>> = mapOf(" + ", ".join(f'"{index}" to listOf(null)' for index in range(257)) + ")\n"
     "}\n",
     "exceeds 256 entries in the outer collection or a row"),
    ("nested-nullable-long-row-map-export-too-many-cells",
     "class TmpNestedNullableLongRowMapExportTooManyCells : GodotScript() {\n"
     "    @Export var rows: Map<String, List<Long?>> = mapOf(\"row\" to listOf(" + ", ".join(["null"] * 257) + "))\n"
     "}\n",
     "exceeds 256 entries in the outer collection or a row"),
    ("nested-long-row-map-export-computed-key",
     "class TmpNestedLongRowMapExportComputedKey : GodotScript() {\n"
     "    private val key = \"name\"\n"
     "    @Export var rows: Map<String, List<Long>> = mapOf(key to listOf(0L))\n"
     "}\n",
     "needs a plain string key"),
    ("nested-long-row-map-export-too-many-rows",
     "class TmpNestedLongRowMapExportTooManyRows : GodotScript() {\n"
     "    @Export var rows: Map<String, List<Long>> = mapOf(" + ", ".join(f'"{index}" to listOf(0L)' for index in range(257)) + ")\n"
     "}\n",
     "exceeds 256 entries in the outer collection or a row"),
    ("nested-long-row-map-export-too-many-cells",
     "class TmpNestedLongRowMapExportTooManyCells : GodotScript() {\n"
     "    @Export var rows: Map<String, List<Long>> = mapOf(\"row\" to listOf(" + ", ".join(["0L"] * 257) + "))\n"
     "}\n",
     "exceeds 256 entries in the outer collection or a row"),
    ("nested-nullable-long-rows-export-computed-cell",
     "class TmpNestedNullableLongRowsExportComputedCell : GodotScript() {\n"
     "    private val value = 1L\n"
     "    @Export var rows: List<List<Long?>> = listOf(listOf(null, value))\n"
     "}\n",
     "must be an integer literal"),
    ("nested-nullable-long-rows-export-too-many-rows",
     "class TmpNestedNullableLongRowsExportTooManyRows : GodotScript() {\n"
     "    @Export var rows: List<List<Long?>> = listOf(" + ", ".join(["listOf(null)"] * 257) + ")\n"
     "}\n",
     "exceeds 256 entries in the outer collection or a row"),
    ("nested-nullable-long-rows-export-too-many-cells",
     "class TmpNestedNullableLongRowsExportTooManyCells : GodotScript() {\n"
     "    @Export var rows: List<List<Long?>> = listOf(listOf(" + ", ".join(["null"] * 257) + "))\n"
     "}\n",
     "exceeds 256 entries in the outer collection or a row"),
    ("nested-nullable-string-rows-export-computed-cell",
     "class TmpNestedNullableStringRowsExportComputedCell : GodotScript() {\n"
     "    private val value = \"computed\"\n"
     "    @Export var rows: List<List<String?>> = listOf(listOf(null, value))\n"
     "}\n",
     "must be a literal of type String"),
    ("nested-nullable-string-rows-export-too-many-rows",
     "class TmpNestedNullableStringRowsExportTooManyRows : GodotScript() {\n"
     "    @Export var rows: List<List<String?>> = listOf(" + ", ".join(["listOf(null)"] * 257) + ")\n"
     "}\n",
     "exceeds 256 entries in the outer collection or a row"),
    ("nested-nullable-string-rows-export-too-many-cells",
     "class TmpNestedNullableStringRowsExportTooManyCells : GodotScript() {\n"
     "    @Export var rows: List<List<String?>> = listOf(listOf(" + ", ".join(["null"] * 257) + "))\n"
     "}\n",
     "exceeds 256 entries in the outer collection or a row"),
    ("nested-nullable-boolean-rows-export-computed-cell",
     "class TmpNestedNullableBooleanRowsExportComputedCell : GodotScript() {\n"
     "    private val value = true\n"
     "    @Export var rows: List<List<Boolean?>> = listOf(listOf(null, value))\n"
     "}\n",
     "must be a literal of type Boolean"),
    ("nested-nullable-boolean-rows-export-too-many-rows",
     "class TmpNestedNullableBooleanRowsExportTooManyRows : GodotScript() {\n"
     "    @Export var rows: List<List<Boolean?>> = listOf(" + ", ".join(["listOf(null)"] * 257) + ")\n"
     "}\n",
     "exceeds 256 entries in the outer collection or a row"),
    ("nested-nullable-boolean-rows-export-too-many-cells",
     "class TmpNestedNullableBooleanRowsExportTooManyCells : GodotScript() {\n"
     "    @Export var rows: List<List<Boolean?>> = listOf(listOf(" + ", ".join(["null"] * 257) + "))\n"
     "}\n",
     "exceeds 256 entries in the outer collection or a row"),
    ("nested-long-rows-export-computed-cell",
     "class TmpNestedLongRowsExportComputedCell : GodotScript() {\n"
     "    private val value = 1L\n"
     "    @Export var rows: List<List<Long>> = listOf(listOf(value))\n"
     "}\n",
     "must be an integer literal"),
    ("nested-long-rows-export-too-many-rows",
     "class TmpNestedLongRowsExportTooManyRows : GodotScript() {\n"
     "    @Export var rows: List<List<Long>> = listOf(" + ", ".join(["listOf(0L)"] * 257) + ")\n"
     "}\n",
     "exceeds 256 entries in the outer collection or a row"),
    ("nested-long-rows-export-too-many-cells",
     "class TmpNestedLongRowsExportTooManyCells : GodotScript() {\n"
     "    @Export var rows: List<List<Long>> = listOf(listOf(" + ", ".join(["0L"] * 257) + "))\n"
     "}\n",
     "exceeds 256 entries in the outer collection or a row"),
    # P5-30/matrix 2.6 — `Int`/`Float`/`Short`/`Byte` cross (range-checked, narrowed); a default that does not fit
    # the declared width is refused at the declaration rather than left to the compiler.
    ("byte-default-out-of-range",
     "class TmpByteDefault : GodotScript() {\n"
     "    @Export var flags: Byte = 300\n"
     "}\n",
     "exported default `300` for `flags` must be Byte literal in range"),
    # Matrix 2.6 (P5-86) — an unsigned default needs Kotlin's `u` suffix; a bare literal is refused at the declaration.
    ("unsigned-default-without-suffix",
     "class TmpUnsignedDefault : GodotScript() {\n"
     "    @Export var mask: UInt = 7\n"
     "}\n",
     "must be UInt literal in range"),
    # Matrix 1.13 (P5-92) — a Callable/Signal export is declared nullable with `null` (the empty value) as its default.
    ("callable-export-not-nullable",
     "class TmpCallableExport : GodotScript() {\n"
     "    @Export var hook: Callable = Godot.makeCallable(this, \"x\") { }\n"
     "}\n",
     "must be declared `Callable?` with `null` as its default"),
    ("signal-export-non-null-default",
     "class TmpSignalExport : GodotScript() {\n"
     "    @Export var relay: GodotSignal? = GodotSignal(0L, \"x\")\n"
     "}\n",
     "exported default for `relay` must be `null`"),
    # Matrix 2.6 — a nullable value parameter may default only to `null` (an omitted argument is Kotlin's null).
    ("nullable-value-default",
     "class TmpNullableValueDefault : GodotScript() {\n"
     "    fun kotlin_count(n: Int? = 3): Long = 1L\n"
     "}\n",
     "on a nullable value parameter must be `null`"),
    ("short-parameter-default-out-of-range",
     "class TmpShortParameterDefault : GodotScript() {\n"
     "    fun kotlin_count(n: Short = 40000): Long = 1L\n"
     "}\n",
     "must be Short literal in range"),
    # P1-5 — `vararg` is accepted for the four value element types and refused, each for a reason of its own, on the
    # shapes the boundary cannot serve. A single blanket "varargs are outside the subset" message used to cover all
    # of these and the two accepted ones in CASE_ACCEPTED_VARARGS alike.
    # An object element is one wrapper/credential per element with no ledger for N of them taken in one loop.
    # P5-11 — object elements are accepted (each is a borrow, as a single parameter is). P5-98 — so are Callable,
    # container, math and StringName elements; a nullable element and the unsigned integers stay refused.
    ("vararg-nullable-element",
     "class TmpVarargNullableElement : GodotScript() {\n"
     "    fun kotlin_maybe(vararg values: Long?): Long = values.size.toLong()\n"
     "}\n",
     "`vararg values: Long?` of `kotlin_maybe` collects an element type the boundary cannot"),
    ("vararg-unsigned-element",
     "class TmpVarargUnsignedElement : GodotScript() {\n"
     "    fun kotlin_masks(vararg masks: UInt): Long = masks.size.toLong()\n"
     "}\n",
     "`vararg masks: UInt` of `kotlin_masks` collects an element type the boundary cannot"),
    # Kotlin reaches a parameter after a vararg only by name; a script call is positional.
    ("vararg-not-last",
     "class TmpVarargNotLast : GodotScript() {\n"
     "    fun kotlin_tail(vararg values: Long, last: Long): Long = last\n"
     "}\n",
     "parameter after `vararg values` in `kotlin_tail`"),
    # A fixed entry inside the vararg's unbounded window: a call with one argument reaches both bodies.
    ("vararg-overlaps-fixed",
     "class TmpVarargOverlapsFixed : GodotScript() {\n"
     "    fun kotlin_win(a: Long): Long = a\n"
     "    fun kotlin_win(vararg rest: Long): Long = rest.sum()\n"
     "}\n",
     "`kotlin_win` is declared twice in"),
    # Two vararg entries under one name never have disjoint windows, whatever their element types.
    ("vararg-overlaps-vararg",
     "class TmpVarargOverlapsVararg : GodotScript() {\n"
     "    fun kotlin_many(vararg a: Long): Long = a.sum()\n"
     "    fun kotlin_many(first: String, vararg rest: String): String = first\n"
     "}\n",
     "`kotlin_many` is declared twice in"),
    # P1-6 — nullability is accepted where the engine slot already has an absent value (OBJECT carries NIL) and
    # refused, by name, where it does not.
    # P5-10 — nullable values (scalars, StringName, math structs, NodePath, scalar containers) are accepted; a
    # nullable object container or Callable still has no published absent value and stays refused by name.
    ("nullable-object-container-parameter",
     "import godot.scripting.Node\n"
     "class TmpNullableObjectContainerParameter : GodotScript() {\n"
     "    fun kotlin_hosts(hosts: List<Node>?): Long = 1L\n"
     "}\n",
     "parameter `hosts: List<Node>?` of `kotlin_hosts` is a nullable type the boundary has no absent value for"),
    ("nullable-callable-return",
     "class TmpNullableCallableReturn : GodotScript() {\n"
     "    fun kotlin_cb(): godot.scripting.Callable? = null\n"
     "}\n",
     "`kotlin_cb` returns `Callable?` — only an object or value return"),
    ("nullable-object-default",
     "class TmpNullableObjectDefault : GodotScript() {\n"
     "    fun kotlin_host(host: Node? = host0): Long = 1L\n"
     "}\n",
     "only `null` may default a nullable object parameter"),
    # P1-7 — an export's own accessors are accepted; these are the three shapes the boundary cannot serve.
    ("accessor-private-set",
     "class TmpAccessorPrivateSet : GodotScript() {\n"
     "    @Export var hp: Long = 10\n"
     "        private set\n"
     "}\n",
     "has a `private set` — the generated table writes the property from outside the class"),
    ("accessor-set-on-val",
     "class TmpAccessorSetOnVal : GodotScript() {\n"
     "    @Export val hp: Long = 10\n"
     "        set(value) { }\n"
     "}\n",
     "`hp` is a `val`, so it has no setter to declare"),
    # Matrix 2.9 (P5-103) — a scalar reference export composes with a block setter (the ownership rule wraps it);
    # a `return` in that setter, an expression-bodied setter and a container with an accessor stay refused.
    ("accessor-on-refcounted-return",
     "class TmpAccessorOnRefcountedReturn : GodotScript() {\n"
     "    @Export var style: RefCounted? = null\n"
     "        set(value) { if (value == null) return; field = value }\n"
     "}\n",
     "holds a RefCounted reference and has a `return` inside its setter"),
    ("accessor-on-refcounted-expression",
     "class TmpAccessorOnRefcountedExpression : GodotScript() {\n"
     "    @Export var style: RefCounted? = null\n"
     "        set(value) = run { field = value }\n"
     "}\n",
     "holds a RefCounted reference and has an expression-bodied setter"),
    ("accessor-on-refcounted-container",
     "class TmpAccessorOnRefcountedContainer : GodotScript() {\n"
     "    @Export var pack: List<RefCounted> = listOf()\n"
     "        set(value) { field = value }\n"
     "}\n",
     "holds a RefCounted reference and is a container of references"),
    # P1-8 — class-level annotations: each misuse is refused at the annotation.
    ("globalclass-on-member",
     "class TmpGlobalclassOnMember : GodotScript() {\n"
     "    @GlobalClass fun kotlin_x(): Long = 1L\n"
     "}\n",
     "@GlobalClass annotates a script class, not one of its members"),
    ("globalclass-with-args",
     "@GlobalClass(\"Other\")\n"
     "class TmpGlobalclassWithArgs : GodotScript() {\n"
     "}\n",
     "@GlobalClass takes no arguments"),
    ("globalclass-hides-engine",
     "@GlobalClass\n"
     "class Sprite2D : GodotScript() {\n"
     "    fun kotlin_state(): String = \"x\"\n"
     "}\n",
     "@GlobalClass `Sprite2D` would hide the engine class of the same name"),
    # P1-9 — `@Tool` is a class-level flag with no arguments.
    ("tool-with-args",
     "@Tool(true)\n"
     "class TmpToolWithArgs : GodotScript() {\n"
     "}\n",
     "@Tool takes no arguments"),
    ("tool-on-member",
     "class TmpToolOnMember : GodotScript() {\n"
     "    @Tool fun kotlin_x(): Long = 1L\n"
     "}\n",
     "@Tool annotates a script class, not one of its members"),
    # P3-2a — a script's engine base is any class the binding has a wrapper class for; the rest are named refusals.
    ("base-singleton",
     "import godot.api.Engine\n"
     "class TmpBaseSingleton : Engine() {\n"
     "    fun kotlin_state(): String = \"x\"\n"
     "}\n",
     "derives from the engine class `Engine`, which has no Kotlin wrapper class in this binding"),
    # P5-153 — Path2D was the unwrapped example until P5-128/P5-136 generated every core class; since then only editor
    # API, out-of-scope singletons and other platforms' bridges (`JavaClass`, docs/API_SURFACE.md) have no wrapper.
    ("base-unwrapped",
     "@GlobalClass\n"
     "class TmpBaseUnwrapped : JavaClass() {\n"
     "    fun kotlin_state(): String = \"x\"\n"
     "}\n",
     "derives from the engine class `JavaClass`, which has no Kotlin wrapper class in this binding"),
    # P3-2c — wrapper classes cross as method parameters and returns; as an export they are not in the property
    # channel yet, and the refusal says which exports are.
    # P3-2d — a wrapper class is exportable when it is a Resource-like (RefCounted) or a Node class; an Object that is
    # neither has no Inspector widget (GDScript refuses it too).
    ("export-wrapped-object",
     "import godot.api.MainLoop\n"
     "class TmpExportWrappedObject : GodotScript() {\n"
     "    @Export var loop: MainLoop? = null\n"
     "}\n",
     "may be nullable"),
    # P3-2e — a script class as an export type needs a global name and a Resource/Node engine base.
    ("export-script-not-global",
     "import godot.scripting.Node2D\n"
     "class TmpExportScriptNotGlobal : Node2D() {\n"
     "    @Export var hero: HeroBody? = null\n"
     "}\n",
     "names the script class `HeroBody`, which is not a `@GlobalClass`"),
    ("export-script-object-base",
     "class TmpExportScriptObjectBase : GodotScript() {\n"
     "    @Export var store: SyntaxStore? = null\n"
     "}\n",
     "names the script class `SyntaxStore`, which derives from Object, which has no Inspector picker"),
    ("export-wrapped-not-null",
     "import godot.api.Texture2D\n"
     "class TmpExportWrappedNotNull : GodotScript() {\n"
     "    @Export var icon: Texture2D = Texture2D()\n"
     "}\n",
     "object export `icon` must be declared `Texture2D?` with `null` as its default"),
    ("export-wrapped-node-on-object",
     "import godot.api.CharacterBody2D\n"
     "class TmpExportWrappedNodeOnObject : GodotScript() {\n"
     "    @Export var body: CharacterBody2D? = null\n"
     "}\n",
     "needs a `Node`-derived script class, and this one derives from Object"),
    # P5-13/P5-93 — a container of a Node or a Resource-like class is exportable; a container of a wrapper class
    # that is neither has no Inspector picker to filter its elements by.
    ("export-object-wrapper-container",
     "import godot.api.PhysicsDirectSpaceState2D\n"
     "class TmpExportObjectWrapperContainer : Node2D() {\n"
     "    @Export var spaces: List<PhysicsDirectSpaceState2D> = listOf()\n"
     "}\n",
     "a container of a wrapper class is exportable only when the class is a Node or a"),
    # P5-94 — a container of a script class needs a `@GlobalClass` element (the picker filters by its global name).
    ("export-script-container-not-global",
     "class TmpExportScriptContainer : Node2D() {\n"
     "    @Export var items: List<TmpPlainItem> = listOf()\n"
     "}\n",
     "a container of the script class `TmpPlainItem` is exportable only when",
     [("tmp_plain_item.kt", "class TmpPlainItem : godot.api.Resource()\n")]),
    # Nullable ULong values are bounded by the signed Variant INT representation.
    ("nullable-ulong-map-default-overflow",
     "class TmpExportValueContainerNullable : Node2D() {\n"
     "    @Export var counts: Map<Long, ULong?> = mapOf(0L to null, 1L to 18446744073709551615uL)\n"
     "}\n",
     "must be ULong literal in range"),
    ("export-node-container-on-object",
     "import godot.api.CharacterBody2D\n"
     "class TmpExportNodeContainerOnObject : GodotScript() {\n"
     "    @Export var riders: List<CharacterBody2D> = listOf()\n"
     "}\n",
     "needs a `Node`-derived script class, and this one derives from Object"),
    # P5-14 — a script enum's default names one entry, qualified. P5-100 — an enum with a constructor and one nested
    # in the script class are boundary types; one nested deeper (a companion, a nested class) is ordinary Kotlin.
    ("enum-export-bare-entry",
     "enum class TmpBareMode { SLOW, FAST }\n"
     "class TmpEnumExportBareEntry : Node2D() {\n"
     "    @Export var mode: TmpBareMode = TmpBareMode.WARP\n"
     "}\n",
     "must name one entry of `TmpBareMode` as `TmpBareMode.<ENTRY>` (one of SLOW, FAST)"),
    ("enum-nested-too-deep",
     "class TmpDeepHolder {\n"
     "    class Inner {\n"
     "        enum class TmpDeepMode { SLOW, FAST }\n"
     "    }\n"
     "}\n"
     "class TmpEnumNestedTooDeep : Node2D() {\n"
     "    fun kotlin_take(mode: TmpDeepMode): Long = 1L\n"
     "}\n",
     "parameter `mode: TmpDeepMode` of `kotlin_take` needs a supported type"),
    # P5-36 — a tool button needs a @Tool script and a method without parameters.
    ("tool-button-not-tool",
     "import godot.scripting.ExportToolButton\n"
     "class TmpToolButtonNotTool : Node2D() {\n"
     "    @ExportToolButton(\"Go\") fun kotlin_go() {}\n"
     "}\n",
     "needs a `@Tool` script class"),
    ("wrapped-singleton-parameter",
     "import godot.api.Engine\n"
     "class TmpWrappedSingletonParameter : GodotScript() {\n"
     "    fun kotlin_take(engine: Engine): Long = 1L\n"
     "}\n",
     "parameter `engine: Engine` of `kotlin_take` needs a supported type"),
    ("node-export-on-resource",
     "import godot.api.Resource\n"
     "import godot.scripting.Node\n"
     "class TmpNodeExportOnResource : Resource() {\n"
     "    @Export var target: Node? = null\n"
     "}\n",
     "needs a `Node`-derived script class, and this one derives from Resource"),
    # P1-10 — `@Rpc` arguments are named literals, and the annotation belongs on a mounted method.
    ("rpc-positional",
     "class TmpRpcPositional : GodotScript() {\n"
     "    @Rpc(RpcMode.ANY_PEER) fun kotlin_sync() {}\n"
     "}\n",
     "@Rpc on `kotlin_sync`: arguments are named"),
    ("rpc-unknown-argument",
     "class TmpRpcUnknownArgument : GodotScript() {\n"
     "    @Rpc(sync = true) fun kotlin_sync() {}\n"
     "}\n",
     "`sync` is not one of mode/callLocal/transferMode/channel"),
    ("rpc-bad-mode",
     "class TmpRpcBadMode : GodotScript() {\n"
     "    @Rpc(mode = RpcMode.EVERYONE) fun kotlin_sync() {}\n"
     "}\n",
     "`mode` is `RpcMode.ANY_PEER` or `RpcMode.AUTHORITY`"),
    ("rpc-on-property",
     "class TmpRpcOnProperty : GodotScript() {\n"
     "    @Rpc var count: Long = 0\n"
     "}\n",
     "@Rpc annotates a method, not a property"),
    ("rpc-on-private",
     "class TmpRpcOnPrivate : GodotScript() {\n"
     "    @Rpc private fun kotlin_sync() {}\n"
     "}\n",
     "@Rpc on a `private` method"),
    ("rpc-on-signal",
     "class TmpRpcOnSignal : GodotScript() {\n"
     "    @Rpc @Signal fun kotlin_pinged() {}\n"
     "}\n",
     "@Rpc and @Signal on one declaration"),
    # P1-11 — the script-header rules still hold for a *script* class, now applied after script-ness is known.
    ("generic-supertype-script",
     "class TmpGenericSupertypeScript : GodotScript(), Comparable<TmpGenericSupertypeScript> {\n"
     "    override fun compareTo(other: TmpGenericSupertypeScript): Int = 0\n"
     "}\n",
     "a generic supertype is outside the script subset"),
    ("where-clause-script",
     "class TmpWhereClauseScript<T> : GodotScript() where T : Any {\n"
     "}\n",
     "`TmpWhereClauseScript` has type parameters"),
    # P2-1 — a math export default is the type's own constructor with literal components.
    ("math-default-arity",
     "class TmpMathDefaultArity : GodotScript() {\n"
     "    @Export var at: Vector2 = Vector2(1.0)\n"
     "}\n",
     "must be `Vector2(…)` with 2 decimal literal(s) — 1 given"),
    ("math-default-int-component",
     "class TmpMathDefaultIntComponent : GodotScript() {\n"
     "    @Export var at: Vector2 = Vector2(1, 2)\n"
     "}\n",
     "`1` is not a decimal literal"),
    ("math-default-wrong-type",
     "class TmpMathDefaultWrongType : GodotScript() {\n"
     "    @Export var at: Vector2 = Vector3(1.0, 2.0, 3.0)\n"
     "}\n",
     "`Vector3(…)` is not the declared type"),
    ("math-default-computed",
     "class TmpMathDefaultComputed : GodotScript() {\n"
     "    @Export var at: Vector2i = Vector2i(1 + 1, 2)\n"
     "}\n",
     "the arguments are literals separated by commas"),
    # P2-2 — the same literal rule for the structured kinds.
    ("math-default-basis-arity",
     "class TmpMathDefaultBasisArity : GodotScript() {\n"
     "    @Export var turn: Basis = Basis(1.0, 0.0, 0.0, 0.0, 1.0, 0.0)\n"
     "}\n",
     "must be `Basis(…)` with 9 decimal literal(s) — 6 given"),
    ("math-default-int-kind-decimal",
     "class TmpMathDefaultIntKindDecimal : GodotScript() {\n"
     "    @Export var cell: Vector3i = Vector3i(1.0, 2, 3)\n"
     "}\n",
     "`1.0` is not a plain integer literal"),
    # P2-10 — a NodePath export default is a literal; a math-element list is a parameter/return shape, not an export.
    ("nodepath-default-computed",
     "class TmpNodepathDefaultComputed : GodotScript() {\n"
     "    @Export var target: NodePath = NodePath(\"a\" + \"b\")\n"
     "}\n",
     "must be `NodePath(\"…\")` with a plain string literal"),
    # Matrix 1.4 (P5-56/P5-80) — a list of any math struct is exportable now; a list of an opaque server handle has
    # no Inspector widget (GDScript refuses an RID export too) and is still refused at the declaration.
    ("vector-list-export",
     "class TmpVectorListExport : GodotScript() {\n"
     "    @Export var path: List<RID> = listOf()\n"
     "}\n",
     "List<RID>"),
    # P2-15 — an RID is a parameter/return/signal shape only; GDScript refuses an RID export as well.
    ("rid-export",
     "class TmpRidExport : GodotScript() {\n"
     "    @Export var handle: RID = RID(0)\n"
     "}\n",
     "`@Export …: RID` has no Inspector widget on this boundary yet"),
    # P5-39 — a math struct default is accepted when it is the struct's literal; a malformed one is still refused.
    ("math-parameter-default",
     "class TmpMathParameterDefault : GodotScript() {\n"
     "    fun kotlin_move(by: Vector2 = Vector2(0.0)): Long = 1L\n"
     "}\n",
     "default for `by` of `kotlin_move` must be `Vector2(…)`"),
    ("icon-not-res-path",
     "@Icon(\"/tmp/icon.svg\")\n"
     "class TmpIconNotResPath : GodotScript() {\n"
     "}\n",
     "must be a `res://` path"),
    ("icon-computed",
     "@Icon(ICON_PATH)\n"
     "class TmpIconComputed : GodotScript() {\n"
     "}\n",
     "@Icon takes exactly one plain string literal"),
    # Neighbouring shapes the same parser branch has to keep refusing, each with its own reason.
    ("vararg-on-signal",
     "class TmpVarargOnSignal : GodotScript() {\n"
     "    @Signal fun kotlin_burst(vararg amounts: Long) {\n"
     "    }\n"
     "}\n",
     "signal `kotlin_burst` declares a vararg"),
    ("vararg-default",
     "class TmpVarargDefault : GodotScript() {\n"
     "    fun kotlin_pad(vararg values: Long = longArrayOf()): Long = 0L\n"
     "}\n",
     "`vararg values` of `kotlin_pad` declares a default"),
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
    # --- the ownership rewrite's refusals ---------------------------------------------------------------------------------
    #
    # A container an exported property names has to be an *owning* container: a raw one can be changed through an alias
    # the author kept (`packAlias.add(x)`) with nothing to take or give back the element's reference, and no wrapper
    # installed beside that alias can see the change. The rewrite turns the five covered factory spellings into
    # `godot.binding.OwnedContainers` calls — but only where the effective element type is `RefCounted`, which is what
    # keeps `ArrayList<String>(4)` in a formatting helper ordinary Kotlin. Every case below is one route by which a
    # mutable container of `RefCounted` could come into existence *without* the rewrite seeing it, and each is refused
    # at the line where the container is made or named — before any property is written, so the old field and its
    # tickets survive. The control for the other direction is `CASE_REWRITE_POSITIVES` below: the same pass has to
    # leave standard Kotlin's spellings, types and call bindings alone.
    #
    # A factory reference is an invocation this pass cannot resolve: whatever calls it later builds a raw container.
    ("refused-factory-callable-reference",
     "class TmpRefusedFactoryCallableReference : GodotScript() {\n"
     "    fun kotlin_any(): Long {\n"
     "        val maker = ::mutableListOf\n"
     "        return maker.toString().length.toLong()\n"
     "    }\n"
     "}\n",
     "is a reference to a container factory"),
    # The two families the covered spellings cannot stand in for, each carrying a `RefCounted` so the refusal is about
    # ownership and not about the spelling: an extension function and a raw constructor under a mutable annotation.
    ("refused-mutable-factory-extension",
     "class TmpRefusedMutableFactoryExtension : GodotScript() {\n"
     "    fun kotlin_any(): Long {\n"
     "        val items: MutableList<RefCounted> = listOf<RefCounted>().toMutableList()\n"
     "        return items.size.toLong()\n"
     "    }\n"
     "}\n",
     "builds a mutable container of `RefCounted`"),
    ("refused-mutable-factory-constructor",
     "class TmpRefusedMutableFactoryConstructor : GodotScript() {\n"
     "    fun kotlin_any(): Long {\n"
     "        val cells: MutableMap<String, RefCounted> = HashMap()\n"
     "        return cells.size.toLong()\n"
     "    }\n"
     "}\n",
     "builds a mutable container of `RefCounted`"),
    ("refused-raw-list-constructor",
     "class TmpRefusedRawListConstructor : GodotScript() {\n"
     "    fun kotlin_any(): Long {\n"
     "        val items: MutableList<RefCounted> = ArrayList()\n"
     "        return items.size.toLong()\n"
     "    }\n"
     "}\n",
     "builds a mutable container of `RefCounted`"),
    # P5-93 — the same rule for a Resource-like wrapper element, which now carries the RefCounted ownership rule.
    ("refused-raw-resource-list-constructor",
     "class TmpRefusedRawResourceList : GodotScript() {\n"
     "    fun kotlin_any(): Long {\n"
     "        val items: MutableList<godot.api.Texture2D> = ArrayList()\n"
     "        return items.size.toLong()\n"
     "    }\n"
     "}\n",
     "builds a mutable container of `Texture2D`"),
    # A covered factory under a *concrete* declared head: rewriting it would answer `MutableList`, which is not an
    # `ArrayList`, so the rewrite would break the declaration's type. Refusing is the standard-Kotlin-preserving answer.
    ("refused-concrete-declared-head",
     "class TmpRefusedConcreteDeclaredHead : GodotScript() {\n"
     "    fun kotlin_any(): Long {\n"
     "        val items: ArrayList<RefCounted> = arrayListOf()\n"
     "        return items.size.toLong()\n"
     "    }\n"
     "}\n",
     "the owning replacement answers"),
    # Widening the value to a type that names no container at all loses it: nothing downstream can be told whether the
    # object behind that `Any` owns its elements.
    ("refused-widened-factory",
     "class TmpRefusedWidenedFactory : GodotScript() {\n"
     "    fun kotlin_any(): Long {\n"
     "        val source: Any = mutableListOf<RefCounted>()\n"
     "        return source.toString().length.toLong()\n"
     "    }\n"
     "}\n",
     "which does not name a container at all"),
    # A function outside the class that *answers* a raw mutable container of references: every call site of it would be
    # an unowned container, so the return type is where the refusal belongs.
    ("refused-external-mutable-return",
     "fun tmpExternal(): MutableList<RefCounted> = mutableListOf()\n"
     "\n"
     "class TmpRefusedExternalMutableReturn : GodotScript() {\n"
     "    fun kotlin_any(): Long = tmpExternal().size.toLong()\n"
     "}\n",
     "the return type `tmpExternal: MutableList<RefCounted>` is a mutable container of"),
    # The user's own function under a stdlib factory's name. A token-level pass cannot resolve which one a bare call
    # site means, so it refuses where the ambiguity could cost a reference and names both remedies — rename, or the
    # qualified spelling, which *is* resolved. Where no `RefCounted` can appear the same name is left alone, which is
    # what `CASE_REWRITE_POSITIVES` asserts.
    ("refused-same-named-factory",
     "fun mutableListOf(): Long = 0L\n"
     "\n"
     "class TmpRefusedSameNamedFactory : GodotScript() {\n"
     "    @Export var pack: List<RefCounted> = listOf()\n"
     "\n"
     "    fun kotlin_any(): Long {\n"
     "        pack = mutableListOf<RefCounted>()\n"
     "        return mutableListOf()\n"
     "    }\n"
     "}\n",
     "is both a stdlib container builder and a function this source set declares",
     [], 1),
    # A view shares the parent's storage, so a view of an owning list written to an export is a raw alias of it.
    ("refused-view-of-alias",
     "class TmpRefusedViewOfAlias : GodotScript() {\n"
     "    @Export var pack: List<RefCounted> = listOf()\n"
     "\n"
     "    fun kotlin_any(): Long {\n"
     "        val alias: MutableList<RefCounted> = mutableListOf()\n"
     "        pack = alias.subList(0, alias.size)\n"
     "        return alias.size.toLong()\n"
     "    }\n"
     "}\n",
     "is a call on a receiver this pass did not create"),
    # A name is owning only when *every* route into it is, so one assignment from a generic helper that answers a raw
    # container unproves the name — including the route that was fine. `pending`'s initializer is a rewritten
    # `listOf()`; that is not enough, and the refusal is on the export write, not on the assignment beside it.
    ("refused-name-with-raw-route",
     "private fun <T> tmpRawRoute(): MutableList<T> = mutableListOf<T>()\n"
     "\n"
     "class TmpRefusedNameWithRawRoute : GodotScript() {\n"
     "    @Export var pack: List<RefCounted> = listOf()\n"
     "\n"
     "    private var pending: List<RefCounted> = listOf()\n"
     "\n"
     "    fun kotlin_any(): Long {\n"
     "        pending = tmpRawRoute<RefCounted>()\n"
     "        pack = pending\n"
     "        return pack.size.toLong()\n"
     "    }\n"
     "}\n",
     "is a name whose value this pass cannot trace to a container it made owning",
     [], 1),
    # A cast cannot be answered at runtime either: Kotlin's read-only `List` is a compile-time view over the same
    # object, so `listOf(1, 2) as MutableList<Int>` succeeds on a value nobody can mutate through.
    ("refused-cast-to-mutable-references",
     "class TmpRefusedCastToMutableReferences : GodotScript() {\n"
     "    fun kotlin_any(): Long {\n"
     "        val items: MutableList<RefCounted> = mutableListOf()\n"
     "        val widened: Any = items\n"
     "        val cast = widened as MutableList<RefCounted>\n"
     "        return cast.size.toLong()\n"
     "    }\n"
     "}\n",
     "casts to or tests"),
    # --- the qualified-name hole the eb73de1/bf08f1b review reproduced on an unmodified tree -----------------------------
    #
    # A qualified call used to be accepted on its spelling: `readOnlyBuilders` answered "read-only builder" for *any*
    # `Something.listOf()`, so a function of the author's own that happens to be named `listOf` installed a raw
    # `ArrayList` behind an export, and the generic helper that built it was left untouched in the compiled copy. A
    # read-only static type is not evidence — Kotlin/Native's `listOf(1, 2)` *is* an `ArrayList`, so
    # `(xs as MutableList<T>).add(v)` reaches the very object the type said nobody could mutate. What decides now is
    # the binding and the value's provenance, and the count is the other half of the claim: the generic helper, the
    # object that wraps it and the declaration beside the write are all ordinary Kotlin and stay unrefused.
    ("refused-qualified-own-listof",
     "private fun <T> tmpRawFactory(): MutableList<T> = mutableListOf<T>()\n"
     "\n"
     "private fun <T> tmpAppendRaw(xs: List<T>, value: T) {\n"
     "    (xs as MutableList<T>).add(value)\n"
     "}\n"
     "\n"
     "private object TmpFakeQualified {\n"
     "    fun listOf(): List<RefCounted> = tmpRawFactory<RefCounted>()\n"
     "}\n"
     "\n"
     "class TmpRefusedQualifiedOwnListOf : GodotScript() {\n"
     "    @Export var pack: List<RefCounted> = listOf()\n"
     "\n"
     "    fun kotlin_any(): Long {\n"
     "        pack = TmpFakeQualified.listOf()\n"
     "        tmpAppendRaw(pack, pack.first())\n"
     "        return pack.size.toLong()\n"
     "    }\n"
     "}\n",
     "could not prove every value its body answers is an owning container",
     [], 1),
    ("refused-qualified-own-mapof",
     "private fun <K, V> tmpRawTable(): MutableMap<K, V> = mutableMapOf<K, V>()\n"
     "\n"
     "private object TmpFakeTables {\n"
     "    fun mapOf(): Map<String, RefCounted> = tmpRawTable<String, RefCounted>()\n"
     "}\n"
     "\n"
     "class TmpRefusedQualifiedOwnMapOf : GodotScript() {\n"
     "    @Export var styles: Map<String, RefCounted> = mapOf()\n"
     "\n"
     "    fun kotlin_any(): Long {\n"
     "        styles = TmpFakeTables.mapOf()\n"
     "        return styles.size.toLong()\n"
     "    }\n"
     "}\n",
     "could not prove every value its body answers is an owning container",
     [], 1),
    # The same hole unqualified: a plain function that *declares* a read-only answer and hands back what a generic
    # helper made. The declared answer is what a signature-level rule had to go on, and it says nothing.
    ("refused-readonly-return-wrapper",
     "private fun <T> tmpRawWrapper(): MutableList<T> = mutableListOf<T>()\n"
     "\n"
     "private fun tmpWrapper(): List<RefCounted> = tmpRawWrapper<RefCounted>()\n"
     "\n"
     "class TmpRefusedReadOnlyReturnWrapper : GodotScript() {\n"
     "    @Export var pack: List<RefCounted> = listOf()\n"
     "\n"
     "    fun kotlin_any(): Long {\n"
     "        pack = tmpWrapper()\n"
     "        return pack.size.toLong()\n"
     "    }\n"
     "}\n",
     "declared answer `List<RefCounted>` says nothing about the object behind it",
     [], 1),
    # A generic helper that *creates* the container. Generic helpers stay legal — `CASE_REWRITE_POSITIVES` asserts the
    # mutating kind is left untouched in the compiled copy — but one whose body answers a raw container cannot be
    # installed behind an export, whatever its `<…>` argument is at the call site.
    ("refused-generic-helper-answer",
     "private fun <T> tmpMake(): MutableList<T> = mutableListOf<T>()\n"
     "\n"
     "class TmpRefusedGenericHelperAnswer : GodotScript() {\n"
     "    @Export var pack: List<RefCounted> = listOf()\n"
     "\n"
     "    fun kotlin_any(): Long {\n"
     "        pack = tmpMake<RefCounted>()\n"
     "        return pack.size.toLong()\n"
     "    }\n"
     "}\n",
     "could not prove every value its body answers is an owning container",
     [], 1),
    # Scope shadowing: a member named `listOf` makes every unqualified `listOf()` *inside that class* the member's,
    # which is what Kotlin does and what the pass has to follow — so both the property's own initializer and the write
    # are ambiguous, and both are refused with the two remedies (rename, or the qualified spelling, which is resolved
    # and rewritten). Exactly two lines: the generic helper above the class and the member itself stay legal. The
    # control is `CASE_REWRITE_POSITIVES`, where the same member exists and the call *outside* its scope is still the
    # stdlib one.
    ("refused-member-shadow-factory",
     "private fun <T> tmpRawShadow(): MutableList<T> = mutableListOf<T>()\n"
     "\n"
     "class TmpRefusedMemberShadowFactory : GodotScript() {\n"
     "    @Export var pack: List<RefCounted> = listOf()\n"
     "\n"
     "    private fun listOf(): List<RefCounted> = tmpRawShadow<RefCounted>()\n"
     "\n"
     "    fun kotlin_any(): Long {\n"
     "        pack = listOf()\n"
     "        return pack.size.toLong()\n"
     "    }\n"
     "}\n",
     "is both a stdlib container builder and a function this source set declares",
     [], 2),
    # The whole right-hand side, not the call it starts with. `mutableListOf<RefCounted>()` here *is* a container this
    # pass made owning, and a rule that stopped at the first call accepted the write — but stdlib `plus` copies element
    # by element into a fresh raw `ArrayList`, so what got installed behind `pack` was that copy, and the element added
    # afterwards through the generic helper got no ticket at its change. This is the review's own repro
    # (38aa40c / `logs/qoder-parity/codex-c-expression-tail-*.kt`), with the append and the release that made the
    # missing ticket visible. One line: the two generic helpers stay legal, and so does every ordinary use of `+`.
    ("refused-expression-tail-plus",
     "import godot.scripting.Godot\n"
     "import godot.scripting.RefCounted\n"
     "\n"
     "private fun <T> tmpRawTail(): MutableList<T> = mutableListOf<T>()\n"
     "\n"
     "private fun <T> tmpAppendTail(xs: List<T>, value: T) {\n"
     "    (xs as MutableList<T>).add(value)\n"
     "}\n"
     "\n"
     "class TmpRefusedExpressionTailPlus : GodotScript() {\n"
     "    @Export var pack: List<RefCounted> = listOf()\n"
     "\n"
     "    fun kotlin_any(): Long {\n"
     "        pack = mutableListOf<RefCounted>() + tmpRawTail<RefCounted>()\n"
     "        val fresh = Godot.instantiateRef(\"Gradient\", this)\n"
     "        tmpAppendTail(pack, fresh)\n"
     "        fresh.release()\n"
     "        return if (fresh.isAlive) 1L else 0L\n"
     "    }\n"
     "}\n",
     "is not the expression it starts with",
     [], 1),
    # `minus` is the same operation with the other spelling: it answers a fresh raw container, and the left operand
    # being owning says nothing about it.
    ("refused-expression-tail-minus",
     "import godot.scripting.RefCounted\n"
     "\n"
     "private fun <T> tmpRawTail(): MutableList<T> = mutableListOf<T>()\n"
     "\n"
     "class TmpRefusedExpressionTailMinus : GodotScript() {\n"
     "    @Export var pack: List<RefCounted> = listOf()\n"
     "\n"
     "    fun kotlin_any(): Long {\n"
     "        pack = mutableListOf<RefCounted>() - tmpRawTail<RefCounted>()\n"
     "        return pack.size.toLong()\n"
     "    }\n"
     "}\n",
     "is not the expression it starts with",
     [], 1),
    # A newline does not end a statement when the next line starts with a `.`, so this is *one* expression whose value
    # is the suffix's answer — a fresh raw copy. `expressionEnd` used to stop at the line break, which proved the first
    # line and installed the second one's value; the same-line spelling of this suffix was already refused, and its
    # message and line are unchanged by the fix (`refused-view-of-alias` and the creation pass still own it).
    ("refused-expression-tail-newline",
     "import godot.scripting.RefCounted\n"
     "\n"
     "class TmpRefusedExpressionTailNewline : GodotScript() {\n"
     "    @Export var pack: List<RefCounted> = listOf()\n"
     "\n"
     "    fun kotlin_any(): Long {\n"
     "        pack = mutableListOf<RefCounted>()\n"
     "            .toMutableList()\n"
     "        return pack.size.toLong()\n"
     "    }\n"
     "}\n",
     "is not the expression it starts with",
     [], 1),
    # An infix call is a tail too: `a mergedWith b` is `a.mergedWith(b)`, and what it answers is the helper's own raw
    # container. The infix *declaration* stays legal — it is ordinary non-exported Kotlin.
    ("refused-expression-tail-infix",
     "import godot.scripting.RefCounted\n"
     "\n"
     "private infix fun <T> MutableList<T>.tmpMergedWith(other: List<T>): MutableList<T> {\n"
     "    val merged = mutableListOf<T>()\n"
     "    merged.addAll(this)\n"
     "    merged.addAll(other)\n"
     "    return merged\n"
     "}\n"
     "\n"
     "private fun <T> tmpRawTail(): MutableList<T> = mutableListOf<T>()\n"
     "\n"
     "class TmpRefusedExpressionTailInfix : GodotScript() {\n"
     "    @Export var pack: List<RefCounted> = listOf()\n"
     "\n"
     "    fun kotlin_any(): Long {\n"
     "        pack = mutableListOf<RefCounted>() tmpMergedWith tmpRawTail<RefCounted>()\n"
     "        return pack.size.toLong()\n"
     "    }\n"
     "}\n",
     "is not the expression it starts with",
     [], 1),
    # Propagation through a local: the name is refused because the route into it is not owning. The variable fixpoint
    # inherits the whole-expression rule, so it cannot be reached by moving the tail one statement up.
    ("refused-expression-tail-local",
     "import godot.scripting.RefCounted\n"
     "\n"
     "private fun <T> tmpRawTail(): MutableList<T> = mutableListOf<T>()\n"
     "\n"
     "class TmpRefusedExpressionTailLocal : GodotScript() {\n"
     "    @Export var pack: List<RefCounted> = listOf()\n"
     "\n"
     "    fun kotlin_any(): Long {\n"
     "        val staged = mutableListOf<RefCounted>() + tmpRawTail<RefCounted>()\n"
     "        pack = staged\n"
     "        return pack.size.toLong()\n"
     "    }\n"
     "}\n",
     "is a name whose value this pass cannot trace to a container it made owning",
     [], 1),
    # Propagation through a function: a helper whose body answers a tailed expression is not owning, whatever it
    # declares. The helper's *declaration* stays legal.
    ("refused-expression-tail-helper",
     "import godot.scripting.RefCounted\n"
     "\n"
     "private fun <T> tmpRawTail(): MutableList<T> = mutableListOf<T>()\n"
     "\n"
     "private fun tmpTailedSource(): List<RefCounted> = mutableListOf<RefCounted>() + tmpRawTail<RefCounted>()\n"
     "\n"
     "class TmpRefusedExpressionTailHelper : GodotScript() {\n"
     "    @Export var pack: List<RefCounted> = listOf()\n"
     "\n"
     "    fun kotlin_any(): Long {\n"
     "        pack = tmpTailedSource()\n"
     "        return pack.size.toLong()\n"
     "    }\n"
     "}\n",
     "declared answer `List<RefCounted>` says nothing about the object behind it",
     [], 1),
    # --- control flow: a `return` inside a lambda is a **non-local** return out of the enclosing `fun` ------------------
    #
    # `also`/`apply` answer their receiver only while their lambda runs to the end, and only an `inline` parameter
    # accepts a bare `return` at all — which is why the shape below compiles and why no type reading catches it: the
    # declared answer `List<RefCounted>` is satisfied by the receiver *and* by the raw list the lambda returns, and the
    # value that actually leaves is the second one. This is the review's own repro (da3cdf2 /
    # `logs/qoder-parity/codex-c-nonlocal-return-input.kt`): the creation pass rewrote the outer `mutableListOf` and
    # installed the helper's answer, which was `tmpRawFactory`'s untouched `ArrayList`, so the element appended through
    # the generic helper took no credential and died with its caller's `release()`.
    #
    # The refusal lands on the write, at the write's own line, before anything is bound. The helper's *declaration*
    # stays legal — `tmpRawFactory` and `tmpEscapedAlso` are ordinary non-exported Kotlin, and only installing one of
    # them behind an export is what cannot be proven.
    ("refused-nonlocal-return-also",
     "import godot.scripting.RefCounted\n"
     "\n"
     "private fun <T> tmpRawFactory(): MutableList<T> = mutableListOf<T>()\n"
     "\n"
     "private fun tmpEscapedAlso(): List<RefCounted> {\n"
     "    return mutableListOf<RefCounted>().also { return tmpRawFactory<RefCounted>() }\n"
     "}\n"
     "\n"
     "class TmpRefusedNonlocalReturnAlso : GodotScript() {\n"
     "    @Export var pack: List<RefCounted> = listOf()\n"
     "\n"
     "    fun kotlin_any(): Long {\n"
     "        pack = tmpEscapedAlso()\n"
     "        return pack.size.toLong()\n"
     "    }\n"
     "}\n",
     "could not prove every value its body answers is an owning container",
     [], 1),
    # `apply` is the same suffix with the other receiver spelling, so it escapes the same way.
    ("refused-nonlocal-return-apply",
     "import godot.scripting.RefCounted\n"
     "\n"
     "private fun <T> tmpRawFactory(): MutableList<T> = mutableListOf<T>()\n"
     "\n"
     "private fun tmpEscapedApply(): List<RefCounted> {\n"
     "    return mutableListOf<RefCounted>().apply { return tmpRawFactory<RefCounted>() }\n"
     "}\n"
     "\n"
     "class TmpRefusedNonlocalReturnApply : GodotScript() {\n"
     "    @Export var pack: List<RefCounted> = listOf()\n"
     "\n"
     "    fun kotlin_any(): Long {\n"
     "        pack = tmpEscapedApply()\n"
     "        return pack.size.toLong()\n"
     "    }\n"
     "}\n",
     "could not prove every value its body answers is an owning container",
     [], 1),
    # An explicit label naming the enclosing function is just as non-local as a bare `return`, and is the spelling a
    # reader is *most* likely to believe is local.
    ("refused-nonlocal-return-label",
     "import godot.scripting.RefCounted\n"
     "\n"
     "private fun <T> tmpRawFactory(): MutableList<T> = mutableListOf<T>()\n"
     "\n"
     "private fun tmpEscapedLabel(): List<RefCounted> {\n"
     "    return mutableListOf<RefCounted>().also { return@tmpEscapedLabel tmpRawFactory<RefCounted>() }\n"
     "}\n"
     "\n"
     "class TmpRefusedNonlocalReturnLabel : GodotScript() {\n"
     "    @Export var pack: List<RefCounted> = listOf()\n"
     "\n"
     "    fun kotlin_any(): Long {\n"
     "        pack = tmpEscapedLabel()\n"
     "        return pack.size.toLong()\n"
     "    }\n"
     "}\n",
     "could not prove every value its body answers is an owning container",
     [], 1),
    # A label written on an **outer** lambda, returned to from a nested one. Which function a label belongs to is a
    # scope question this pass does not have to answer in order to know the receiver is not the value that leaves, so
    # it refuses rather than resolves.
    ("refused-nonlocal-return-outer-label",
     "import godot.scripting.RefCounted\n"
     "\n"
     "private fun <T> tmpRawFactory(): MutableList<T> = mutableListOf<T>()\n"
     "\n"
     "private fun tmpEscapedOuter(): List<RefCounted> {\n"
     "    return mutableListOf<RefCounted>().also outer@{\n"
     "        listOf(1).forEach { return@outer tmpRawFactory<RefCounted>() }\n"
     "    }\n"
     "}\n"
     "\n"
     "class TmpRefusedNonlocalReturnOuterLabel : GodotScript() {\n"
     "    @Export var pack: List<RefCounted> = listOf()\n"
     "\n"
     "    fun kotlin_any(): Long {\n"
     "        pack = tmpEscapedOuter()\n"
     "        return pack.size.toLong()\n"
     "    }\n"
     "}\n",
     "could not prove every value its body answers is an owning container",
     [], 1),
    # The same escape spelled at the write itself. Nothing is installed here — the `return` leaves `kotlin_any` before
    # the assignment completes — but the suffix's answer is no longer provably its receiver, so the tail rule that let
    # `.also { … }` through in the first place has to say so at the line rather than rewrite a factory whose value
    # never arrives.
    ("refused-nonlocal-return-at-write",
     "import godot.scripting.RefCounted\n"
     "\n"
     "class TmpRefusedNonlocalReturnAtWrite : GodotScript() {\n"
     "    @Export var pack: List<RefCounted> = listOf()\n"
     "\n"
     "    fun kotlin_any(): Long {\n"
     "        pack = mutableListOf<RefCounted>().also { return pack.size.toLong() }\n"
     "        return 0L\n"
     "    }\n"
     "}\n",
     "answers its receiver only when its lambda runs to the end",
     [], 1),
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

# P1-5's positive control: the two shapes the issue names, plus the one same-name pair whose windows really are
# disjoint because the fixed entry ends below where the vararg entry starts (`()` answers 0..0, `(a, vararg rest)`
# answers 1..any). The count is the assertion: five entries.
CASE_ACCEPTED_VARARGS = (
    "accepted-varargs",
    [("tmp_accepted_varargs.kt",
      "class TmpAcceptedVarargs : GodotScript() {\n"
      "    fun kotlin_only_vararg(vararg values: Long): Long = values.sum()\n"
      "\n"
      "    fun kotlin_required_then_vararg(label: String, vararg words: String): String =\n"
      "        label + \":\" + words.joinToString(\",\")\n"
      "\n"
      "    fun kotlin_split(): Long = 0L\n"
      "\n"
      "    fun kotlin_split(a: Long, vararg rest: Double): Double = a + rest.sum()\n"
      "\n"
      "    fun kotlin_state(): String = \"ok\"\n"
      "}\n")],
    "TmpAcceptedVarargs(5 methods, 0 properties)",
)

# P2-1's positive control: every math kind as a parameter, a return, an export with a constructor-literal default
# (qualified and unqualified, Color with and without alpha, negative components) and a signal argument.
CASE_ACCEPTED_MATH = (
    "accepted-math",
    [("tmp_accepted_math.kt",
      "class TmpAcceptedMath : GodotScript() {\n"
      "    @Export var a: Vector2 = Vector2(-1.5, 2.0)\n"
      "    @Export var b: Vector2i = godot.scripting.Vector2i(-3, 4)\n"
      "    @Export var c: Vector3 = Vector3(0.0, 1e3, -2.5)\n"
      "    @Export var d: Rect2 = Rect2(0.0, 0.0, 1.0, 1.0)\n"
      "    @Export var e: Color = Color(1.0, 0.0, 0.0)\n"
      "    @Export var f: Color = Color(0.0, 0.0, 0.0, 0.5)\n"
      "    @Export var g: Transform3D = Transform3D(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0)\n"
      "    @Export var h: Rect2i = Rect2i(0, 0, -1, 2)\n"
      "\n"
      "    @Export var p: NodePath = NodePath(\"../X\")\n"
      "    fun kotlin_all(a: Vector2, b: Vector2i, c: Vector3, d: Rect2): Color = e\n"
      "    fun kotlin_lists(a: List<Vector2>, b: List<Vector3>, c: List<Color>, d: NodePath): List<Vector2> = a\n"
      "    fun kotlin_rid(r: RID): RID = r\n"
      "\n"
      "    @Signal fun kotlin_moved(to: Vector2, area: Rect2) {}\n"
      "\n"
      "    fun kotlin_state(): String = \"ok\"\n"
      "}\n")],
    "TmpAcceptedMath(5 methods, 9 properties)",
)

# P1-11's positive control: a file holding a script class *and* ordinary generic Kotlin beside it — a generic class with
# a constructor parameter and a generic supertype, a `where` function, a delegating class, an exception type with a
# library base. Only the script class mounts, so the count is one class with its own members.
CASE_ACCEPTED_GENERIC_HELPERS = (
    "accepted-generic-helpers",
    [("tmp_accepted_generic_helpers.kt",
      "interface Source<out T> { fun next(): T }\n"
      "\n"
      "class Repeat<T>(private val value: T) : Source<T> { override fun next(): T = value }\n"
      "\n"
      "class Wrapped(inner: Source<Long>) : Source<Long> by inner\n"
      "\n"
      "class GameError(message: String) : RuntimeException(message)\n"
      "\n"
      "fun <T : Comparable<T>> maxOf3(a: T, b: T, c: T): T where T : Any = maxOf(a, maxOf(b, c))\n"
      "\n"
      "class TmpAcceptedGenericHelpers : GodotScript() {\n"
      "    private val source: Source<Long> = Wrapped(Repeat(4L))\n"
      "\n"
      "    fun kotlin_next(): Long = maxOf3(source.next(), 1L, 2L)\n"
      "\n"
      "    fun kotlin_state(): String = \"ok\"\n"
      "}\n")],
    "TmpAcceptedGenericHelpers(2 methods, 0 properties)",
)

# P1-10's positive control: bare `@Rpc`, every named argument, bare and qualified enum spellings.
CASE_ACCEPTED_RPC = (
    "accepted-rpc",
    [("tmp_accepted_rpc.kt",
      "class TmpAcceptedRpc : GodotScript() {\n"
      "    @Rpc fun kotlin_a() {}\n"
      "\n"
      "    @Rpc(mode = RpcMode.ANY_PEER, callLocal = true, transferMode = TransferMode.UNRELIABLE, channel = 2)\n"
      "    fun kotlin_b(amount: Long) {}\n"
      "\n"
      "    @Rpc(transferMode = UNRELIABLE_ORDERED) fun kotlin_c() {}\n"
      "\n"
      "    fun kotlin_state(): String = \"ok\"\n"
      "}\n")],
    "TmpAcceptedRpc(4 methods, 0 properties)",
)

# P3-2a's positive control: a base that no probe script uses (RigidBody2D, three generated classes below Node), a Node
# export that is legal because of that chain, and an engine virtual the hand-written Node declares.
CASE_ACCEPTED_ENGINE_BASE = (
    "accepted-engine-base",
    [("tmp_accepted_engine_base.kt",
      "import godot.api.RigidBody2D\n"
      "import godot.scripting.Node\n"
      "class TmpAcceptedEngineBase : RigidBody2D() {\n"
      "    @Export var follow: Node? = null\n"
      "    override fun _ready() {}\n"
      "    fun kotlin_state(): String = \"ok\"\n"
      "}\n")],
    "TmpAcceptedEngineBase(2 methods, 1 properties)",
)

# P5-345's half of the pair the refusal `syntax-highlighting-runtime-name` is the other half of: the runtime
# `SyntaxHighlighter` answers `GDVIRTUAL1RC(Dictionary, _get_line_syntax_highlighting, int)`
# (scene/resources/syntax_highlighter.h:52) exactly as the editor's `@Tool` subclass does, so the gate accepts it — and
# it accepts it *by that spelling*, which is why the accepted file differs from the refused one only in the method name.
# No `@Tool` here: requiring one on a runtime highlighter would be a rule the engine does not have.
CASE_ACCEPTED_HIGHLIGHTER = (
    "accepted-highlighter",
    [("tmp_accepted_highlighter.kt",
      "import godot.api.SyntaxHighlighter\n"
      "import godot.scripting.Color\n"
      "import godot.scripting.SyntaxHighlighting\n"
      "class TmpAcceptedHighlighter : SyntaxHighlighter() {\n"
      "    fun _get_line_syntax_highlighting(line: Long): SyntaxHighlighting =\n"
      "        SyntaxHighlighting(mapOf(0 to Color(1.0, 0.0, 0.0)))\n"
      "}\n")],
    "TmpAcceptedHighlighter(1 methods, 0 properties)",
)

# P5-346b's half of the pair the three `code-completion-*` refusals are the other half of. Two things are proven here,
# and the second is the one the round depends on:
#  * the trio mounts — `_request_code_completion(force)` / `_filter_code_completion_candidates(candidates)` /
#    `_confirm_code_completion(replace)` are the three names `CodeEdit` binds at scene/gui/code_edit.cpp:3221-3223, and
#    the middle one is the shape rule's own spelling;
#  * a method that *keeps the shape under another name* is accepted, which is what
#    `binding/src/scripts/kotlin/kotlin_custom_code_edit_unbound.kt` is: the name-negative for all three virtuals. The
#    engine routes the filter by name alone (`GDVIRTUAL_IS_OVERRIDDEN`, :3874, then the call at :3897), so a negative that
#    also changed the parameter type would show nothing about the name — it could only show that the shape was unusable.
#    A gate that refused that file would force the negative to be wrong.
CASE_ACCEPTED_CODE_COMPLETION = (
    "accepted-code-completion",
    [("tmp_accepted_code_completion.kt",
      "import godot.api.CodeEdit\n"
      "import godot.scripting.CodeCompletionOptions\n"
      "class TmpAcceptedCodeCompletion : CodeEdit() {\n"
      "    fun _request_code_completion(force: Boolean) {}\n"
      "\n"
      "    fun _filter_code_completion_candidates(candidates: CodeCompletionOptions): CodeCompletionOptions = candidates\n"
      "\n"
      "    fun _confirm_code_completion(replace: Boolean) {}\n"
      "\n"
      "    fun _filter_code_completion_candidates_unused(candidates: CodeCompletionOptions): CodeCompletionOptions =\n"
      "        candidates\n"
      "}\n")],
    "TmpAcceptedCodeCompletion(4 methods, 0 properties)",
)

# P5-347a — the positive control for the rule above: the one spelling the hub can use. It carries the second parameter
# name the engine reads *by* (`observer`/the timing trio are the engine's own names, animation_tree.cpp:54-66) and the
# six-key record shape the writer publishes, and it has to coexist with the P5-346a AudioStream spelling of the same
# virtual name in one generator run — the two refusals above are only narrow if this pair still builds.
CASE_ACCEPTED_ANIMATION_NODE_PARAMETERS = (
    "accepted-animation-node-parameters",
    [("tmp_accepted_animation_node_parameters.kt",
      "import godot.api.AnimationNode\n"
      "import godot.api.PropertyHint\n"
      "import godot.api.PropertyUsageFlags\n"
      "import godot.api.VariantType\n"
      "import godot.scripting.AnimationNodeParameters\n"
      "import godot.scripting.AnimationNodeParameters.Parameter\n"
      "import godot.scripting.StringName\n"
      "class TmpAcceptedAnimationNode : AnimationNode() {\n"
      "    fun _get_parameter_list(): AnimationNodeParameters = AnimationNodeParameters(\n"
      "        listOf(Parameter(\"gain\", VariantType.FLOAT.value, \"\", PropertyHint.NONE.value, \"\",\n"
      "            PropertyUsageFlags.DEFAULT.value)))\n"
      "\n"
      "    fun _get_parameter_default_value(parameter: StringName): Any? = null\n"
      "\n"
      "    fun _is_parameter_read_only(parameter: StringName): Boolean = false\n"
      "\n"
      "    fun _has_filter(): Boolean = true\n"
      "}\n")],
    "TmpAcceptedAnimationNode(4 methods, 0 properties)",
)

# P5-347b — the positive control for the rule above: the one spelling the hub can use, and it has to coexist with the
# quartet of P5-347a in the *same* class and the same generator run. One rebuild asks a reached node both calls — the
# child table at animation_tree.cpp:857 and the parameter list at :840 — so two rules keyed on one type name each would
# otherwise be satisfiable by a scanner that only ever looked at one of them. The child table is a *list* of pairs, which
# is what makes the naming refusals above expressible: GDScript cannot write a repeated key at all.
CASE_ACCEPTED_ANIMATION_NODE_CHILDREN = (
    "accepted-animation-node-children",
    [("tmp_accepted_animation_node_children.kt",
      "import godot.api.AnimationNode\n"
      "import godot.api.PropertyHint\n"
      "import godot.api.PropertyUsageFlags\n"
      "import godot.api.VariantType\n"
      "import godot.scripting.AnimationNodeChildren\n"
      "import godot.scripting.AnimationNodeChildren.Child\n"
      "import godot.scripting.AnimationNodeParameters\n"
      "import godot.scripting.AnimationNodeParameters.Parameter\n"
      "class TmpAcceptedAnimationNodeChildren : AnimationNode() {\n"
      "    fun _get_parameter_list(): AnimationNodeParameters = AnimationNodeParameters(\n"
      "        listOf(Parameter(\"gain\", VariantType.FLOAT.value, \"\", PropertyHint.NONE.value, \"\",\n"
      "            PropertyUsageFlags.DEFAULT.value)))\n"
      "\n"
      "    fun _get_child_nodes(): AnimationNodeChildren = AnimationNodeChildren(listOf(Child(\"alpha\", 0L)))\n"
      "}\n")],
    "TmpAcceptedAnimationNodeChildren(2 methods, 0 properties)",
)

# P3-2c's positive control: wrapper classes as parameters (plain, nullable with a `null` default) and returns, and an
# engine virtual whose parameter is one.
CASE_ACCEPTED_WRAPPED_PARAMS = (
    "accepted-wrapped-params",
    [("tmp_accepted_wrapped_params.kt",
      "import godot.api.InputEvent\n"
      "import godot.api.Area2D\n"
      "import godot.api.LabelSettings\n"
      "class TmpAcceptedWrappedParams : GodotScript() {\n"
      "    fun _unhandled_input(event: InputEvent) {}\n"
      "    fun kotlin_area(area: Area2D, other: Area2D? = null): Area2D? = other ?: area\n"
      "    fun kotlin_settings(settings: LabelSettings): LabelSettings = settings\n"
      "    fun kotlin_state(): String = \"ok\"\n"
      "}\n")],
    "TmpAcceptedWrappedParams(4 methods, 0 properties)",
)

# P1-8's positive control: both class annotations on one class, in either order with a modifier between.
CASE_ACCEPTED_GLOBAL = (
    "accepted-global-class",
    [("tmp_accepted_global_class.kt",
      "@Icon(\"res://icon.svg\")\n"
      "@GlobalClass\n"
      "@Tool\n"
      "open class TmpAcceptedGlobalClass : GodotScript() {\n"
      "    fun kotlin_state(): String = \"ok\"\n"
      "}\n")],
    "TmpAcceptedGlobalClass(1 methods, 0 properties)",
)

# P1-7's positive control: a setter block, a getter expression followed by a setter, a read-only getter, a `public set`
# with no body, and a getter on an object export (no ownership accessor is appended to a Node).
CASE_ACCEPTED_ACCESSORS = (
    "accepted-accessors",
    [("tmp_accepted_accessors.kt",
      "class TmpAcceptedAccessors : GodotScript() {\n"
      "    @Export var hp: Long = 10\n"
      "        set(value) {\n"
      "            field = value.coerceAtLeast(0L)\n"
      "        }\n"
      "\n"
      "    @Export var title: String = \"x\"\n"
      "        get() = field.uppercase()\n"
      "        set(value) { field = value.trim() }\n"
      "\n"
      "    @Export val doubled: Long = 4\n"
      "        get() = field * 2\n"
      "\n"
      "    @Export var speed: Double = 1.5\n"
      "        public set\n"
      "\n"
      "    fun kotlin_state(): String = \"ok\"\n"
      "}\n")],
    "TmpAcceptedAccessors(1 methods, 4 properties)",
)

# P1-6's positive control: each nullable object spelling as a parameter, `= null` as a default, and a nullable return.
CASE_ACCEPTED_NULLABLE = (
    "accepted-nullable",
    [("tmp_accepted_nullable.kt",
      "class TmpAcceptedNullable : GodotScript() {\n"
      "    fun kotlin_node(n: Node?): Boolean = n == null\n"
      "\n"
      "    fun kotlin_node2d(n: Node2D?, label: String = \"x\"): String = label\n"
      "\n"
      "    fun kotlin_ref(r: RefCounted? = null): Boolean = r == null\n"
      "\n"
      "    fun kotlin_object(o: GodotObject?): Boolean = o == null\n"
      "\n"
      "    fun kotlin_back(n: Node2D?): Node2D? = n\n"
      "\n"
      "    fun kotlin_state(): String = \"ok\"\n"
      "}\n")],
    "TmpAcceptedNullable(6 methods, 0 properties)",
)

CASE_ACCEPTED_BOOLEAN_ROW_MAP_INSPECTOR = (
    "accepted-boolean-row-map-inspector",
    [("tmp_accepted_boolean_row_map_inspector.kt",
      "class TmpAcceptedBooleanRowMapInspector : GodotScript() {\n"
      "    @Export(valueRowsInspector = true) var named: Map<String, List<Boolean>> = mapOf(\"行🎮\" to listOf(true, false), \"\" to listOf())\n"
      "    @Export(valueRowsInspector = true) var namedNullable: Map<String, List<Boolean?>> = mapOf(\"行🎮\" to listOf(true, null), \"\" to listOf())\n"
      "    @Export(valueRowsInspector = true) var indexed: Map<Long, List<Boolean>> = mapOf(9007199254740993L to listOf(false), 0L to listOf())\n"
      "    @Export(valueRowsInspector = true) var indexedNullable: Map<Long, List<Boolean?>> = mapOf(-9223372036854775808L to listOf(null), 9223372036854775807L to listOf())\n"
      "}\n")],
    "TmpAcceptedBooleanRowMapInspector(0 methods, 4 properties)",
)

CASE_ACCEPTED_STRING_ROW_MAP_INSPECTOR = (
    "accepted-string-row-map-inspector",
    [("tmp_accepted_string_row_map_inspector.kt",
      "class TmpAcceptedStringRowMapInspector : GodotScript() {\n"
      "    @Export(valueRowsInspector = true) var named: Map<String, List<String>> = mapOf(\"行🎮\" to listOf(\"é\", \"☃\"), \"\" to listOf())\n"
      "    @Export(valueRowsInspector = true) var namedNullable: Map<String, List<String?>> = mapOf(\"行🎮\" to listOf(\"☃\", null), \"\" to listOf())\n"
      "    @Export(valueRowsInspector = true) var indexed: Map<Long, List<String>> = mapOf(9007199254740993L to listOf(\"\"), 0L to listOf())\n"
      "    @Export(valueRowsInspector = true) var indexedNullable: Map<Long, List<String?>> = mapOf(-9223372036854775808L to listOf(null), 9223372036854775807L to listOf())\n"
      "}\n")],
    "TmpAcceptedStringRowMapInspector(0 methods, 4 properties)",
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


# #63's positive control, and the only three-layer chain here: Kotlin re-opens the member an `override` replaces, so
# one `open` at the root is enough for `override` → `override` below it, and a generator that read only the `open`
# modifier would refuse the third layer. Each layer also declares a member of its own, so the leaf's count is the sum
# the merge has to reach — its own two plus one inherited from each layer above — and a merge that dropped an
# ancestor, or kept the overridden name twice, gets a different number. `depth` is the same claim on the exported
# channel: overridden twice, and it arrives in the leaf's table once.
CASE_ACCEPTED_IMPLICIT_OPEN = (
    "accepted-implicit-open",
    [("tmp_accepted_implicit_root.kt",
      "open class TmpAcceptedImplicitRoot : GodotScript() {\n"
      "    @Export open var depth: Long = 1\n"
      "\n"
      "    open fun kotlin_layer(): Long = 1L\n"
      "\n"
      "    fun root_only(): Long = 10L\n"
      "}\n"),
     ("tmp_accepted_implicit_middle.kt",
      "open class TmpAcceptedImplicitMiddle : TmpAcceptedImplicitRoot() {\n"
      "    @Export override var depth: Long = 2\n"
      "\n"
      "    override fun kotlin_layer(): Long = 2L\n"
      "\n"
      "    fun middle_only(): Long = 20L\n"
      "}\n"),
     ("tmp_accepted_implicit_leaf.kt",
      "class TmpAcceptedImplicitLeaf : TmpAcceptedImplicitMiddle() {\n"
      "    @Export override var depth: Long = 3\n"
      "\n"
      "    override fun kotlin_layer(): Long = 3L\n"
      "\n"
      "    fun kotlin_state(): String = \"depth=$depth layer=${kotlin_layer()}\"\n"
      "}\n")],
    "TmpAcceptedImplicitLeaf(4 methods, 1 properties, inherits TmpAcceptedImplicitMiddle → TmpAcceptedImplicitRoot)",
)

# The other direction of the same rule: `final override` is *legal* Kotlin — it is how an author closes a chain — so
# the layer that carries it has to be mounted rather than refused. A `final` field that made the generator refuse
# every `final override` would satisfy both negatives above and fail here.
CASE_ACCEPTED_FINAL_OVERRIDE = (
    "accepted-final-override",
    [("tmp_accepted_final_root.kt",
      "open class TmpAcceptedFinalRoot : GodotScript() {\n"
      "    @Export open var depth: Long = 1\n"
      "\n"
      "    open fun kotlin_layer(): Long = 1L\n"
      "}\n"),
     ("tmp_accepted_final_middle.kt",
      "open class TmpAcceptedFinalMiddle : TmpAcceptedFinalRoot() {\n"
      "    @Export final override var depth: Long = 2\n"
      "\n"
      "    final override fun kotlin_layer(): Long = 2L\n"
      "}\n")],
    "TmpAcceptedFinalMiddle(1 methods, 1 properties, inherits TmpAcceptedFinalRoot)",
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


# The ownership rewrite's positive control, and the only case here that reads the *compiled copy* rather than the
# table summary: what is under test is what the rewrite did to the source, and a table line cannot show that. Each
# expectation is (a substring identifying exactly one line of the body, what that line must carry once compiled, what
# it must not). `None` on either side means "not asserted".
#
# The compiled copy lives in `build/generated/godotScriptSources/` and is line-for-line the author's file — no edit may
# add or remove a line, because the deployed source under `res://scripts/` keeps the author's bytes and three consumers
# read line numbers off it. That invariant is what makes these assertions per-line at all, and the block below asserts
# it again on this file rather than trusting it.
#
# The shapes are the two directions of the same rule. Rewritten: the qualified stdlib spelling, an import alias, and a
# declaration whose type lives in the call rather than an annotation. Left exactly as written: every spelling whose
# element type is not `RefCounted` — the explicit `ArrayList<Long>`/`HashMap<String, Long>` heads, a preallocated
# `ArrayList<String>(4)`, a `toMutableList()` in ordinary code, a `::` reference to a function that is not a factory,
# and a helper answering `List<RefCounted>`. A generator that satisfied the refusals above by refusing or respelling
# everything fails here rather than passing quietly.
GENERATED_SOURCES = BINDING / "build/generated/godotScriptSources"

CASE_REWRITE_POSITIVES = [
    ("accepted-ownership-rewrite",
    [("tmp_accepted_ownership_rewrite.kt",
      "import godot.scripting.RefCounted\n"
      "import kotlin.collections.mutableListOf as makeList\n"
      "import kotlin.collections.mutableMapOf as makeMap\n"
      "\n"
      "fun tmpReadOnly(): List<RefCounted> = listOf()\n"
      "\n"
      "fun tmpNumbers(): ArrayList<Long> = arrayListOf()\n"
      "\n"
      "fun tmpTable(): HashMap<String, Long> = HashMap(4)\n"
      "\n"
      "class TmpAcceptedOwnershipRewrite : GodotScript() {\n"
      "    @Export var pack: List<RefCounted> = listOf()\n"
      "\n"
      "    @Export var styles: Map<String, RefCounted> = mapOf()\n"
      "\n"
      "    private var alias = mutableListOf<RefCounted>()\n"
      "\n"
      "    private var tableAlias: MutableMap<String, RefCounted> = makeMap()\n"
      "\n"
      "    fun kotlin_qualified(): Long {\n"
      "        pack = kotlin.collections.mutableListOf<RefCounted>()\n"
      "        styles = kotlin.collections.mutableMapOf<String, RefCounted>()\n"
      "        return 0L\n"
      "    }\n"
      "\n"
      "    fun kotlin_aliased(): Long {\n"
      "        pack = makeList<RefCounted>()\n"
      "        styles = tableAlias\n"
      "        return 0L\n"
      "    }\n"
      "\n"
      "    fun kotlin_inferred(): Long {\n"
      "        pack = alias\n"
      "        return alias.size.toLong()\n"
      "    }\n"
      "\n"
      "    fun kotlin_helper(): Long {\n"
      "        pack = tmpReadOnly()\n"
      "        val maker = ::tmpReadOnly\n"
      "        return maker().size.toLong()\n"
      "    }\n"
      "\n"
      "    fun kotlin_standard(): Long {\n"
      "        val numbers: ArrayList<Long> = arrayListOf()\n"
      "        val names = ArrayList<String>(4)\n"
      "        val counts: HashMap<String, Long> = HashMap(4)\n"
      "        val more: MutableList<Long> = mutableListOf()\n"
      "        val text = listOf(1L).toMutableList()\n"
      "        val cells: MutableMap<String, Long> = mutableMapOf()\n"
      "        val view = tmpNumbers()\n"
      "        val table = tmpTable()\n"
      "        return (numbers.size + names.size + counts.size + more.size + text.size + cells.size +\n"
      "            view.size + table.size).toLong()\n"
      "    }\n"
      "\n"
      "    fun kotlin_state(): String = \"pack=${pack.size} styles=${styles.size}\"\n"
      "}\n")],
    "TmpAcceptedOwnershipRewrite(6 methods, 2 properties)",
    [("@Export var pack",
      "?: return; godot.binding.ExportedRefs.reattach(this, \"pack\", field, value)", "rebind"),
     ("private var alias =", "godot.binding.OwnedContainers.listOf<RefCounted>()", "= mutableListOf<"),
     ("private var tableAlias", "godot.binding.OwnedContainers.mapOf()", "= makeMap()"),
     ("pack = kotlin.collections.mutableListOf", "godot.binding.OwnedContainers.listOf<RefCounted>()", None),
     ("styles = kotlin.collections.mutableMapOf", "godot.binding.OwnedContainers.mapOf<String, RefCounted>()", None),
     ("pack = makeList", "godot.binding.OwnedContainers.listOf<RefCounted>()", None),
     ("pack = alias", None, "OwnedContainers"),
     ("pack = tmpReadOnly()", None, "OwnedContainers"),
     ("val maker = ::tmpReadOnly", None, "OwnedContainers"),
     ("fun tmpNumbers(): ArrayList<Long> = arrayListOf()", None, "OwnedContainers"),
     ("fun tmpTable(): HashMap<String, Long> = HashMap(4)", None, "OwnedContainers"),
     ("val numbers: ArrayList<Long> = arrayListOf()", None, "OwnedContainers"),
     ("val names = ArrayList<String>(4)", None, "OwnedContainers"),
     ("val counts: HashMap<String, Long> = HashMap(4)", None, "OwnedContainers"),
     ("val more: MutableList<Long> = mutableListOf()", None, "OwnedContainers"),
     ("val text = listOf(1L).toMutableList()", None, "OwnedContainers"),
     ("val cells: MutableMap<String, Long> = mutableMapOf()", None, "OwnedContainers"),
     ("fun tmpReadOnly(): List<RefCounted> = listOf()",
      "godot.binding.OwnedContainers.listOf()", "= listOf()")],
    ),
    # The other half of the qualified-name hole: what a *correct* program looks like, on the same pass. A generic
    # helper stays ordinary Kotlin whether it mutates (`(xs as MutableList<T>).add(v)` reaches the hooks because an
    # `OwnedList` *is* a `MutableList`) or creates with an element type of `T`; a same-named member is followed where
    # Kotlin follows it and left alone where it does not; and a qualified call is accepted only when the callee's body
    # answers something this pass created — `TmpOwnedFake.listOf()` spells the stdlib factory out, so it is rewritten
    # and proven, and the call site that installs it is not touched.
    ("accepted-generic-helper-ownership",
     [("tmp_accepted_generic_helper_ownership.kt",
       "import godot.scripting.RefCounted\n"
       "\n"
       "private fun <T> tmpAppendRaw(xs: List<T>, value: T) {\n"
       "    (xs as MutableList<T>).add(value)\n"
       "}\n"
       "\n"
       "private fun <T> tmpRawFactory(): MutableList<T> = mutableListOf<T>()\n"
       "\n"
       "private object TmpOwnedFake {\n"
       "    fun listOf(): List<RefCounted> = kotlin.collections.listOf<RefCounted>()\n"
       "\n"
       "    fun mapOf(): Map<String, RefCounted> = kotlin.collections.mapOf<String, RefCounted>()\n"
       "}\n"
       "\n"
       "val tmpTopLevel: List<RefCounted> = listOf()\n"
       "\n"
       "class TmpAcceptedGenericHelperOwnership : GodotScript() {\n"
       "    @Export var pack: List<RefCounted> = listOf()\n"
       "\n"
       "    @Export var styles: Map<String, RefCounted> = mapOf()\n"
       "\n"
       "    fun kotlin_helper(): Long {\n"
       "        pack = mutableListOf<RefCounted>()\n"
       "        if (tmpTopLevel.isNotEmpty()) tmpAppendRaw(pack, tmpTopLevel.first())\n"
       "        return pack.size.toLong()\n"
       "    }\n"
       "\n"
       "    fun kotlin_qualified_owned(): Long {\n"
       "        pack = TmpOwnedFake.listOf()\n"
       "        styles = TmpOwnedFake.mapOf()\n"
       "        return (pack.size + styles.size).toLong()\n"
       "    }\n"
       "\n"
       "    fun kotlin_top_level_name(): Long {\n"
       "        pack = tmpTopLevel\n"
       "        return pack.size.toLong()\n"
       "    }\n"
       "\n"
       "    fun kotlin_raw_helper(): Long = tmpRawFactory<RefCounted>().size.toLong()\n"
       "}\n")],
     "TmpAcceptedGenericHelperOwnership(4 methods, 2 properties)",
     [("private fun <T> tmpAppendRaw(xs: List<T>, value: T)", None, "OwnedContainers"),
      ("(xs as MutableList<T>).add(value)", None, "OwnedContainers"),
      ("private fun <T> tmpRawFactory(): MutableList<T>", None, "OwnedContainers"),
      ("fun kotlin_raw_helper(): Long = tmpRawFactory<RefCounted>()", None, "OwnedContainers"),
      ("fun listOf(): List<RefCounted> = kotlin.collections.listOf",
       "godot.binding.OwnedContainers.listOf<RefCounted>()", None),
      ("fun mapOf(): Map<String, RefCounted> = kotlin.collections.mapOf",
       "godot.binding.OwnedContainers.mapOf<String, RefCounted>()", None),
      ("val tmpTopLevel: List<RefCounted> = listOf()",
       "godot.binding.OwnedContainers.listOf()", "= listOf()"),
      ("pack = mutableListOf<RefCounted>()", "godot.binding.OwnedContainers.listOf<RefCounted>()", None),
      ("pack = TmpOwnedFake.listOf()", None, "OwnedContainers"),
      ("styles = TmpOwnedFake.mapOf()", None, "OwnedContainers"),
      ("pack = tmpTopLevel", None, "OwnedContainers")],
    ),
    # Scope shadowing, positive: a member named `listOf` in *another* classifier says nothing about the unqualified
    # `listOf()` here, and an `import … as` decides the alias. This is the control for
    # `refused-member-shadow-factory` and for the by-name whole-file refusal the review called a standard-Kotlin
    # regression — the shadow rule has to fire inside the shadowing scope and nowhere else.
    ("accepted-shadow-scope",
     [("tmp_accepted_shadow_scope.kt",
       "import godot.scripting.RefCounted\n"
       "import kotlin.collections.listOf as stdListOf\n"
       "\n"
       "private fun <T> tmpRawShadow(): MutableList<T> = mutableListOf<T>()\n"
       "\n"
       "private object TmpShadowScope {\n"
       "    fun listOf(): List<RefCounted> = tmpRawShadow<RefCounted>()\n"
       "}\n"
       "\n"
       "class TmpAcceptedShadowScope : GodotScript() {\n"
       "    @Export var pack: List<RefCounted> = listOf()\n"
       "\n"
       "    fun kotlin_aliased_stdlib(): Long {\n"
       "        pack = stdListOf()\n"
       "        return pack.size.toLong()\n"
       "    }\n"
       "\n"
       "    fun kotlin_state(): String = \"pack=${pack.size}\"\n"
       "}\n")],
     "TmpAcceptedShadowScope(2 methods, 1 properties)",
     [("@Export var pack: List<RefCounted> = listOf()",
       "godot.binding.OwnedContainers.listOf()", "= listOf()"),
      ("pack = stdListOf()", "godot.binding.OwnedContainers.listOf()", "stdListOf"),
      ("fun listOf(): List<RefCounted> = tmpRawShadow<RefCounted>()", None, "OwnedContainers"),
      ("private fun <T> tmpRawShadow(): MutableList<T>", None, "OwnedContainers")],
    ),
    # The control for the six `refused-expression-tail-*` cases: the remedy those refusals print is itself standard
    # Kotlin and has to be accepted, on one line, continued onto the next line, in `apply` as well as `also`, behind a
    # local name and behind a helper's body — because `also`/`apply` answer their receiver, so the container this pass
    # made owning *is* the value installed. `kotlin_plain` is the other half of "not globally disabled": `+`,
    # `toMutableList()` and an infix call in code that writes no export are untouched.
    ("accepted-expression-tail",
     [("tmp_accepted_expression_tail.kt",
       "import godot.scripting.Godot\n"
       "import godot.scripting.GodotScript\n"
       "import godot.scripting.RefCounted\n"
       "\n"
       "private fun <T> tmpAppendTail(xs: List<T>, value: T) {\n"
       "    (xs as MutableList<T>).add(value)\n"
       "}\n"
       "\n"
       "private infix fun <T> MutableList<T>.tmpMergedWith(other: List<T>): MutableList<T> = mutableListOf<T>()\n"
       "\n"
       "private fun tmpTailedRemedy(host: GodotScript): List<RefCounted> =\n"
       "    mutableListOf<RefCounted>().also { tmpAppendTail(it, Godot.instantiateRef(\"Gradient\", host)) }\n"
       "\n"
       "class TmpAcceptedExpressionTail : GodotScript() {\n"
       "    @Export var pack: List<RefCounted> = listOf()\n"
       "\n"
       "    fun kotlin_suffix(): Long {\n"
       "        pack = mutableListOf<RefCounted>().also { tmpAppendTail(it, Godot.instantiateRef(\"Gradient\", this)) }\n"
       "        return pack.size.toLong()\n"
       "    }\n"
       "\n"
       "    fun kotlin_suffix_newline(): Long {\n"
       "        pack = arrayListOf<RefCounted>()\n"
       "            .also { tmpAppendTail(it, Godot.instantiateRef(\"Gradient\", this)) }\n"
       "        return pack.size.toLong()\n"
       "    }\n"
       "\n"
       "    fun kotlin_apply_newline(): Long {\n"
       "        pack = kotlin.collections.mutableListOf<RefCounted>()\n"
       "            .apply { tmpAppendTail(this, Godot.instantiateRef(\"Gradient\", this@TmpAcceptedExpressionTail)) }\n"
       "        return pack.size.toLong()\n"
       "    }\n"
       "\n"
       "    fun kotlin_helper(): Long {\n"
       "        pack = tmpTailedRemedy(this)\n"
       "        return pack.size.toLong()\n"
       "    }\n"
       "\n"
       "    fun kotlin_local(): Long {\n"
       "        val staged = mutableListOf<RefCounted>().also { tmpAppendTail(it, Godot.instantiateRef(\"Gradient\", this)) }\n"
       "        pack = staged\n"
       "        return pack.size.toLong()\n"
       "    }\n"
       "\n"
       "    fun kotlin_plain(): Long {\n"
       "        val numbers = listOf(1L) + listOf(2L)\n"
       "        val text = listOf(1L).toMutableList()\n"
       "        val merged = mutableListOf(1L) tmpMergedWith listOf(2L)\n"
       "        return (numbers.size + text.size + merged.size).toLong()\n"
       "    }\n"
       "}\n")],
     "TmpAcceptedExpressionTail(6 methods, 1 properties)",
     [("pack = mutableListOf<RefCounted>().also { tmpAppendTail(it,",
       "godot.binding.OwnedContainers.listOf<RefCounted>()", None),
      ("pack = arrayListOf<RefCounted>()", "godot.binding.OwnedContainers.listOf<RefCounted>()", None),
      ("pack = kotlin.collections.mutableListOf<RefCounted>()",
       "godot.binding.OwnedContainers.listOf<RefCounted>()", None),
      ("private fun tmpTailedRemedy(host: GodotScript): List<RefCounted> =", None, "OwnedContainers"),
      ("    mutableListOf<RefCounted>().also { tmpAppendTail(it, Godot.instantiateRef(\"Gradient\", host)) }",
       "godot.binding.OwnedContainers.listOf<RefCounted>()", None),
      ("val staged = mutableListOf<RefCounted>().also { tmpAppendTail(it,",
       "godot.binding.OwnedContainers.listOf<RefCounted>()", None),
      ("pack = staged", None, "OwnedContainers"),
      ("pack = tmpTailedRemedy(this)", None, "OwnedContainers"),
      ("(xs as MutableList<T>).add(value)", None, "OwnedContainers"),
      ("private infix fun <T> MutableList<T>.tmpMergedWith(other: List<T>)", None, "OwnedContainers"),
      ("val numbers = listOf(1L) + listOf(2L)", None, "OwnedContainers"),
      ("val text = listOf(1L).toMutableList()", None, "OwnedContainers"),
      ("val merged = mutableListOf(1L) tmpMergedWith listOf(2L)", None, "OwnedContainers")],
    ),
    # The control for the five `refused-nonlocal-return-*` cases: a `return` that *is* local to the lambda it sits in
    # leaves the suffix answering its receiver, so the write is proven and the factory still gets rewritten. Four
    # spellings of "local" — `return@also`, a nested lambda's own `return@forEach`, a nested `fun`'s bare `return`, and
    # a plain helper whose `forEach` returns out of the helper and not out of the caller — plus the ordinary
    # multi-line block, which is how this remedy is usually written and which `expressionEnd` used to cut off at the
    # closing brace's own line, refusing every one of them for their formatting rather than for their value.
    ("accepted-nonlocal-return-local",
     [("tmp_accepted_nonlocal_return_local.kt",
       "import godot.scripting.Godot\n"
       "import godot.scripting.GodotScript\n"
       "import godot.scripting.RefCounted\n"
       "\n"
       "private fun <T> tmpFillLocal(xs: MutableList<T>, value: T): Int {\n"
       "    xs.forEach { return 0 }\n"
       "    xs.add(value)\n"
       "    return xs.size\n"
       "}\n"
       "\n"
       "class TmpAcceptedNonlocalReturnLocal : GodotScript() {\n"
       "    @Export var pack: List<RefCounted> = listOf()\n"
       "\n"
       "    fun kotlin_labelled_local(): Long {\n"
       "        pack = mutableListOf<RefCounted>().also { if (pack.isEmpty()) return@also }\n"
       "        return pack.size.toLong()\n"
       "    }\n"
       "\n"
       "    fun kotlin_nested_label(): Long {\n"
       "        pack = mutableListOf<RefCounted>().also { xs ->\n"
       "            listOf(1, 2).forEach { if (it == 1) return@forEach }\n"
       "            tmpFillLocal(xs, Godot.instantiateRef(\"Gradient\", this))\n"
       "        }\n"
       "        return pack.size.toLong()\n"
       "    }\n"
       "\n"
       "    fun kotlin_nested_function(): Long {\n"
       "        pack = arrayListOf<RefCounted>().also {\n"
       "            fun counted(): Int { return 1 }\n"
       "            tmpFillLocal(it, Godot.instantiateRef(\"Gradient\", this))\n"
       "            counted()\n"
       "        }\n"
       "        return pack.size.toLong()\n"
       "    }\n"
       "\n"
       "    fun kotlin_helper_local_return(): Long {\n"
       "        val staged = mutableListOf<RefCounted>()\n"
       "        tmpFillLocal(staged, Godot.instantiateRef(\"Gradient\", this))\n"
       "        pack = staged\n"
       "        return pack.size.toLong()\n"
       "    }\n"
       "}\n")],
     "TmpAcceptedNonlocalReturnLocal(4 methods, 1 properties)",
     [("@Export var pack: List<RefCounted> = listOf()",
       "godot.binding.OwnedContainers.listOf()", "= listOf()"),
      ("pack = mutableListOf<RefCounted>().also { if (pack.isEmpty()) return@also }",
       "godot.binding.OwnedContainers.listOf<RefCounted>()", "= mutableListOf<"),
      ("pack = mutableListOf<RefCounted>().also { xs ->",
       "godot.binding.OwnedContainers.listOf<RefCounted>()", "= mutableListOf<"),
      ("pack = arrayListOf<RefCounted>().also {",
       "godot.binding.OwnedContainers.listOf<RefCounted>()", "= arrayListOf<"),
      ("val staged = mutableListOf<RefCounted>()",
       "godot.binding.OwnedContainers.listOf<RefCounted>()", "= mutableListOf<"),
      ("pack = staged", None, "OwnedContainers"),
      ("private fun <T> tmpFillLocal(xs: MutableList<T>, value: T): Int {", None, "OwnedContainers"),
      ("xs.forEach { return 0 }", None, "OwnedContainers"),
      ("listOf(1, 2).forEach { if (it == 1) return@forEach }", None, "OwnedContainers"),
      ("fun counted(): Int { return 1 }", None, "OwnedContainers")],
    ),
]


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
        own_lines = spec[4] if len(spec) > 4 else None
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
            if own_lines is not None:
                found = re.findall(r"(?:" + names + r"):(\d+):", output)
                if len(found) != own_lines:
                    raise RuntimeError(f"generator-{case}: {len(found)} refusal line(s) in its own file(s) "
                                       f"(at {', '.join(found)}), expected exactly {own_lines} — a rule that refuses "
                                       f"ordinary lines beside the one it named is not a narrower rule")
            now = generator_sources_digests()
            if now != kept:
                raise RuntimeError(f"generator-{case}: a refused declaration changed the deployed library or sources")
            evidence[case] = {"file": reported.group(0).split(":")[0], "line": int(reported.group(1)),
                              "phrase": phrase, "exit": code, "own_refusal_lines": own_lines,
                              "files": [p.name for p in paths]}
            print(f"generator-{case}: refused at {reported.group(0).split(':')[0]}:{reported.group(1)}; "
                  f"deployed artifacts unchanged"
                  + (f"; exactly {own_lines} refusal line(s) in its own file(s)" if own_lines is not None else ""))
        finally:
            for path in paths:
                path.unlink()
    # …and the positive controls, on the same generator run, so the list above cannot be satisfied by a scanner that
    # refuses everything.
    for accepted in (CASE_ACCEPTED, CASE_ACCEPTED_CHAIN, CASE_ACCEPTED_DEFAULTS, CASE_ACCEPTED_VARARGS, CASE_ACCEPTED_NULLABLE,
                     CASE_ACCEPTED_ACCESSORS, CASE_ACCEPTED_GLOBAL, CASE_ACCEPTED_RPC, CASE_ACCEPTED_ENGINE_BASE,
                     CASE_ACCEPTED_HIGHLIGHTER, CASE_ACCEPTED_CODE_COMPLETION,
                     CASE_ACCEPTED_ANIMATION_NODE_PARAMETERS,
                     CASE_ACCEPTED_ANIMATION_NODE_CHILDREN,
                     CASE_ACCEPTED_WRAPPED_PARAMS,
                     CASE_ACCEPTED_GENERIC_HELPERS, CASE_ACCEPTED_MATH,
                     CASE_ACCEPTED_INHERITED, CASE_ACCEPTED_BOOLEAN_ROW_MAP_INSPECTOR, CASE_ACCEPTED_STRING_ROW_MAP_INSPECTOR,
                        CASE_ACCEPTED_CHAIN_WINDOWS, CASE_ACCEPTED_IMPLICIT_OPEN, CASE_ACCEPTED_FINAL_OVERRIDE):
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
    # The rewrite's own control, which the table summary cannot express: it reads the compiled copy line by line against
    # the bytes that were written, so "rewrote the qualified spelling and the alias" and "left `ArrayList<String>(4)`
    # alone" are both assertions about a real artifact rather than about an exit code.
    for case, bodies, expected, lines in CASE_REWRITE_POSITIVES:
        paths = [SCRIPT_SOURCES / name for name, _ in bodies]
        for path, (_, text) in zip(paths, bodies):
            path.write_text(CASE_HEADER + text)
        try:
            code, output = run_generator(case)
            if code != 0 or expected not in output:
                raise RuntimeError(f"generator-{case}: exit {code}, expected a table carrying {expected!r}; "
                                   f"see {LOGS / ('generator-' + case + '.log')}")
            for path, (_, text) in zip(paths, bodies):
                compiled = GENERATED_SOURCES / path.name
                if not compiled.exists():
                    raise RuntimeError(f"generator-{case}: {compiled} was not written, so the rewrite cannot be read")
                original = (CASE_HEADER + text).splitlines()
                rewritten = compiled.read_text().splitlines()
                if len(original) != len(rewritten):
                    raise RuntimeError(f"generator-{case}: the compiled copy is {len(rewritten)} lines against the "
                                       f"author's {len(original)}, which breaks every line number the deployed source "
                                       f"and the debugger agree on")
                for marker, must, must_not in lines:
                    hits = [index for index, line in enumerate(original) if marker in line]
                    if len(hits) != 1:
                        raise RuntimeError(f"generator-{case}: {marker!r} identifies {len(hits)} lines of {path.name}, "
                                           f"not exactly one, so it cannot carry an assertion")
                    index = hits[0]
                    line = rewritten[index]
                    if (must is not None and must not in line) or (must_not is not None and must_not in line):
                        raise RuntimeError(f"generator-{case}: {path.name}:{index + 1} compiled to `{line.strip()}`, "
                                           f"which does not carry {must!r}" + (f" and/or carries {must_not!r}"
                                                                              if must_not is not None else ""))
                    evidence[f"rewrite-{path.name}-{index + 1}"] = {"marker": marker, "compiled": line.strip()}
            print(f"generator-{case}: {expected}; {len(lines)} compiled line(s) asserted against the author's bytes")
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


GENERATED_API = BINDING / "build/generated/godotApi"
COVERAGE_REPORT = LOGS / "api-coverage.json"
VIRTUAL_CENSUS = LOGS / "api-virtual-census.json"
ENGINE_SOURCE = Path(os.environ.get("GODOT_KOTLIN_ENGINE_SOURCE", ROOT.parent / "godot")).resolve()
# The split `parity/api_virtual_census.py` computes for the pinned dump. A move here means the engine changed what it
# asks a script to override, so the work list behind matrix 1.x/5.x has to be re-derived — not silently re-pinned.
# Both name counts are derived from the engine tree alone: `triggerableDistinctNames` is every name with a call site,
# `productReachableDistinctNames` is the subset with a call site a product-compiled, unguarded, non-`is_editor_hint()`
# path reaches. Probe-side numbers are deliberately absent — answering another virtual is progress, not a drift to
# refuse. P5-348b moved the last two: reading a `#ifndef` as an `#if` had demoted six call sites that the ordinary
# build compiles in (`SkeletonModifier3D._process_modification`, `TextServerExtension._format_number`/`_parse_number`/
# `_percent_sign`, `XRInterfaceExtension._get_projection_for_view`/`_get_transform_for_view`).
VIRTUAL_CENSUS_BASELINE = {
    "denominator": 1114,
    "buckets": {"bound-not-called": 254, "engine-calls-it": 563, "engine-calls-it-editor-hint-only": 2,
                "engine-calls-it-editor-or-module-only": 295},
    "triggerableDistinctNames": 764,
    "productReachableDistinctNames": 495,
}
# A `#if` clause every default product build satisfies, so code behind it ships everywhere. `DISABLE_DEPRECATED` is
# written only when SCons' `deprecated` flag is off, and that flag defaults to True (`SConstruct:190`, define at
# `SConstruct:608-609`), which is why the six sites above are product call sites. The gate refuses a demotion that
# cites one, so the sense cannot be dropped again without a red run.
DEFAULT_ON_GUARD_CLAUSES = {"!defined(DISABLE_DEPRECATED)"}
DIRECTIVE_RE = re.compile(r"^\s*#\s*(ifdef|ifndef|if|elif|else|endif)\b(.*)$")


def directive_clause(raw):
    """One `#if*` line as the condition it imposes, or `None` when the line is not a conditional directive.

    Written from `parity/api_virtual_census.py`'s `guard_clause` by way of the engine's own spelling rather than by
    importing it: the row records what the census renderer produced, and this says independently what the same line
    means. Two readers agreeing is the check; one reader agreeing with itself is not.
    """
    found = DIRECTIVE_RE.match(raw)
    if found is None or found.group(1) == "endif":
        return None
    kind, condition = found.group(1), " ".join(found.group(2).split())
    if kind == "ifdef":
        return f"defined({condition})"
    if kind == "ifndef":
        return f"!defined({condition})"
    if kind == "else":
        return "(else)"
    if kind == "elif":
        return f"{condition or '1'} (elif)"
    return condition or "1"


def coverage_input_manifest(report):
    """The generator's input digest, rebuilt from the pinned dump by **this file's** reader.

    Two implementations of one rule is the point: `godot-api.gradle.kts` digests its own read of
    `extension_api.json`, and this digests a fresh read of the same file, so a report written against a different
    dump — or a generator that quietly stopped looking at a field the rule names — fails here rather than
    agreeing with itself. The rule is one canonical line per declared member of every class the report lists,
    sorted inside its class, classes in report order; every field that can decide a skip is in the line.
    """
    dump = json.loads((ROOT / report["dump"]).read_text())
    by_name = {entry["name"]: entry for entry in dump["classes"]}
    text = []
    for entry in report["classes"]:
        engine = by_name[entry["name"]]
        lines = []
        for method in engine.get("methods", []):
            if "name" not in method:
                continue
            arguments = ", ".join(
                argument["type"] + " " + argument.get("name", "?")
                + (f" = {argument['default_value']}" if argument.get("default_value") is not None else "")
                for argument in method.get("arguments", []))
            answered = (method.get("return_value") or {}).get("type") or "void"
            flags = [label for label, key in (("const", "is_const"), ("deprecated", "deprecated"),
                                              ("editor", "is_editor"), ("static", "is_static"),
                                              ("vararg", "is_vararg"), ("virtual", "is_virtual")) if method.get(key)]
            lines.append(f"method {entry['name']}.{method['name']}({arguments}): {answered} "
                         f"#{int(method['hash'])}" + (f" [{','.join(flags)}]" if flags else ""))
        for property in engine.get("properties", []):
            if "." in property["name"]:
                # A dotted name is a script-declared member of a registered GDScript class, not a ClassDB
                # property; the generator's reader drops it, so this one has to as well.
                continue
            lines.append(f"property {entry['name']}.{property['name']}: {property['type']} "
                         f"get={property.get('getter') or '-'} set={property.get('setter') or '-'}"
                         + (f" index={int(property['index'])}" if property.get("index") is not None else ""))
        text += [line + "\n" for line in sorted(lines)]
    return hashlib.sha256("".join(text).encode()).hexdigest()


def coverage_generated_manifest(directory=GENERATED_API):
    """The generated half: every emitted `.kt` but the stats file, which carries the digest and cannot be in it."""
    files = sorted(path for path in directory.iterdir() if path.suffix == ".kt" and path.name != "engine-api-stats.kt")
    if not files:
        raise RuntimeError(f"{directory} holds no generated sources, so there is nothing to digest")
    return hashlib.sha256("".join(
        f"{path.name}\t{hashlib.sha256(path.read_bytes()).hexdigest()}\n" for path in files).encode()).hexdigest()


# P5-299 — the properties whose dump declaration disagrees with their own accessor. C# takes the type from
# the accessor (`modules/mono/editor/bindings_generator.cpp:2732`); these 56 are the ones the 4.8-beta2 dump
# (the engine pin when the list was enumerated) lets through, each pinned to the Kotlin type the accessor
# answers. Enumerated one by one, not counted.
# P5-301 appends the 20 whose refusal was ownership rather than type and P5-302 the 4 it left: 80 in total.
# P5-332 advances 12 of the 56 from `List<Any?>` to the element type their accessor's typed array answers;
# `typed_array_member_problems` names all 166 members that batch moved and pins each one's reader.
ACCESSOR_TYPE_GENERATED = {
    ("AnimatedSprite2D", "autoplay"): "var AnimatedSprite2D.autoplay: String",
    ("AnimatedSprite3D", "autoplay"): "var AnimatedSprite3D.autoplay: String",
    ("AudioEffectPitchShift", "oversampling"): "var AudioEffectPitchShift.oversampling: Long",
    ("BoneAttachment3D", "bone_name"): "var BoneAttachment3D.boneName: String",
    ("Camera2D", "custom_viewport"): "var Camera2D.customViewport: Node?",
    ("CanvasLayer", "custom_viewport"): "var CanvasLayer.customViewport: Node?",
    ("CodeEdit", "code_completion_prefixes"): "var CodeEdit.codeCompletionPrefixes: List<String>",
    ("CodeEdit", "delimiter_comments"): "var CodeEdit.delimiterComments: List<String>",
    ("CodeEdit", "delimiter_strings"): "var CodeEdit.delimiterStrings: List<String>",
    ("CodeEdit", "indent_automatic_prefixes"): "var CodeEdit.indentAutomaticPrefixes: List<String>",
    ("CodeEdit", "line_length_guidelines"): "var CodeEdit.lineLengthGuidelines: List<Long>",
    ("Control", "shortcut_context"): "var Control.shortcutContext: Node?",
    ("Control", "theme_type_variation"): "var Control.themeTypeVariation: StringName",
    ("ConvexPolygonShape3D", "points"): "var ConvexPolygonShape3D.points: List<godot.scripting.Vector3>",
    ("GLTFObjectModelProperty", "json_pointers"): "var GLTFObjectModelProperty.jsonPointers: List<List<String>>",
    ("GLTFObjectModelProperty", "node_paths"): "var GLTFObjectModelProperty.nodePaths: List<godot.scripting.NodePath>",
    ("GLTFSkeleton", "unique_names"): "var GLTFSkeleton.uniqueNames: List<String>",
    ("GLTFSkin", "inverse_binds"): "var GLTFSkin.inverseBinds: List<godot.scripting.Transform3D>",
    ("GLTFState", "buffers"): "var GLTFState.buffers: List<List<Long>>",
    ("GLTFState", "unique_animation_names"): "var GLTFState.uniqueAnimationNames: List<String>",
    ("GLTFState", "unique_names"): "var GLTFState.uniqueNames: List<String>",
    ("NavigationMesh", "geometry_source_group_name"): "var NavigationMesh.geometrySourceGroupName: StringName",
    ("NavigationMeshSourceGeometryData2D", "obstruction_outlines"): "var NavigationMeshSourceGeometryData2D.obstructionOutlines: List<List<godot.scripting.Vector2>>",
    ("NavigationMeshSourceGeometryData2D", "traversable_outlines"): "var NavigationMeshSourceGeometryData2D.traversableOutlines: List<List<godot.scripting.Vector2>>",
    ("NavigationMeshSourceGeometryData3D", "vertices"): "var NavigationMeshSourceGeometryData3D.vertices: List<Double>",
    ("NavigationPolygon", "source_geometry_group_name"): "var NavigationPolygon.sourceGeometryGroupName: StringName",
    ("OggPacketSequence", "packet_data"): "var OggPacketSequence.packetData: List<List<Any?>>",
    ("OpenXRCompositionLayer", "layer_viewport"): "var OpenXRCompositionLayer.layerViewport: SubViewport?",
    ("OpenXRMarkerTracker", "bounds_size"): "var OpenXRMarkerTracker.boundsSize: godot.scripting.Vector2",
    ("OpenXRPlaneTracker", "bounds_size"): "var OpenXRPlaneTracker.boundsSize: godot.scripting.Vector2",
    ("PhysicsTestMotionParameters2D", "exclude_objects"): "var PhysicsTestMotionParameters2D.excludeObjects: List<Long>",
    ("PhysicsTestMotionParameters3D", "exclude_objects"): "var PhysicsTestMotionParameters3D.excludeObjects: List<Long>",
    ("RegExMatch", "strings"): "val RegExMatch.strings: List<String>",
    ("RenderSceneBuffersConfiguration", "fsr_sharpness"): "var RenderSceneBuffersConfiguration.fsrSharpness: Double",
    ("RenderSceneBuffersConfiguration", "texture_mipmap_bias"): "var RenderSceneBuffersConfiguration.textureMipmapBias: Double",
    ("SceneTree", "root"): "val SceneTree.root: Window?",
    ("SpringBoneCollision3D", "bone_name"): "var SpringBoneCollision3D.boneName: String",
    ("TouchScreenButton", "action"): "var TouchScreenButton.action: String",
    ("VisualShaderNodeInput", "input_name"): "var VisualShaderNodeInput.inputName: String",
    ("VisualShaderNodeParameter", "parameter_name"): "var VisualShaderNodeParameter.parameterName: String",
    ("VisualShaderNodeParameterRef", "parameter_name"): "var VisualShaderNodeParameterRef.parameterName: String",
    ("VisualShaderNodeVarying", "varying_name"): "var VisualShaderNodeVarying.varyingName: String",
    ("WebSocketPeer", "heartbeat_interval"): "var WebSocketPeer.heartbeatInterval: Double",
    ("Window", "theme_type_variation"): "var Window.themeTypeVariation: StringName",
    ("XRBodyModifier3D", "body_tracker"): "var XRBodyModifier3D.bodyTracker: StringName",
    ("XRCamera3D", "tracker"): "var XRCamera3D.tracker: StringName",
    ("XRFaceModifier3D", "face_tracker"): "var XRFaceModifier3D.faceTracker: StringName",
    ("XRHandModifier3D", "hand_tracker"): "var XRHandModifier3D.handTracker: StringName",
    ("XRNode3D", "pose"): "var XRNode3D.pose: StringName",
    ("XRNode3D", "tracker"): "var XRNode3D.tracker: StringName",
    ("XRPose", "angular_velocity"): "var XRPose.angularVelocity: godot.scripting.Vector3",
    ("XRPose", "linear_velocity"): "var XRPose.linearVelocity: godot.scripting.Vector3",
    ("XRPose", "name"): "var XRPose.name: StringName",
    ("XRPose", "transform"): "var XRPose.transform: godot.scripting.Transform3D",
    ("XRServer", "world_origin"): "var XRServer.worldOrigin: godot.scripting.Transform3D",
    ("XRTracker", "name"): "var XRTracker.name: StringName",
    # P5-301 — the 20 that used to be refused for ownership. The read now takes its lease for the ambient owner
    # (`ScriptOwner`), so each is emitted with the element class its accessor answers and keeps its accessor pair.
    ("GLTFMesh", "instance_materials"): "var GLTFMesh.instanceMaterials: List<Material?>",
    ("GLTFState", "accessors"): "var GLTFState.accessors: List<GLTFAccessor?>",
    ("GLTFState", "animations"): "var GLTFState.animations: List<GLTFAnimation?>",
    ("GLTFState", "buffer_views"): "var GLTFState.bufferViews: List<GLTFBufferView?>",
    ("GLTFState", "cameras"): "var GLTFState.cameras: List<GLTFCamera?>",
    ("GLTFState", "images"): "var GLTFState.images: List<Texture2D?>",
    ("GLTFState", "lights"): "var GLTFState.lights: List<GLTFLight?>",
    ("GLTFState", "materials"): "var GLTFState.materials: List<Material?>",
    ("GLTFState", "meshes"): "var GLTFState.meshes: List<GLTFMesh?>",
    ("GLTFState", "nodes"): "var GLTFState.nodes: List<GLTFNode?>",
    ("GLTFState", "skeletons"): "var GLTFState.skeletons: List<GLTFSkeleton?>",
    ("GLTFState", "skins"): "var GLTFState.skins: List<GLTFSkin?>",
    ("GLTFState", "texture_samplers"): "var GLTFState.textureSamplers: List<GLTFTextureSampler?>",
    ("GLTFState", "textures"): "var GLTFState.textures: List<GLTFTexture?>",
    ("OpenXRActionMap", "action_sets"): "var OpenXRActionMap.actionSets: List<OpenXRActionSet?>",
    ("OpenXRActionMap", "interaction_profiles"): "var OpenXRActionMap.interactionProfiles: List<OpenXRInteractionProfile?>",
    ("OpenXRActionSet", "actions"): "var OpenXRActionSet.actions: List<OpenXRAction?>",
    ("OpenXRIPBinding", "binding_modifiers"): "var OpenXRIPBinding.bindingModifiers: List<OpenXRActionBindingModifier?>",
    ("OpenXRInteractionProfile", "binding_modifiers"): "var OpenXRInteractionProfile.bindingModifiers: List<OpenXRIPBindingModifier?>",
    ("OpenXRInteractionProfile", "bindings"): "var OpenXRInteractionProfile.bindings: List<OpenXRIPBinding?>",
    # P5-302 — the four P5-301 left refused. Two `Callable` reads copy the callable into a hold for the ambient
    # owner (`heldCallable`); two read-only `Object` reads decide the class while the Variant is alive (`ownedObject`,
    # a physics body is a node answered id-only). `callable_object_property_problems` pins each channel in the bytes.
    ("MultiplayerSpawner", "spawn_function"): "var MultiplayerSpawner.spawnFunction: godot.scripting.Callable?",
    ("PhysicsIntersectRayResult2D", "collider"): "val PhysicsIntersectRayResult2D.collider: godot.scripting.GodotObject?",
    ("PhysicsIntersectRayResult3D", "collider"): "val PhysicsIntersectRayResult3D.collider: godot.scripting.GodotObject?",
    ("SceneMultiplayer", "auth_callback"): "var SceneMultiplayer.authCallback: godot.scripting.Callable?",
}

# P5-302 closed the last four ownership refusals (two Callable, two read-only Object), so this table is empty.
# `callable_object_property_problems` pins the four as generated with their read channel. The six properties still
# skipped are hand-written wrapper members ("already on the hand-written wrapper"), a different reason, not ownership.
ACCESSOR_TYPE_REFUSED = {}


def _accessor_member(report, cls, prop, kind="property"):
    """The one member dict the accessor-type negatives mutate, found by name rather than by position."""
    for entry in report["classes"]:
        if entry["name"] != cls:
            continue
        for member in entry["members"]:
            if member["kind"] == kind and member["name"] == prop:
                return member
    raise RuntimeError(f"verify-coverage/accessor-type: {cls}.{prop} ({kind}) is not in the report, "
                       f"so the negative has nothing to mutate")


def _accessor_method(report, cls, method):
    return _accessor_member(report, cls, method, kind="method")


def accessor_type_problems(report):
    """P5-299 — every accessor-type decision named one by one, and the accessor pair each one must keep.

    The generator takes a property's type from its accessor. This re-reads the pinned dump to find the accessor
    names by its own walk of `inherits`, so a property that swallowed its own getter or setter fails here instead
    of agreeing with the generator that swallowed it.
    """
    problems = []
    listed = {(entry["name"], member["kind"], member["name"]): member
              for entry in report["classes"] for member in entry["members"]}
    dump = json.loads((ROOT / report["dump"]).read_text())
    classes = {entry["name"]: entry for entry in dump["classes"]}

    def owner_of(cls, name):
        while cls:
            engine = classes.get(cls)
            if engine is None:
                return None
            if any(method.get("name") == name for method in engine.get("methods", [])):
                return cls
            cls = engine.get("inherits")
        return None

    for (cls, prop), spelling in sorted(ACCESSOR_TYPE_GENERATED.items()):
        member = listed.get((cls, "property", prop))
        if member is None:
            problems.append(f"{cls}.{prop}: the report does not list it")
            continue
        if member["status"] != "generated":
            problems.append(f"{cls}.{prop}: {member['status']} ({member['reason']}), expected the accessor's type")
        elif member["kotlin"] != spelling:
            problems.append(f"{cls}.{prop}: declared {member['kotlin']!r}, expected {spelling!r}")
        declared = next(p for p in classes[cls].get("properties", []) if p["name"] == prop)
        for accessor in (declared.get("getter"), declared.get("setter")):
            if not accessor:
                continue
            owner = owner_of(cls, accessor)
            method = listed.get((owner, "method", accessor)) if owner else None
            if method is None:
                problems.append(f"{cls}.{accessor}: the accessor of {prop} is not listed as a generated method")
            elif method["status"] != "generated":
                problems.append(f"{cls}.{accessor}: {method['status']} — an accessor-type property keeps its pair")
    for (cls, prop), reason in sorted(ACCESSOR_TYPE_REFUSED.items()):
        member = listed.get((cls, "property", prop))
        if member is None:
            problems.append(f"{cls}.{prop}: the report does not list it")
        elif member["status"] != "skipped" or member["reason"] != reason:
            problems.append(f"{cls}.{prop}: {member['status']} ({member['reason']}), expected the ownership refusal")
    # P5-299 emptied the incompatible-signature bucket: 54 of the 56 additions came out of it, and none of the
    # 4162 two-accessor pairs in the pinned dump disagrees on type. Any refusal left in that bucket is the
    # regression the accessor-type rule exists to prevent, so it is counted here rather than trusted to the totals.
    for entry in report["classes"]:
        for member in entry["members"]:
            if (member["kind"] == "property" and member["status"] == "skipped"
                    and "incompatible signature" in (member["reason"] or "")):
                problems.append(f"{entry['name']}.{member['name']}: {member['reason']} — "
                                f"the accessor's type is the property's type")
    return problems


# P5-300 — the report the accessors came back from. Archived from the P5-299 build before the suppression was
# removed, so the 6856 accessors below are enumerated from a real build rather than sampled or re-derived.
ACCESSOR_METHOD_BASELINE = ROOT / "logs/qoder-parity/p5300-coverage-before.json"
ACCESSOR_METHOD_WRAPPERS = {"Object": "GodotObject", "RefCounted": "RefCounted", "Node": "Node", "Node2D": "Node2D"}

# beta3 renamed the Line3D class to LineBase3D (godotengine/godot c51ff06e8), and Trail3D's three enum-typed
# properties changed namespace with it: `Line3D.X` → `LineBase3D.X`. Everything else about the members — status,
# reason, dump signature, accessors — is unchanged. The freeze below only lets a member through when the baseline
# carries the old spelling AND the report carries the new one, so an unrelated property edit still trips and a
# rename that widened does too; `beta3_renamed_member_problems` separately pins the moved set to exactly these
# three, so a named one that reverted (silently equal to the baseline again) is caught there.
BETA3_RENAMED_PROPERTY_SPELLINGS = {
    ("Trail3D", "property", "material_mode"): ("var Trail3D.materialMode: Line3D.MaterialMode",
                                   "var Trail3D.materialMode: LineBase3D.MaterialMode"),
    ("Trail3D", "property", "mesh_alignment"): ("var Trail3D.meshAlignment: Line3D.MeshAlignment",
                                    "var Trail3D.meshAlignment: LineBase3D.MeshAlignment"),
    ("Trail3D", "property", "tiling_mode"): ("var Trail3D.tilingMode: Line3D.TilingMode",
                                 "var Trail3D.tilingMode: LineBase3D.TilingMode"),
}

# The same rename also re-spells the six Trail3D accessors, and replace_by lost its third parameter
# (godotengine/godot c51ff06e8). Against the P5-332 before-report these ten movers change declaration too,
# but they belong to the beta3 handover, not to P5-332: `typed_array_member_problems` exempts one only
# while it currently declares this pinned spelling, so an unrelated edit still trips that freeze and a
# mover that reverted does too.
BETA3_RENAMED_MEMBER_SPELLINGS = {key: pair[1] for key, pair in BETA3_RENAMED_PROPERTY_SPELLINGS.items()}
BETA3_RENAMED_MEMBER_SPELLINGS.update({
    ("Trail3D", "method", "get_material_mode"): "fun Trail3D.getMaterialMode(): LineBase3D.MaterialMode",
    ("Trail3D", "method", "get_mesh_alignment"): "fun Trail3D.getMeshAlignment(): LineBase3D.MeshAlignment",
    ("Trail3D", "method", "get_tiling_mode"): "fun Trail3D.getTilingMode(): LineBase3D.TilingMode",
    ("Trail3D", "method", "set_material_mode"): "fun Trail3D.setMaterialMode(materialMode: LineBase3D.MaterialMode)",
    ("Trail3D", "method", "set_mesh_alignment"): "fun Trail3D.setMeshAlignment(alignment: LineBase3D.MeshAlignment)",
    ("Trail3D", "method", "set_tiling_mode"): "fun Trail3D.setTilingMode(tilingMode: LineBase3D.TilingMode)",
    ("Node", "method", "replace_by"): "fun Node.replaceBy(node: Node, keepGroups: Boolean = false)",
})


def beta3_renamed_property_moved(report):
    """The properties whose declaration changed since the P5-300 baseline, with status, reason and dump signature held."""
    baseline = json.loads(ACCESSOR_METHOD_BASELINE.read_text())
    was = {(entry["name"], member["kind"], member["name"]): member
           for entry in baseline["classes"] for member in entry["members"]}
    now = {(entry["name"], member["kind"], member["name"]): member
           for entry in report["classes"] for member in entry["members"]}
    return {key for key in was.keys() & now.keys()
            if key[1] == "property"
            and was[key]["kotlin"] != now[key]["kotlin"]
            and (was[key]["status"], was[key]["reason"], was[key]["signature"])
            == (now[key]["status"], now[key]["reason"], now[key]["signature"])}


def beta3_renamed_member_problems(report):
    """beta3 — ten pinned member spellings (Line3D → LineBase3D, replace_by minus keepOwnedChildren), and the
    rename moves exactly the named three Trail3D properties."""
    problems = []
    moved = beta3_renamed_property_moved(report)
    listed = {(entry["name"], member["kind"], member["name"]): member
              for entry in report["classes"] for member in entry["members"]}
    # The P5-332 typed-array handover names its own 31 property movers (asserted by typed_array_member_problems);
    # they are kotlin-only changes against the P5-300 baseline too, so they belong to that gate, not this one.
    # Same condition as the freeze's typed_moved, so a named one that stopped declaring the pinned P5-332 spelling
    # stays visible here instead of being silently attributed to that gate.
    typed_moved = {key for key in typed_array_member_moved(report) & set(TYPED_ARRAY_MEMBER_SPELLINGS)
                   if listed.get(key, {}).get("kotlin") == TYPED_ARRAY_MEMBER_SPELLINGS[key][0]}
    moved -= typed_moved
    named = set(BETA3_RENAMED_PROPERTY_SPELLINGS)
    if len(moved) != len(BETA3_RENAMED_PROPERTY_SPELLINGS):
        problems.append(f"{len(moved)} properties changed declaration, "
                        f"expected {len(BETA3_RENAMED_PROPERTY_SPELLINGS)}")
    for key in sorted(moved - named):
        problems.append(f"{key[0]}.{key[2]}: changed declaration but the beta3 rename does not name it")
    for key in sorted(named - moved):
        problems.append(f"{key[0]}.{key[2]}: the beta3 rename names it but its declaration did not change")
    for key, new_spelling in sorted(BETA3_RENAMED_MEMBER_SPELLINGS.items()):
        member = listed.get(key)
        if member is None:
            problems.append(f"{key[0]}.{key[2]}: the report no longer lists the beta3 renamed member")
        elif member["kotlin"] != new_spelling:
            problems.append(f"{key[0]}.{key[2]}: declared {member['kotlin']!r}, "
                            f"expected the pinned beta3 spelling {new_spelling!r}")
    return problems


def _camel_case(snake):
    parts = [part for part in snake.split("_") if part]
    if not parts:
        return snake
    return parts[0].lower() + "".join(part[0].upper() + part[1:] for part in parts[1:])


def accessor_method_problems(report):
    """P5-300 — every accessor a property used to swallow is emitted again, and nothing else moved.

    C# keeps both spellings. `modules/mono/editor/bindings_generator.cpp:4170-4176` marks a same-class accessor
    `is_hidden`, and `:3077-3082` turns that into `[EditorBrowsable(EditorBrowsableState.Never)]` on a method that
    is still emitted `public` — hiding is an IntelliSense hint, not a removal. Kotlin has no equivalent attribute,
    so the parity spelling is a public function beside the property.

    The baseline is the archived P5-299 report. Each of its 6856 `coveredByProperty` methods is named here and
    required back as `generated` with the receiver and camelCase name the generator's own rule produces; the
    generated and skipped method sets are required to be otherwise unchanged, and so is every property outside
    the P5-301 ownership handover that `refcounted_property_problems` names and asserts instead.
    """
    problems = []
    baseline = json.loads(ACCESSOR_METHOD_BASELINE.read_text())
    listed = {(entry["name"], member["kind"], member["name"]): member
              for entry in report["classes"] for member in entry["members"]}
    was = {(entry["name"], member["kind"], member["name"]): member
           for entry in baseline["classes"] for member in entry["members"]}

    swallowed = sorted(key for key, member in was.items()
                       if key[1] == "method" and member["status"] == "coveredByProperty")
    for cls, _, name in swallowed:
        member = listed.get((cls, "method", name))
        receiver = ACCESSOR_METHOD_WRAPPERS.get(cls, cls)
        spelling = f"fun {receiver}.{_camel_case(name)}("
        if member is None:
            problems.append(f"{cls}.{name}: the report no longer lists the accessor at all")
        elif member["status"] != "generated":
            problems.append(f"{cls}.{name}: {member['status']} ({member['reason']}), expected both spellings")
        elif not (member["kotlin"] or "").startswith(spelling):
            problems.append(f"{cls}.{name}: declared {member['kotlin']!r}, expected it to start {spelling!r}")

    for key, member in sorted(listed.items()):
        if member["status"] == "coveredByProperty":
            problems.append(f"{key[0]}.{key[2]}: still coveredByProperty — C# emits the accessor as well")

    for status in ("generated", "skipped"):
        before = {key for key, member in was.items() if key[1] == "method" and member["status"] == status}
        if status == "generated":
            before |= set(swallowed)
        after = {key for key, member in listed.items() if key[1] == "method" and member["status"] == status}
        for key in sorted(before - after):
            problems.append(f"{key[0]}.{key[2]}: was a {status} method, is not one now")
        for key in sorted(after - before):
            problems.append(f"{key[0]}.{key[2]}: is a {status} method now, was not one before")
    for key, member in sorted(was.items()):
        if key[1] != "method" or member["status"] != "skipped":
            continue
        now = listed.get(key)
        if now is not None and now["status"] == "skipped" and now["reason"] != member["reason"]:
            problems.append(f"{key[0]}.{key[2]}: skip reason changed from {member['reason']!r} to {now['reason']!r}")

    # P5-301 moved the 372 properties the baseline refused for reference counted ownership; P5-302 moved the four
    # it left refused (two Callable, two read-only Object). Both exemptions are enumerated from their archived
    # baselines by refusal reason, and `refcounted_property_problems` / `callable_object_property_problems` assert
    # each one's new spelling, element type and owner read — a named handover between layers, not a hole in the pin.
    unlocked = set(refcounted_property_unlocked()) | set(callable_object_property_unlocked())
    # P5-332 changed the element declaration of 31 already-generated properties (and 135 methods). No status moves,
    # so the totals below are untouched and this exemption is deliberately separate from `unlocked`. It is keyed to
    # the pin, not to "anything that moved": a member is exempt only when P5-332 names it AND it currently declares
    # the pinned spelling, so an unrelated property edit still trips this freeze and a named one that reverted does
    # too. `typed_array_member_problems` separately asserts the moved set is exactly the named 166.
    typed_moved = {key for key in typed_array_member_moved(report) & set(TYPED_ARRAY_MEMBER_SPELLINGS)
                   if listed.get(key, {}).get("kotlin") == TYPED_ARRAY_MEMBER_SPELLINGS[key][0]}
    for key, member in sorted(was.items()):
        if key[1] != "property":
            continue
        now = listed.get(key)
        if now is None:
            problems.append(f"{key[0]}.{key[2]}: the property is no longer listed")
        elif (key[0], key[2]) in unlocked or key in typed_moved:
            continue
        elif BETA3_RENAMED_PROPERTY_SPELLINGS.get(key) == (member["kotlin"], now["kotlin"]):
            continue
        elif (now["status"], now["reason"], now["kotlin"], now["signature"]) != (
                member["status"], member["reason"], member["kotlin"], member["signature"]):
            problems.append(f"{key[0]}.{key[2]}: the property moved — P5-300 emits methods only")
    for key in sorted(set(listed) - set(was)):
        if key[1] == "property":
            problems.append(f"{key[0]}.{key[2]}: a property appeared that the baseline did not have")

    totals = report["totals"]
    expected = dict(baseline["totals"])
    expected["methodsGenerated"] = expected["methodsGenerated"] + len(swallowed)
    expected["methodsCoveredByProperty"] = 0
    expected["propertiesGenerated"] = expected["propertiesGenerated"] + len(unlocked)
    expected["propertiesSkipped"] = expected["propertiesSkipped"] - len(unlocked)
    for field, want in sorted(expected.items()):
        if totals.get(field) != want:
            problems.append(f"totals.{field} is {totals.get(field)}, expected {want}")
    return problems


# P5-301 — the two refusal reasons the ambient owner closed. Both name a reference counted type. The `Object`
# refusal is deliberately not among them: its class is unknown until the answer is read, so it stays with the
# accessor (P5-302).
REFCOUNTED_PROPERTY_REASONS = (
    "is reference counted: the Variant path keeps no reference",
    "reference counted elements, read through the accessor with an owner",
)
REFCOUNTED_PROPERTY_TOTAL = 372
# 350 scalar refusals less the 6 OpenXR properties the engine registers as `Variant::ARRAY` with a resource hint
# (`openxr_action_map.cpp:40`), plus 22 array refusals and those same 6: 344 single objects and 28 lists.
REFCOUNTED_PROPERTY_READS = {"ownedRef": 344, "ownedRefList": 28}


def refcounted_property_unlocked():
    """The properties the pre-change report refused for ownership, enumerated from that report by reason.

    The denominator is fixed by the archived baseline before the report under test is read, so this layer cannot
    agree with a generator that quietly dropped one of them.
    """
    baseline = json.loads(ACCESSOR_METHOD_BASELINE.read_text())
    unlocked = {}
    for entry in baseline["classes"]:
        for member in entry["members"]:
            if member["kind"] != "property" or member["status"] != "skipped":
                continue
            reason = member["reason"] or ""
            if any(part in reason for part in REFCOUNTED_PROPERTY_REASONS):
                unlocked[(entry["name"], member["name"])] = reason
    return unlocked


def refcounted_property_problems(report):
    """P5-301 — every reference counted property takes its read lease for the ambient owner, named one by one.

    A property read is a return value: the getter's Variant is the only reference the engine hands this side. An
    accessor spells the owner as a parameter; property syntax cannot, so `ScriptOwner` carries it into the read.
    Each of the 372 the baseline refused must be generated with the element class the dump's own getter answers,
    and the emitted bytes must show the lease taken for `ScriptOwner.require()` rather than a bare Variant read.
    """
    problems = []
    unlocked = refcounted_property_unlocked()
    if len(unlocked) != REFCOUNTED_PROPERTY_TOTAL:
        problems.append(f"the baseline names {len(unlocked)} reference counted refusals, "
                        f"expected {REFCOUNTED_PROPERTY_TOTAL}")
    listed = {(entry["name"], member["kind"], member["name"]): member
              for entry in report["classes"] for member in entry["members"]}
    wrappers = {entry["name"]: entry["wrapperKind"] for entry in report["classes"]}
    dump = json.loads((ROOT / report["dump"]).read_text())
    classes = {entry["name"]: entry for entry in dump["classes"]}

    def getter_answer(cls, prop):
        declared = next(p for p in classes[cls].get("properties", []) if p["name"] == prop)
        name = declared.get("getter")
        while cls and name:
            engine = classes.get(cls)
            if engine is None:
                return None
            for method in engine.get("methods", []):
                if method.get("name") == name:
                    return (method.get("return_value") or {}).get("type")
            cls = engine.get("inherits")
        return None

    reads = dict.fromkeys(REFCOUNTED_PROPERTY_READS, 0)
    for (cls, prop), reason in sorted(unlocked.items()):
        member = listed.get((cls, "property", prop))
        if member is None:
            problems.append(f"{cls}.{prop}: the report no longer lists the unlocked property")
            continue
        if member["status"] != "generated":
            problems.append(f"{cls}.{prop}: {member['status']} ({member['reason']}), expected the owner read")
            continue
        # The element class is the one the baseline's refusal named; whether the answer is one object or a list
        # of them comes from the pinned dump's getter, not from the generator under test.
        element = reason.split(" ", 2)[1].rstrip(":").split(":")[-1]
        answer = getter_answer(cls, prop)
        container = answer == "Array" or (answer or "").startswith("typedarray::")
        want = f"List<{element}?>" if container else f"{element}?"
        if not (member["kotlin"] or "").endswith(": " + want):
            problems.append(f"{cls}.{prop}: declared {member['kotlin']!r}, expected the owner read to answer {want}")
        declaration = member["kotlin"]
        if wrappers[cls] == "class":
            head, rest = declaration.split(" ", 1)
            declaration = head + " " + rest.split(".", 1)[1]
        lines = (GENERATED_API / f"engine-{cls.lower()}.kt").read_text().splitlines()
        start = next((i for i, line in enumerate(lines) if line.strip().startswith(declaration)), None)
        if start is None:
            problems.append(f"{cls}.{prop}: engine-{cls.lower()}.kt does not contain `{declaration}`")
            continue
        getter = next((line for line in lines[start + 1:start + 4] if line.strip().startswith("get()")), None)
        if getter is None:
            problems.append(f"{cls}.{prop}: the emitted property has no `get()` to take a lease in")
            continue
        if "godot.binding.ScriptOwner.require()" not in getter:
            problems.append(f"{cls}.{prop}: the read takes no lease for the ambient owner — {getter.strip()}")
        call = re.search(r"EngineCall\.(\w+)\(", getter)
        name = call.group(1) if call else None
        if name not in reads:
            problems.append(f"{cls}.{prop}: the read calls {name!r}, expected ownedRef or ownedRefList")
        else:
            reads[name] += 1
    for name, want in sorted(REFCOUNTED_PROPERTY_READS.items()):
        if reads[name] != want:
            problems.append(f"{reads[name]} properties read through {name}, expected {want}")
    for entry in report["classes"]:
        for member in entry["members"]:
            if (member["kind"] == "property" and member["status"] == "skipped"
                    and any(part in (member["reason"] or "") for part in REFCOUNTED_PROPERTY_REASONS)):
                problems.append(f"{entry['name']}.{member['name']}: still refused for ownership — "
                                f"the ambient owner reads it")
    baseline_totals = json.loads(ACCESSOR_METHOD_BASELINE.read_text())["totals"]
    # The grand total carries both proven unlocks: P5-301's 372 reference counted reads and P5-302's four
    # callable/object reads. Each is enumerated from its own archived baseline, so the sum cannot drift silently.
    unlock_total = REFCOUNTED_PROPERTY_TOTAL + len(callable_object_property_unlocked())
    for field, delta in (("propertiesGenerated", unlock_total),
                         ("propertiesSkipped", -unlock_total)):
        want = baseline_totals[field] + delta
        if report["totals"].get(field) != want:
            problems.append(f"totals.{field} is {report['totals'].get(field)}, expected {want} after the owner read")
    return problems


# P5-302 — the four properties P5-301 left refused: two `Callable` (the read copies the callable into a hold for
# the ambient owner) and two read-only `Object` whose class is unknown until the answer is read (a physics body is
# a node, answered id-only; a resource takes a ticket). Both channels already existed on the accessor side; P5-302
# routes property syntax through them. The denominator is enumerated from the P5-301 after-report by refusal reason,
# so this layer cannot agree with a generator that quietly dropped one of them.
CALLABLE_OBJECT_BASELINE = ROOT / "logs/qoder-parity/p5301-coverage-after.json"
CALLABLE_OBJECT_PROPERTY_REASONS = (
    "type Callable",
    "type Object: the class is unknown, read through the accessor with an owner",
)
CALLABLE_OBJECT_PROPERTY_TOTAL = 4
CALLABLE_OBJECT_PROPERTY_READS = {"heldCallable": 2, "ownedObject": 2}
CALLABLE_OBJECT_PROPERTY_SPELLINGS = {
    ("MultiplayerSpawner", "spawn_function"): "var MultiplayerSpawner.spawnFunction: godot.scripting.Callable?",
    ("SceneMultiplayer", "auth_callback"): "var SceneMultiplayer.authCallback: godot.scripting.Callable?",
    ("PhysicsIntersectRayResult2D", "collider"): "val PhysicsIntersectRayResult2D.collider: godot.scripting.GodotObject?",
    ("PhysicsIntersectRayResult3D", "collider"): "val PhysicsIntersectRayResult3D.collider: godot.scripting.GodotObject?",
}
# The channel each read must take, pinned by what the answer is: a Callable is copied into a hold, an Object is
# decided while the Variant is alive. A reference counted `ownedRef` here would be the wrong handover.
CALLABLE_OBJECT_PROPERTY_CHANNEL = {
    ("MultiplayerSpawner", "spawn_function"): "heldCallable",
    ("SceneMultiplayer", "auth_callback"): "heldCallable",
    ("PhysicsIntersectRayResult2D", "collider"): "ownedObject",
    ("PhysicsIntersectRayResult3D", "collider"): "ownedObject",
}


def callable_object_property_unlocked():
    """The four callable/object properties the P5-301 after-report refused, enumerated from it by reason."""
    baseline = json.loads(CALLABLE_OBJECT_BASELINE.read_text())
    unlocked = {}
    for entry in baseline["classes"]:
        for member in entry["members"]:
            if member["kind"] != "property" or member["status"] != "skipped":
                continue
            if (member["reason"] or "") in CALLABLE_OBJECT_PROPERTY_REASONS:
                unlocked[(entry["name"], member["name"])] = member["reason"]
    return unlocked


def callable_object_property_problems(report):
    """P5-302 — each callable/object property takes its read for the ambient owner through its own channel.

    The report pins the spelling; the emitted bytes pin the channel. A Callable read must copy into a hold
    (`heldCallable`), an Object read must decide the class while the Variant is alive (`ownedObject`), and both
    must name `ScriptOwner.require()` rather than a bare Variant read or a reference counted `ownedRef` lease.
    """
    problems = []
    unlocked = callable_object_property_unlocked()
    if len(unlocked) != CALLABLE_OBJECT_PROPERTY_TOTAL:
        problems.append(f"the baseline names {len(unlocked)} callable/object refusals, "
                        f"expected {CALLABLE_OBJECT_PROPERTY_TOTAL}")
    if set(unlocked) != set(CALLABLE_OBJECT_PROPERTY_SPELLINGS):
        problems.append(f"the unlocked callable/object set {sorted(unlocked)} does not match the pinned "
                        f"spellings {sorted(CALLABLE_OBJECT_PROPERTY_SPELLINGS)}")
    listed = {(entry["name"], member["kind"], member["name"]): member
              for entry in report["classes"] for member in entry["members"]}
    wrappers = {entry["name"]: entry["wrapperKind"] for entry in report["classes"]}
    reads = dict.fromkeys(CALLABLE_OBJECT_PROPERTY_READS, 0)
    for (cls, prop), spelling in sorted(CALLABLE_OBJECT_PROPERTY_SPELLINGS.items()):
        member = listed.get((cls, "property", prop))
        if member is None:
            problems.append(f"{cls}.{prop}: the report no longer lists the unlocked property")
            continue
        if member["status"] != "generated":
            problems.append(f"{cls}.{prop}: {member['status']} ({member['reason']}), expected the owner read")
            continue
        if member["kotlin"] != spelling:
            problems.append(f"{cls}.{prop}: declared {member['kotlin']!r}, expected {spelling!r}")
        declaration = spelling
        if wrappers[cls] == "class":
            head, rest = declaration.split(" ", 1)
            declaration = head + " " + rest.split(".", 1)[1]
        lines = (GENERATED_API / f"engine-{cls.lower()}.kt").read_text().splitlines()
        start = next((i for i, line in enumerate(lines) if line.strip().startswith(declaration)), None)
        if start is None:
            problems.append(f"{cls}.{prop}: engine-{cls.lower()}.kt does not contain `{declaration}`")
            continue
        getter = next((line for line in lines[start + 1:start + 4] if line.strip().startswith("get()")), None)
        if getter is None:
            problems.append(f"{cls}.{prop}: the emitted property has no `get()` to take a lease in")
            continue
        if "godot.binding.ScriptOwner.require()" not in getter:
            problems.append(f"{cls}.{prop}: the read takes no lease for the ambient owner — {getter.strip()}")
        channel = CALLABLE_OBJECT_PROPERTY_CHANNEL[(cls, prop)]
        call = re.search(r"EngineCall\.(\w+)\(", getter)
        name = call.group(1) if call else None
        if name != channel:
            problems.append(f"{cls}.{prop}: the read calls {name!r}, expected {channel}")
        elif name in reads:
            reads[name] += 1
    for name, want in sorted(CALLABLE_OBJECT_PROPERTY_READS.items()):
        if reads[name] != want:
            problems.append(f"{reads[name]} properties read through {name}, expected {want}")
    for entry in report["classes"]:
        for member in entry["members"]:
            if (member["kind"] == "property" and member["status"] == "skipped"
                    and (member["reason"] or "") in CALLABLE_OBJECT_PROPERTY_REASONS):
                problems.append(f"{entry['name']}.{member['name']}: still refused — the ambient owner reads it")
    return problems


# P5-332 — the typed-array answers that now declare their element. C# emits `Godot.Collections.Array<T>` for every
# `typedarray::T` the dump declares (`modules/mono/editor/bindings_generator.cpp:5012-5020`, appended to the property
# type at `:2785`); this binding erased 166 of them to `List<Any?>`, so every caller had to cast each element by hand.
# The moved set is enumerated from the archived before-report by comparing declarations, not sampled: a 167th member
# cannot move unnoticed and a named one cannot quietly revert. Each entry pins the new spelling read out of the
# after-report and the reader read out of the emitted bytes — a declaration the read does not check is the failure
# this catches, and the three reader counts are the element census (149 value, 14 packed row, 3 untyped row).
#
# Only the element kinds the read path can actually produce are declared. A `StringName` answers text
# (GodotContainers.kt:987-988), an object answers the base `GodotObject` (:995-997) and a `Variant` answers `Any?`,
# so those keep the erased spelling. They are a later batch, not part of this 166.
TYPED_ARRAY_BASELINE = ROOT / "logs/qoder-parity/p5332-coverage-before.json"
TYPED_ARRAY_MEMBER_TOTAL = 166
TYPED_ARRAY_PROPERTY_TOTAL = 31
TYPED_ARRAY_READS = {"typedArray": 149, "typedArrayRows": 14, "typedArrayAnyRows": 3}
TYPED_ARRAY_MEMBER_SPELLINGS = {
    ("AStarGrid2D", "method", "get_id_path"): ("fun AStarGrid2D.getIdPath(fromId: godot.scripting.Vector2i, toId: godot.scripting.Vector2i, allowPartialPath: Boolean = false): List<godot.scripting.Vector2i>", "typedArray"),
    ("AStarGrid2D", "method", "get_point_data_in_region"): ("fun AStarGrid2D.getPointDataInRegion(region: godot.scripting.Rect2i): List<Map<String, Any?>>", "typedArray"),
    ("BitMap", "method", "opaque_to_polygons"): ("fun BitMap.opaqueToPolygons(rect: godot.scripting.Rect2i, epsilon: Double = 2.0): List<List<godot.scripting.Vector2>>", "typedArrayRows"),
    ("Camera3D", "method", "get_frustum"): ("fun Camera3D.getFrustum(): List<godot.scripting.Plane>", "typedArray"),
    ("ClassDB", "method", "class_get_method_list"): ("fun ClassDB.classGetMethodList(arg0: StringName, noInheritance: Boolean = false): List<Map<String, Any?>>", "typedArray"),
    ("ClassDB", "method", "class_get_property_list"): ("fun ClassDB.classGetPropertyList(arg0: StringName, noInheritance: Boolean = false): List<Map<String, Any?>>", "typedArray"),
    ("ClassDB", "method", "class_get_signal_list"): ("fun ClassDB.classGetSignalList(arg0: StringName, noInheritance: Boolean = false): List<Map<String, Any?>>", "typedArray"),
    ("CodeEdit", "method", "get_auto_indent_prefixes"): ("fun CodeEdit.getAutoIndentPrefixes(): List<String>", "typedArray"),
    ("CodeEdit", "method", "get_code_completion_options"): ("fun CodeEdit.getCodeCompletionOptions(): List<Map<String, Any?>>", "typedArray"),
    ("CodeEdit", "method", "get_code_completion_prefixes"): ("fun CodeEdit.getCodeCompletionPrefixes(): List<String>", "typedArray"),
    ("CodeEdit", "method", "get_comment_delimiters"): ("fun CodeEdit.getCommentDelimiters(): List<String>", "typedArray"),
    ("CodeEdit", "method", "get_folded_lines"): ("fun CodeEdit.getFoldedLines(): List<Long>", "typedArray"),
    ("CodeEdit", "method", "get_line_length_guidelines"): ("fun CodeEdit.getLineLengthGuidelines(): List<Long>", "typedArray"),
    ("CodeEdit", "method", "get_string_delimiters"): ("fun CodeEdit.getStringDelimiters(): List<String>", "typedArray"),
    ("CodeEdit", "property", "code_completion_prefixes"): ("var CodeEdit.codeCompletionPrefixes: List<String>", "typedArray"),
    ("CodeEdit", "property", "delimiter_comments"): ("var CodeEdit.delimiterComments: List<String>", "typedArray"),
    ("CodeEdit", "property", "delimiter_strings"): ("var CodeEdit.delimiterStrings: List<String>", "typedArray"),
    ("CodeEdit", "property", "indent_automatic_prefixes"): ("var CodeEdit.indentAutomaticPrefixes: List<String>", "typedArray"),
    ("CodeEdit", "property", "line_length_guidelines"): ("var CodeEdit.lineLengthGuidelines: List<Long>", "typedArray"),
    ("Control", "method", "get_accessibility_controls_nodes"): ("fun Control.getAccessibilityControlsNodes(): List<godot.scripting.NodePath>", "typedArray"),
    ("Control", "method", "get_accessibility_described_by_nodes"): ("fun Control.getAccessibilityDescribedByNodes(): List<godot.scripting.NodePath>", "typedArray"),
    ("Control", "method", "get_accessibility_flow_to_nodes"): ("fun Control.getAccessibilityFlowToNodes(): List<godot.scripting.NodePath>", "typedArray"),
    ("Control", "method", "get_accessibility_labeled_by_nodes"): ("fun Control.getAccessibilityLabeledByNodes(): List<godot.scripting.NodePath>", "typedArray"),
    ("Control", "property", "accessibility_controls_nodes"): ("var Control.accessibilityControlsNodes: List<godot.scripting.NodePath>", "typedArray"),
    ("Control", "property", "accessibility_described_by_nodes"): ("var Control.accessibilityDescribedByNodes: List<godot.scripting.NodePath>", "typedArray"),
    ("Control", "property", "accessibility_flow_to_nodes"): ("var Control.accessibilityFlowToNodes: List<godot.scripting.NodePath>", "typedArray"),
    ("Control", "property", "accessibility_labeled_by_nodes"): ("var Control.accessibilityLabeledByNodes: List<godot.scripting.NodePath>", "typedArray"),
    ("DisplayServer", "method", "get_display_cutouts"): ("fun DisplayServer.getDisplayCutouts(screen: Long = -1L): List<godot.scripting.Rect2>", "typedArray"),
    ("DisplayServer", "method", "tts_get_voices"): ("fun DisplayServer.ttsGetVoices(): List<Map<String, Any?>>", "typedArray"),
    ("Engine", "method", "get_copyright_info"): ("fun Engine.getCopyrightInfo(): List<Map<String, Any?>>", "typedArray"),
    ("Font", "method", "get_rids"): ("fun Font.getRids(): List<godot.scripting.RID>", "typedArray"),
    ("FontFile", "method", "get_kerning_list"): ("fun FontFile.getKerningList(cacheIndex: Long, size: Long): List<godot.scripting.Vector2i>", "typedArray"),
    ("FontFile", "method", "get_size_cache_list"): ("fun FontFile.getSizeCacheList(cacheIndex: Long): List<godot.scripting.Vector2i>", "typedArray"),
    ("FuzzySearchMatch", "method", "get_matched_substrings"): ("fun FuzzySearchMatch.getMatchedSubstrings(): List<godot.scripting.Vector2i>", "typedArray"),
    ("GLTFObjectModelProperty", "method", "get_json_pointers"): ("fun GLTFObjectModelProperty.getJsonPointers(): List<List<String>>", "typedArrayRows"),
    ("GLTFObjectModelProperty", "method", "get_node_paths"): ("fun GLTFObjectModelProperty.getNodePaths(): List<godot.scripting.NodePath>", "typedArray"),
    ("GLTFObjectModelProperty", "property", "node_paths"): ("var GLTFObjectModelProperty.nodePaths: List<godot.scripting.NodePath>", "typedArray"),
    ("GLTFSkeleton", "method", "get_unique_names"): ("fun GLTFSkeleton.getUniqueNames(): List<String>", "typedArray"),
    ("GLTFSkeleton", "property", "unique_names"): ("var GLTFSkeleton.uniqueNames: List<String>", "typedArray"),
    ("GLTFSkin", "method", "get_inverse_binds"): ("fun GLTFSkin.getInverseBinds(): List<godot.scripting.Transform3D>", "typedArray"),
    ("GLTFSkin", "property", "inverse_binds"): ("var GLTFSkin.inverseBinds: List<godot.scripting.Transform3D>", "typedArray"),
    ("GLTFState", "method", "get_buffers"): ("fun GLTFState.getBuffers(): List<List<Long>>", "typedArrayRows"),
    ("GLTFState", "method", "get_unique_animation_names"): ("fun GLTFState.getUniqueAnimationNames(): List<String>", "typedArray"),
    ("GLTFState", "method", "get_unique_names"): ("fun GLTFState.getUniqueNames(): List<String>", "typedArray"),
    ("GLTFState", "property", "unique_animation_names"): ("var GLTFState.uniqueAnimationNames: List<String>", "typedArray"),
    ("GLTFState", "property", "unique_names"): ("var GLTFState.uniqueNames: List<String>", "typedArray"),
    ("Geometry2D", "method", "bresenham_line"): ("fun Geometry2D.bresenhamLine(from: godot.scripting.Vector2i, to: godot.scripting.Vector2i): List<godot.scripting.Vector2i>", "typedArray"),
    ("Geometry2D", "method", "clip_polygons"): ("fun Geometry2D.clipPolygons(polygonA: List<godot.scripting.Vector2>, polygonB: List<godot.scripting.Vector2>): List<List<godot.scripting.Vector2>>", "typedArrayRows"),
    ("Geometry2D", "method", "clip_polyline_with_polygon"): ("fun Geometry2D.clipPolylineWithPolygon(polyline: List<godot.scripting.Vector2>, polygon: List<godot.scripting.Vector2>): List<List<godot.scripting.Vector2>>", "typedArrayRows"),
    ("Geometry2D", "method", "decompose_polygon_in_convex"): ("fun Geometry2D.decomposePolygonInConvex(polygon: List<godot.scripting.Vector2>): List<List<godot.scripting.Vector2>>", "typedArrayRows"),
    ("Geometry2D", "method", "exclude_polygons"): ("fun Geometry2D.excludePolygons(polygonA: List<godot.scripting.Vector2>, polygonB: List<godot.scripting.Vector2>): List<List<godot.scripting.Vector2>>", "typedArrayRows"),
    ("Geometry2D", "method", "intersect_polygons"): ("fun Geometry2D.intersectPolygons(polygonA: List<godot.scripting.Vector2>, polygonB: List<godot.scripting.Vector2>): List<List<godot.scripting.Vector2>>", "typedArrayRows"),
    ("Geometry2D", "method", "intersect_polyline_with_polygon"): ("fun Geometry2D.intersectPolylineWithPolygon(polyline: List<godot.scripting.Vector2>, polygon: List<godot.scripting.Vector2>): List<List<godot.scripting.Vector2>>", "typedArrayRows"),
    ("Geometry2D", "method", "merge_polygons"): ("fun Geometry2D.mergePolygons(polygonA: List<godot.scripting.Vector2>, polygonB: List<godot.scripting.Vector2>): List<List<godot.scripting.Vector2>>", "typedArrayRows"),
    ("Geometry2D", "method", "offset_polygon"): ("fun Geometry2D.offsetPolygon(polygon: List<godot.scripting.Vector2>, delta: Double, joinType: Geometry2D.PolyJoinType = Geometry2D.PolyJoinType(0L)): List<List<godot.scripting.Vector2>>", "typedArrayRows"),
    ("Geometry2D", "method", "offset_polyline"): ("fun Geometry2D.offsetPolyline(polyline: List<godot.scripting.Vector2>, delta: Double, joinType: Geometry2D.PolyJoinType = Geometry2D.PolyJoinType(0L), endType: Geometry2D.PolyEndType = Geometry2D.PolyEndType(3L)): List<List<godot.scripting.Vector2>>", "typedArrayRows"),
    ("Geometry3D", "method", "build_box_planes"): ("fun Geometry3D.buildBoxPlanes(extents: godot.scripting.Vector3): List<godot.scripting.Plane>", "typedArray"),
    ("Geometry3D", "method", "build_capsule_planes"): ("fun Geometry3D.buildCapsulePlanes(radius: Double, height: Double, sides: Long, lats: Long, axis: Vector3Axis = Vector3Axis(2L)): List<godot.scripting.Plane>", "typedArray"),
    ("Geometry3D", "method", "build_cylinder_planes"): ("fun Geometry3D.buildCylinderPlanes(radius: Double, height: Double, sides: Long, axis: Vector3Axis = Vector3Axis(2L)): List<godot.scripting.Plane>", "typedArray"),
    ("GraphEdit", "method", "get_connection_list"): ("fun GraphEdit.getConnectionList(): List<Map<String, Any?>>", "typedArray"),
    ("GraphEdit", "method", "get_connection_list_from_node"): ("fun GraphEdit.getConnectionListFromNode(node: StringName): List<Map<String, Any?>>", "typedArray"),
    ("GraphEdit", "method", "get_connections_intersecting_with_rect"): ("fun GraphEdit.getConnectionsIntersectingWithRect(rect: godot.scripting.Rect2): List<Map<String, Any?>>", "typedArray"),
    ("GridMap", "method", "get_octants_in_bounds"): ("fun GridMap.getOctantsInBounds(bounds: godot.scripting.AABB): List<godot.scripting.Vector3i>", "typedArray"),
    ("GridMap", "method", "get_used_cells"): ("fun GridMap.getUsedCells(): List<godot.scripting.Vector3i>", "typedArray"),
    ("GridMap", "method", "get_used_cells_by_item"): ("fun GridMap.getUsedCellsByItem(item: Long): List<godot.scripting.Vector3i>", "typedArray"),
    ("GridMap", "method", "get_used_cells_in_octant"): ("fun GridMap.getUsedCellsInOctant(octantCoords: godot.scripting.Vector3i): List<godot.scripting.Vector3i>", "typedArray"),
    ("GridMap", "method", "get_used_cells_in_octant_by_item"): ("fun GridMap.getUsedCellsInOctantByItem(octantCoords: godot.scripting.Vector3i, item: Long): List<godot.scripting.Vector3i>", "typedArray"),
    ("GridMap", "method", "get_used_octants"): ("fun GridMap.getUsedOctants(): List<godot.scripting.Vector3i>", "typedArray"),
    ("GridMap", "method", "get_used_octants_by_item"): ("fun GridMap.getUsedOctantsByItem(item: Long): List<godot.scripting.Vector3i>", "typedArray"),
    ("GridMap", "method", "get_used_octants_in_bounds"): ("fun GridMap.getUsedOctantsInBounds(bounds: godot.scripting.AABB): List<godot.scripting.Vector3i>", "typedArray"),
    ("IP", "method", "get_local_interfaces"): ("fun IP.getLocalInterfaces(): List<Map<String, Any?>>", "typedArray"),
    ("Input", "method", "get_connected_joypads"): ("fun Input.getConnectedJoypads(): List<Long>", "typedArray"),
    ("Mesh", "method", "surface_get_blend_shape_arrays"): ("fun Mesh.surfaceGetBlendShapeArrays(surfIdx: Long): List<List<Any?>>", "typedArrayAnyRows"),
    ("NavigationMeshSourceGeometryData2D", "method", "get_obstruction_outlines"): ("fun NavigationMeshSourceGeometryData2D.getObstructionOutlines(): List<List<godot.scripting.Vector2>>", "typedArrayRows"),
    ("NavigationMeshSourceGeometryData2D", "method", "get_traversable_outlines"): ("fun NavigationMeshSourceGeometryData2D.getTraversableOutlines(): List<List<godot.scripting.Vector2>>", "typedArrayRows"),
    ("NavigationPathQueryParameters2D", "method", "get_excluded_regions"): ("fun NavigationPathQueryParameters2D.getExcludedRegions(): List<godot.scripting.RID>", "typedArray"),
    ("NavigationPathQueryParameters2D", "method", "get_included_regions"): ("fun NavigationPathQueryParameters2D.getIncludedRegions(): List<godot.scripting.RID>", "typedArray"),
    ("NavigationPathQueryParameters2D", "property", "excluded_regions"): ("var NavigationPathQueryParameters2D.excludedRegions: List<godot.scripting.RID>", "typedArray"),
    ("NavigationPathQueryParameters2D", "property", "included_regions"): ("var NavigationPathQueryParameters2D.includedRegions: List<godot.scripting.RID>", "typedArray"),
    ("NavigationPathQueryParameters3D", "method", "get_excluded_regions"): ("fun NavigationPathQueryParameters3D.getExcludedRegions(): List<godot.scripting.RID>", "typedArray"),
    ("NavigationPathQueryParameters3D", "method", "get_included_regions"): ("fun NavigationPathQueryParameters3D.getIncludedRegions(): List<godot.scripting.RID>", "typedArray"),
    ("NavigationPathQueryParameters3D", "property", "excluded_regions"): ("var NavigationPathQueryParameters3D.excludedRegions: List<godot.scripting.RID>", "typedArray"),
    ("NavigationPathQueryParameters3D", "property", "included_regions"): ("var NavigationPathQueryParameters3D.includedRegions: List<godot.scripting.RID>", "typedArray"),
    ("NavigationPathQueryResult2D", "method", "get_path_rids"): ("fun NavigationPathQueryResult2D.getPathRids(): List<godot.scripting.RID>", "typedArray"),
    ("NavigationPathQueryResult2D", "property", "path_rids"): ("var NavigationPathQueryResult2D.pathRids: List<godot.scripting.RID>", "typedArray"),
    ("NavigationPathQueryResult3D", "method", "get_path_rids"): ("fun NavigationPathQueryResult3D.getPathRids(): List<godot.scripting.RID>", "typedArray"),
    ("NavigationPathQueryResult3D", "property", "path_rids"): ("var NavigationPathQueryResult3D.pathRids: List<godot.scripting.RID>", "typedArray"),
    ("NavigationServer2D", "method", "get_maps"): ("fun NavigationServer2D.getMaps(): List<godot.scripting.RID>", "typedArray"),
    ("NavigationServer2D", "method", "map_get_agents"): ("fun NavigationServer2D.mapGetAgents(map: godot.scripting.RID): List<godot.scripting.RID>", "typedArray"),
    ("NavigationServer2D", "method", "map_get_links"): ("fun NavigationServer2D.mapGetLinks(map: godot.scripting.RID): List<godot.scripting.RID>", "typedArray"),
    ("NavigationServer2D", "method", "map_get_obstacles"): ("fun NavigationServer2D.mapGetObstacles(map: godot.scripting.RID): List<godot.scripting.RID>", "typedArray"),
    ("NavigationServer2D", "method", "map_get_regions"): ("fun NavigationServer2D.mapGetRegions(map: godot.scripting.RID): List<godot.scripting.RID>", "typedArray"),
    ("NavigationServer3D", "method", "get_maps"): ("fun NavigationServer3D.getMaps(): List<godot.scripting.RID>", "typedArray"),
    ("NavigationServer3D", "method", "map_get_agents"): ("fun NavigationServer3D.mapGetAgents(map: godot.scripting.RID): List<godot.scripting.RID>", "typedArray"),
    ("NavigationServer3D", "method", "map_get_links"): ("fun NavigationServer3D.mapGetLinks(map: godot.scripting.RID): List<godot.scripting.RID>", "typedArray"),
    ("NavigationServer3D", "method", "map_get_obstacles"): ("fun NavigationServer3D.mapGetObstacles(map: godot.scripting.RID): List<godot.scripting.RID>", "typedArray"),
    ("NavigationServer3D", "method", "map_get_regions"): ("fun NavigationServer3D.mapGetRegions(map: godot.scripting.RID): List<godot.scripting.RID>", "typedArray"),
    ("Node", "method", "get_orphan_node_ids"): ("fun Node.Companion.getOrphanNodeIds(): List<Long>", "typedArray"),
    ("Object", "method", "get_incoming_connections"): ("fun GodotObject.getIncomingConnections(): List<Map<String, Any?>>", "typedArray"),
    ("Object", "method", "get_method_list"): ("fun GodotObject.getMethodList(): List<Map<String, Any?>>", "typedArray"),
    ("Object", "method", "get_property_list"): ("fun GodotObject.getPropertyList(): List<Map<String, Any?>>", "typedArray"),
    ("Object", "method", "get_signal_connection_list"): ("fun GodotObject.getSignalConnectionList(signal: StringName): List<Map<String, Any?>>", "typedArray"),
    ("Object", "method", "get_signal_list"): ("fun GodotObject.getSignalList(): List<Map<String, Any?>>", "typedArray"),
    ("OggPacketSequence", "method", "get_packet_data"): ("fun OggPacketSequence.getPacketData(): List<List<Any?>>", "typedArrayAnyRows"),
    ("OpenXRRenderModelExtension", "method", "render_model_get_all"): ("fun OpenXRRenderModelExtension.renderModelGetAll(): List<godot.scripting.RID>", "typedArray"),
    ("PhysicsDirectSpaceState2D", "method", "collide_shape"): ("fun PhysicsDirectSpaceState2D.collideShape(parameters: PhysicsShapeQueryParameters2D, maxResults: Long = 32L): List<godot.scripting.Vector2>", "typedArray"),
    ("PhysicsDirectSpaceState2D", "method", "intersect_point"): ("fun PhysicsDirectSpaceState2D.intersectPoint(parameters: PhysicsPointQueryParameters2D, maxResults: Long = 32L): List<Map<String, Any?>>", "typedArray"),
    ("PhysicsDirectSpaceState2D", "method", "intersect_shape"): ("fun PhysicsDirectSpaceState2D.intersectShape(parameters: PhysicsShapeQueryParameters2D, maxResults: Long = 32L): List<Map<String, Any?>>", "typedArray"),
    ("PhysicsDirectSpaceState3D", "method", "collide_shape"): ("fun PhysicsDirectSpaceState3D.collideShape(parameters: PhysicsShapeQueryParameters3D, maxResults: Long = 32L): List<godot.scripting.Vector3>", "typedArray"),
    ("PhysicsDirectSpaceState3D", "method", "intersect_point"): ("fun PhysicsDirectSpaceState3D.intersectPoint(parameters: PhysicsPointQueryParameters3D, maxResults: Long = 32L): List<Map<String, Any?>>", "typedArray"),
    ("PhysicsDirectSpaceState3D", "method", "intersect_shape"): ("fun PhysicsDirectSpaceState3D.intersectShape(parameters: PhysicsShapeQueryParameters3D, maxResults: Long = 32L): List<Map<String, Any?>>", "typedArray"),
    ("PhysicsPointQueryParameters2D", "method", "get_exclude"): ("fun PhysicsPointQueryParameters2D.getExclude(): List<godot.scripting.RID>", "typedArray"),
    ("PhysicsPointQueryParameters2D", "property", "exclude"): ("var PhysicsPointQueryParameters2D.exclude: List<godot.scripting.RID>", "typedArray"),
    ("PhysicsPointQueryParameters3D", "method", "get_exclude"): ("fun PhysicsPointQueryParameters3D.getExclude(): List<godot.scripting.RID>", "typedArray"),
    ("PhysicsPointQueryParameters3D", "property", "exclude"): ("var PhysicsPointQueryParameters3D.exclude: List<godot.scripting.RID>", "typedArray"),
    ("PhysicsRayQueryParameters2D", "method", "get_exclude"): ("fun PhysicsRayQueryParameters2D.getExclude(): List<godot.scripting.RID>", "typedArray"),
    ("PhysicsRayQueryParameters2D", "property", "exclude"): ("var PhysicsRayQueryParameters2D.exclude: List<godot.scripting.RID>", "typedArray"),
    ("PhysicsRayQueryParameters3D", "method", "get_exclude"): ("fun PhysicsRayQueryParameters3D.getExclude(): List<godot.scripting.RID>", "typedArray"),
    ("PhysicsRayQueryParameters3D", "property", "exclude"): ("var PhysicsRayQueryParameters3D.exclude: List<godot.scripting.RID>", "typedArray"),
    ("PhysicsShapeQueryParameters2D", "method", "get_exclude"): ("fun PhysicsShapeQueryParameters2D.getExclude(): List<godot.scripting.RID>", "typedArray"),
    ("PhysicsShapeQueryParameters2D", "property", "exclude"): ("var PhysicsShapeQueryParameters2D.exclude: List<godot.scripting.RID>", "typedArray"),
    ("PhysicsShapeQueryParameters3D", "method", "get_exclude"): ("fun PhysicsShapeQueryParameters3D.getExclude(): List<godot.scripting.RID>", "typedArray"),
    ("PhysicsShapeQueryParameters3D", "property", "exclude"): ("var PhysicsShapeQueryParameters3D.exclude: List<godot.scripting.RID>", "typedArray"),
    ("PhysicsTestMotionParameters2D", "method", "get_exclude_bodies"): ("fun PhysicsTestMotionParameters2D.getExcludeBodies(): List<godot.scripting.RID>", "typedArray"),
    ("PhysicsTestMotionParameters2D", "method", "get_exclude_objects"): ("fun PhysicsTestMotionParameters2D.getExcludeObjects(): List<Long>", "typedArray"),
    ("PhysicsTestMotionParameters2D", "property", "exclude_bodies"): ("var PhysicsTestMotionParameters2D.excludeBodies: List<godot.scripting.RID>", "typedArray"),
    ("PhysicsTestMotionParameters2D", "property", "exclude_objects"): ("var PhysicsTestMotionParameters2D.excludeObjects: List<Long>", "typedArray"),
    ("PhysicsTestMotionParameters3D", "method", "get_exclude_bodies"): ("fun PhysicsTestMotionParameters3D.getExcludeBodies(): List<godot.scripting.RID>", "typedArray"),
    ("PhysicsTestMotionParameters3D", "method", "get_exclude_objects"): ("fun PhysicsTestMotionParameters3D.getExcludeObjects(): List<Long>", "typedArray"),
    ("PhysicsTestMotionParameters3D", "property", "exclude_bodies"): ("var PhysicsTestMotionParameters3D.excludeBodies: List<godot.scripting.RID>", "typedArray"),
    ("PhysicsTestMotionParameters3D", "property", "exclude_objects"): ("var PhysicsTestMotionParameters3D.excludeObjects: List<Long>", "typedArray"),
    ("ProjectSettings", "method", "get_global_class_list"): ("fun ProjectSettings.getGlobalClassList(): List<Map<String, Any?>>", "typedArray"),
    ("RDPipelineMultisampleState", "method", "get_sample_masks"): ("fun RDPipelineMultisampleState.getSampleMasks(): List<Long>", "typedArray"),
    ("RDPipelineMultisampleState", "property", "sample_masks"): ("var RDPipelineMultisampleState.sampleMasks: List<Long>", "typedArray"),
    ("RDUniform", "method", "get_ids"): ("fun RDUniform.getIds(): List<godot.scripting.RID>", "typedArray"),
    ("RenderingServer", "method", "canvas_item_get_instance_shader_parameter_list"): ("fun RenderingServer.canvasItemGetInstanceShaderParameterList(instance: godot.scripting.RID): List<Map<String, Any?>>", "typedArray"),
    ("RenderingServer", "method", "get_shader_parameter_list"): ("fun RenderingServer.getShaderParameterList(shader: godot.scripting.RID): List<Map<String, Any?>>", "typedArray"),
    ("RenderingServer", "method", "instance_geometry_get_shader_parameter_list"): ("fun RenderingServer.instanceGeometryGetShaderParameterList(instance: godot.scripting.RID): List<Map<String, Any?>>", "typedArray"),
    ("RenderingServer", "method", "mesh_surface_get_blend_shape_arrays"): ("fun RenderingServer.meshSurfaceGetBlendShapeArrays(mesh: godot.scripting.RID, surface: Long): List<List<Any?>>", "typedArrayAnyRows"),
    ("SceneReplicationConfig", "method", "get_properties"): ("fun SceneReplicationConfig.getProperties(): List<godot.scripting.NodePath>", "typedArray"),
    ("Script", "method", "get_script_method_list"): ("fun Script.getScriptMethodList(): List<Map<String, Any?>>", "typedArray"),
    ("Script", "method", "get_script_property_list"): ("fun Script.getScriptPropertyList(): List<Map<String, Any?>>", "typedArray"),
    ("Script", "method", "get_script_signal_list"): ("fun Script.getScriptSignalList(): List<Map<String, Any?>>", "typedArray"),
    ("TextEdit", "method", "get_line_ranges_from_carets"): ("fun TextEdit.getLineRangesFromCarets(onlySelections: Boolean = false, mergeAdjacent: Boolean = true): List<godot.scripting.Vector2i>", "typedArray"),
    ("TextServer", "method", "font_get_kerning_list"): ("fun TextServer.fontGetKerningList(fontRid: godot.scripting.RID, size: Long): List<godot.scripting.Vector2i>", "typedArray"),
    ("TextServer", "method", "font_get_size_cache_info"): ("fun TextServer.fontGetSizeCacheInfo(fontRid: godot.scripting.RID): List<Map<String, Any?>>", "typedArray"),
    ("TextServer", "method", "font_get_size_cache_list"): ("fun TextServer.fontGetSizeCacheList(fontRid: godot.scripting.RID): List<godot.scripting.Vector2i>", "typedArray"),
    ("TextServer", "method", "parse_structured_text"): ("fun TextServer.parseStructuredText(parserType: TextServer.StructuredTextParser, args: List<Any?>, text: String): List<godot.scripting.Vector3i>", "typedArray"),
    ("TextServer", "method", "shaped_text_get_ellipsis_glyphs"): ("fun TextServer.shapedTextGetEllipsisGlyphs(shaped: godot.scripting.RID): List<Map<String, Any?>>", "typedArray"),
    ("TextServer", "method", "shaped_text_get_glyphs"): ("fun TextServer.shapedTextGetGlyphs(shaped: godot.scripting.RID): List<Map<String, Any?>>", "typedArray"),
    ("TextServer", "method", "shaped_text_sort_logical"): ("fun TextServer.shapedTextSortLogical(shaped: godot.scripting.RID): List<Map<String, Any?>>", "typedArray"),
    ("TextServerManager", "method", "get_interfaces"): ("fun TextServerManager.getInterfaces(): List<Map<String, Any?>>", "typedArray"),
    ("TileMap", "method", "get_surrounding_cells"): ("fun TileMap.getSurroundingCells(coords: godot.scripting.Vector2i): List<godot.scripting.Vector2i>", "typedArray"),
    ("TileMap", "method", "get_used_cells"): ("fun TileMap.getUsedCells(layer: Long): List<godot.scripting.Vector2i>", "typedArray"),
    ("TileMap", "method", "get_used_cells_by_id"): ("fun TileMap.getUsedCellsById(layer: Long, sourceId: Long = -1L, atlasCoords: godot.scripting.Vector2i = godot.scripting.Vector2i(-1, -1), alternativeTile: Long = -1L): List<godot.scripting.Vector2i>", "typedArray"),
    ("TileMapLayer", "method", "get_surrounding_cells"): ("fun TileMapLayer.getSurroundingCells(coords: godot.scripting.Vector2i): List<godot.scripting.Vector2i>", "typedArray"),
    ("TileMapLayer", "method", "get_used_cells"): ("fun TileMapLayer.getUsedCells(): List<godot.scripting.Vector2i>", "typedArray"),
    ("TileMapLayer", "method", "get_used_cells_by_id"): ("fun TileMapLayer.getUsedCellsById(sourceId: Long = -1L, atlasCoords: godot.scripting.Vector2i = godot.scripting.Vector2i(-1, -1), alternativeTile: Long = -1L): List<godot.scripting.Vector2i>", "typedArray"),
    ("TileMapPattern", "method", "get_used_cells"): ("fun TileMapPattern.getUsedCells(): List<godot.scripting.Vector2i>", "typedArray"),
    ("VisualShader", "method", "get_node_connections"): ("fun VisualShader.getNodeConnections(type: VisualShader.Type): List<Map<String, Any?>>", "typedArray"),
    ("VisualShaderGroup", "method", "get_node_connections"): ("fun VisualShaderGroup.getNodeConnections(): List<Map<String, Any?>>", "typedArray"),
    ("XRInterface", "method", "get_camera_offsets"): ("fun XRInterface.getCameraOffsets(trackerName: StringName): List<godot.scripting.Transform3D>", "typedArray"),
    ("XRInterface", "method", "get_camera_projections"): ("fun XRInterface.getCameraProjections(trackerName: StringName, aspect: Double, near: Double, far: Double): List<godot.scripting.Projection>", "typedArray"),
    ("XRServer", "method", "get_camera_offsets"): ("fun XRServer.getCameraOffsets(trackerName: StringName): List<godot.scripting.Transform3D>", "typedArray"),
    ("XRServer", "method", "get_camera_projections"): ("fun XRServer.getCameraProjections(trackerName: StringName, aspect: Double, near: Double, far: Double): List<godot.scripting.Projection>", "typedArray"),
    ("XRServer", "method", "get_interfaces"): ("fun XRServer.getInterfaces(): List<Map<String, Any?>>", "typedArray"),
}


def typed_array_member_moved(report):
    """The members whose declaration changed since the archived P5-332 before-report, enumerated from both."""
    baseline = json.loads(TYPED_ARRAY_BASELINE.read_text())
    was = {(entry["name"], member["kind"], member["name"]): member
           for entry in baseline["classes"] for member in entry["members"]}
    now = {(entry["name"], member["kind"], member["name"]): member
           for entry in report["classes"] for member in entry["members"]}
    return {key for key in was.keys() & now.keys() if was[key]["kotlin"] != now[key]["kotlin"]}


def _typed_array_declaration(lines, kind, spelling):
    """The line the emitted file declares this member on — a class member or an extension, whichever it is."""
    head, rest = spelling.split(" ", 1)
    qualified = rest.split("(", 1)[0]
    bare = rest.split(".", 1)[1] if "." in qualified else rest
    if kind == "property":
        forms = {head + " " + rest, head + " " + bare}
        return next((i for i, line in enumerate(lines) if line.strip() in forms), None)
    forms = ("fun " + qualified + "(", "fun " + bare.split("(", 1)[0] + "(")
    return next((i for i, line in enumerate(lines) if line.strip().startswith(forms)), None)


def typed_array_member_problems(report):
    """P5-332 — every typed-array answer declares its element, and the emitted read checks each one.

    The report pins the spelling; the emitted bytes pin the reader. A value element is checked one by one
    (`typedArray<E>`), a packed row row by row (`typedArrayRows<E>`), and an untyped `Array` row only has to be a
    list (`typedArrayAnyRows`). The plain `array` read is the erasure this batch removed, so a member routed back
    through it is caught even when its declaration still looks right.
    """
    problems = []
    moved = typed_array_member_moved(report)
    listed = {(entry["name"], member["kind"], member["name"]): member
              for entry in report["classes"] for member in entry["members"]}
    # beta3 (Line3D → LineBase3D + replace_by's dropped parameter) moves ten more members against the P5-332
    # before-report; they are named and pinned by BETA3_RENAMED_MEMBER_SPELLINGS, and exempted only while they
    # declare that spelling — a revert or an unrelated edit stays in the moved set and trips the totals below.
    moved -= {key for key in set(BETA3_RENAMED_MEMBER_SPELLINGS) & moved
              if listed.get(key, {}).get("kotlin") == BETA3_RENAMED_MEMBER_SPELLINGS[key]}
    named = set(TYPED_ARRAY_MEMBER_SPELLINGS)
    if len(moved) != TYPED_ARRAY_MEMBER_TOTAL:
        problems.append(f"{len(moved)} members changed declaration, expected {TYPED_ARRAY_MEMBER_TOTAL}")
    properties = {key for key in moved if key[1] == "property"}
    if len(properties) != TYPED_ARRAY_PROPERTY_TOTAL:
        problems.append(f"{len(properties)} properties changed declaration, expected {TYPED_ARRAY_PROPERTY_TOTAL}")
    for key in sorted(moved - named):
        problems.append(f"{key[0]}.{key[2]}: changed declaration but P5-332 does not name it")
    for key in sorted(named - moved):
        problems.append(f"{key[0]}.{key[2]}: P5-332 names it but its declaration did not change")
    reads = dict.fromkeys(TYPED_ARRAY_READS, 0)
    for (cls, kind, name), (spelling, channel) in sorted(TYPED_ARRAY_MEMBER_SPELLINGS.items()):
        member = listed.get((cls, kind, name))
        if member is None:
            problems.append(f"{cls}.{name}: the report no longer lists the typed-array member")
            continue
        if member["status"] != "generated":
            problems.append(f"{cls}.{name}: {member['status']} ({member['reason']}), expected the typed element read")
            continue
        if member["kotlin"] != spelling:
            problems.append(f"{cls}.{name}: declared {member['kotlin']!r}, expected {spelling!r}")
        lines = (GENERATED_API / f"engine-{cls.lower()}.kt").read_text().splitlines()
        start = _typed_array_declaration(lines, kind, spelling)
        if start is None:
            problems.append(f"{cls}.{name}: engine-{cls.lower()}.kt does not declare {spelling!r}")
            continue
        reader = next((match.group(1) for line in lines[start:start + 8]
                       for match in [re.search(r"EngineCall\.(\w+)", line)] if match), None)
        if reader != channel:
            problems.append(f"{cls}.{name}: the read calls {reader!r}, expected {channel}")
        elif reader in reads:
            reads[reader] += 1
    for reader, want in sorted(TYPED_ARRAY_READS.items()):
        if reads[reader] != want:
            problems.append(f"{reads[reader]} members read through {reader}, expected {want}")
    return problems


def _accessor_method_member(report, cls, name):
    for entry in report["classes"]:
        if entry["name"] != cls:
            continue
        for member in entry["members"]:
            if member["kind"] == "method" and member["name"] == name:
                return member
    raise RuntimeError(f"the report has no method {cls}.{name}")


def _drop_accessor_method(report, cls, name):
    for entry in report["classes"]:
        if entry["name"] == cls:
            entry["members"] = [member for member in entry["members"]
                                if not (member["kind"] == "method" and member["name"] == name)]
            return
    raise RuntimeError(f"the report has no class {cls}")


def _drop_property(report, cls, prop):
    for entry in report["classes"]:
        if entry["name"] == cls:
            entry["members"] = [member for member in entry["members"]
                                if not (member["kind"] == "property" and member["name"] == prop)]
            return
    raise RuntimeError(f"the report has no class {cls}")


# P5-301 — every boundary that runs the author's code mounts the ambient script owner, enumerated by the user-code
# call it must enclose. A runtime case only reaches the boundaries GDScript can drive, and one of them (the closure
# channel's reconcile) is masked whenever the emission happens inside a script call, because the outer mount is
# still ambient. This pins all of them at the source, so dropping a mount is caught even where no probe can reach it.
#
# Each rule names the call, the exact mount text that must enclose it, and how many times the call occurs. The
# occurrence count is the denominator, and every single site is checked on its own: "the number of mounts matches"
# is never the proof, since a stray mount elsewhere would balance a missing one here.
OWNER_BOUNDARIES = (
    ("KotlinScript.kt", "construct", "scriptClass.newState(", "ScriptOwner.withOwner(null)", 1),
    ("KotlinScript.kt", "siCall", "answer.method.invoke(", "ScriptOwner.withOwner(instance.state.scriptUser)", 1),
    ("KotlinScript.kt", "siSet", "property.write(instance.state, incoming)",
     "ScriptOwner.withOwner(instance.state.scriptUser)", 1),
    ("KotlinScript.kt", "siGet", "property.read(instance.state)",
     "ScriptOwner.withOwner(instance.state.scriptUser)", 1),
    ("KotlinScript.kt", "call-reconcile",
     "PropertyRefs.reconcile(instance.state, instance.scriptClass.refBearingProperties)",
     "ScriptOwner.withOwner(instance.state.scriptUser)", 1),
    ("KotlinScript.kt", "closure-reconcile", "PropertyRefs.reconcile(state, scriptClass.refBearingProperties)",
     "ScriptOwner.withOwner(state.scriptUser)", 1),
    # Both instance_state entries: the Variant `call` and the `ptrcall` twin recompute the same author method.
    ("KotlinScript.kt", "snapshot", "state.snapshot()", "ScriptOwner.withOwner(state.scriptUser)", 2),
    ("CallableBridge.kt", "closure", "{ run() }",
     "ScriptOwner.withOwner(KotlinScriptType.instanceState(connection.ownerId)?.scriptUser)", 1),
)


def owner_mount_problems(root):
    """Every enumerated user-code call site is enclosed by a mount naming its own running instance."""
    problems = []
    native = root / "binding/src/nativeMain/kotlin/godot/binding"
    texts = {name: (native / name).read_text().splitlines() for name in {rule[0] for rule in OWNER_BOUNDARIES}}
    enclosed = {name: 0 for name in texts}
    for name, label, call, mount, occurrences in OWNER_BOUNDARIES:
        lines = texts[name]
        sites = [index for index, line in enumerate(lines) if call in line]
        if len(sites) != occurrences:
            problems.append(f"{name}/{label}: `{call}` occurs {len(sites)} times, expected {occurrences}")
            continue
        for ordinal, site in enumerate(sites):
            # The mount shares the line, or opens the block the call runs in.
            if not any(mount in lines[index] for index in range(max(0, site - 3), site + 1)):
                problems.append(f"{name}/{label}[{ordinal}]: `{call}` at line {site + 1} is not enclosed by {mount}")
                continue
            enclosed[name] += 1
    for name, lines in texts.items():
        total = sum(1 for line in lines if "ScriptOwner.withOwner(" in line)
        if total != enclosed[name]:
            problems.append(f"{name}: {total} ScriptOwner.withOwner sites but {enclosed[name]} enclose an enumerated "
                            f"boundary — enumerate the rest or remove the stray")
    return problems


def coverage_problems(report):
    """Re-derive every count in the report from its own member list, and every spelling from the emitted bytes."""
    problems = []
    totals = report["totals"]
    listed = sum(len(entry["members"]) for entry in report["classes"])
    if listed != totals.get("membersListed"):
        problems.append(f"the classes list {listed} member(s) but totals.membersListed says {totals.get('membersListed')}")
    for field, kind, key in (("methodsTotal", "methods", "total"),
                             ("methodsGenerated", "methods", "generated"),
                             ("methodsCoveredByProperty", "methods", "coveredByProperty"),
                             ("methodsSkipped", "methods", "skipped"),
                             ("propertiesTotal", "properties", "total"),
                             ("propertiesGenerated", "properties", "generated"),
                             ("propertiesSkipped", "properties", "skipped")):
        # `skipped` is the reason → count map, not a number, so it is the one key that has to be added up twice.
        value = sum(sum(entry[kind][key].values()) if key == "skipped" else entry[kind][key]
                    for entry in report["classes"])
        if totals[field] != value:
            problems.append(f"totals.{field} is {totals[field]} but the per-class summaries add to {value}")
    for entry in report["classes"]:
        members = entry["members"]
        for kind, key in (("method", "methods"), ("property", "properties")):
            own = [member for member in members if member["kind"] == kind]
            summary = entry[key]
            by_status = {}
            for member in own:
                by_status[member["status"]] = by_status.get(member["status"], 0) + 1
            if len(own) != summary["total"]:
                problems.append(f"{entry['name']}: {len(own)} {kind}(s) listed, the summary says total={summary['total']}")
            if by_status.get("generated", 0) != summary["generated"]:
                problems.append(f"{entry['name']}: {by_status.get('generated', 0)} generated {kind}(s) listed, "
                                f"the summary says {summary['generated']}")
            reasons = {}
            for member in own:
                if member["status"] == "skipped":
                    reasons[member["reason"]] = reasons.get(member["reason"], 0) + 1
            if reasons != summary["skipped"]:
                problems.append(f"{entry['name']}: {kind} skip reasons listed {reasons}, the summary says {summary['skipped']}")
            covered = by_status.get("coveredByProperty", 0)
            if kind == "method":
                if covered != summary["coveredByProperty"]:
                    problems.append(f"{entry['name']}: {covered} method(s) listed as covered by a property, "
                                    f"the summary says {summary['coveredByProperty']}")
                if summary["total"] != summary["generated"] + covered + sum(summary["skipped"].values()):
                    problems.append(f"{entry['name']}: methodsTotal={summary['total']} is not generated + "
                                    f"coveredByProperty + skipped")
            else:
                if summary["total"] != summary["generated"] + sum(summary["skipped"].values()):
                    problems.append(f"{entry['name']}: propertiesTotal={summary['total']} is not generated + skipped")
                if covered:
                    problems.append(f"{entry['name']}: {covered} propert(y|ies) listed as coveredByProperty, "
                                    f"which only a method can be")
        emitted = (GENERATED_API / f"engine-{entry['name'].lower()}.kt").read_text()
        for member in members:
            if member["status"] == "generated":
                if not member["kotlin"]:
                    problems.append(f"{entry['name']}.{member['name']}: listed as generated with no Kotlin spelling")
                    continue
                if member["reason"]:
                    problems.append(f"{entry['name']}.{member['name']}: generated but carries a reason")
                # An extension member is written with its receiver; a member of a generated class is written
                # inside the class body, without one. Either way what has to be true is that the declaration the
                # report names is the declaration the emitter wrote.
                declaration = member["kotlin"]
                if entry["wrapperKind"] == "class":
                    head, rest = declaration.split(" ", 1)
                    declaration = head + " " + rest.split(".", 1)[1]
                if declaration not in emitted:
                    problems.append(f"{entry['name']}.{member['name']}: the report claims `{member['kotlin']}` but "
                                    f"engine-{entry['name'].lower()}.kt does not contain `{declaration}`")
            else:
                if member["kotlin"]:
                    problems.append(f"{entry['name']}.{member['name']}: {member['status']} but carries a Kotlin spelling")
                if member["status"] == "skipped" and not member["reason"]:
                    problems.append(f"{entry['name']}.{member['name']}: skipped with no named reason")
    return problems


def verify_coverage():
    """The coverage report has to name every member, add up, and describe the sources actually on disk."""
    evidence = {}
    log = []

    def measured(step):
        try:
            report = json.loads(COVERAGE_REPORT.read_text())
        except json.JSONDecodeError as failure:
            raise RuntimeError(f"verify-coverage/{step}: {COVERAGE_REPORT.relative_to(ROOT)} is not valid JSON "
                               f"({failure})") from None
        problems = coverage_problems(report)
        wanted_input = coverage_input_manifest(report)
        wanted_generated = coverage_generated_manifest()
        if wanted_input != report["manifest"]["input"]:
            problems.append(f"the dump on disk digests to {wanted_input} but the report recorded "
                            f"{report['manifest']['input']}")
        if wanted_generated != report["manifest"]["generated"]:
            problems.append(f"the generated sources on disk digest to {wanted_generated} but the report recorded "
                            f"{report['manifest']['generated']}")
        return report, problems

    def require(step, problems):
        if problems:
            raise RuntimeError(f"verify-coverage/{step}: " + "; ".join(problems[:4]))
        print(f"verify-coverage/{step}: report, dump and generated sources agree")

    report, problems = measured("baseline")
    require("baseline", problems)
    members = sum(len(entry["members"]) for entry in report["classes"])
    evidence["baseline"] = {
        "classes": report["totals"]["classes"], "membersListed": members,
        "methodsTotal": report["totals"]["methodsTotal"], "methodsGenerated": report["totals"]["methodsGenerated"],
        "methodsCoveredByProperty": report["totals"]["methodsCoveredByProperty"],
        "methodsSkipped": report["totals"]["methodsSkipped"],
        "propertiesTotal": report["totals"]["propertiesTotal"],
        "propertiesGenerated": report["totals"]["propertiesGenerated"],
        "propertiesSkipped": report["totals"]["propertiesSkipped"],
        "input": report["manifest"]["input"], "generated": report["manifest"]["generated"],
        "distinctSkipReasons": len({member["reason"] for entry in report["classes"] for member in entry["members"]
                                    if member["status"] == "skipped"}),
    }
    print(f"verify-coverage: {members} member(s) listed one by one across {report['totals']['classes']} classes "
          f"(input {report['manifest']['input'][:16]}, generated {report['manifest']['generated'][:16]})")

    # P5-299 — the accessor-type decisions, each named. The negatives below are report mutations, so they prove
    # the gate reads the member it names rather than passing on a report that happens to be consistent.
    accessor_problems = accessor_type_problems(report)
    if accessor_problems:
        raise RuntimeError("verify-coverage/accessor-type: " + "; ".join(accessor_problems[:4]))
    print(f"verify-coverage/accessor-type: {len(ACCESSOR_TYPE_GENERATED)} properties declare their accessor's type "
          f"and keep their accessor pair; {len(ACCESSOR_TYPE_REFUSED)} stay refused for ownership")
    evidence["accessorType"] = {"generated": len(ACCESSOR_TYPE_GENERATED), "refused": len(ACCESSOR_TYPE_REFUSED)}
    for step, mutate, expected in (
        # Widening keeps status=generated, so this reaches the spelling branch, not the status branch: the
        # expected text pins both the widened type handed in and the accessor's type required back.
        ("widened-type", lambda r: _accessor_member(r, "Camera2D", "custom_viewport").update(
            kotlin="var Camera2D.customViewport: Viewport?"),
         "declared 'var Camera2D.customViewport: Viewport?', expected 'var Camera2D.customViewport: Node?'"),
        ("swallowed-accessor", lambda r: _accessor_method(r, "GLTFState", "get_buffers").update(
            status="coveredByProperty", reason="covered by property buffers"), "keeps its pair"),
        # P5-302 generated the four P5-301 left refused, so the ownership-refusal branch is empty. These prove the
        # gate reads the newly-generated spelling: widening the Callable answer and losing the read-only `val`.
        ("callable-widened", lambda r: _accessor_member(r, "MultiplayerSpawner", "spawn_function").update(
            kotlin="var MultiplayerSpawner.spawnFunction: Any?"),
         "expected 'var MultiplayerSpawner.spawnFunction: godot.scripting.Callable?'"),
        ("collider-readonly-lost", lambda r: _accessor_member(r, "PhysicsIntersectRayResult2D", "collider").update(
            kotlin="var PhysicsIntersectRayResult2D.collider: godot.scripting.GodotObject?"),
         "expected 'val PhysicsIntersectRayResult2D.collider: godot.scripting.GodotObject?'"),
        # One of the 20 P5-301 unlocked: the element class must survive, not widen to Any?.
        ("unlocked-element-widened", lambda r: _accessor_member(r, "GLTFState", "accessors").update(
            kotlin="var GLTFState.accessors: List<Any?>"),
         "expected 'var GLTFState.accessors: List<GLTFAccessor?>'"),
        # The incompatible-signature bucket is empty after P5-299, so a before/after run cannot prove the gate
        # reads it. Putting one property back into that bucket can.
        ("signature-refusal-returns", lambda r: _accessor_member(r, "XRPose", "transform").update(
            status="skipped", reason="getter get_transform has an incompatible signature", kotlin=None),
         "the accessor's type is the property's type"),
    ):
        mutated = json.loads(json.dumps(report))
        mutate(mutated)
        caught = [problem for problem in accessor_type_problems(mutated) if expected in problem]
        if not caught:
            raise RuntimeError(f"verify-coverage/accessor-type/{step}: the mutation was not caught")
        print(f"verify-coverage/accessor-type/{step}: caught — {caught[0][:150]}")

    # P5-300 — the 6856 accessors the properties used to swallow, each named. The negatives are report mutations, so
    # they prove the gate reads the member it names rather than passing on a report that happens to be consistent.
    method_problems = accessor_method_problems(report)
    if method_problems:
        raise RuntimeError("verify-coverage/accessor-method: " + "; ".join(method_problems[:4]))
    swallowed_total = sum(1 for entry in json.loads(ACCESSOR_METHOD_BASELINE.read_text())["classes"]
                          for member in entry["members"]
                          if member["kind"] == "method" and member["status"] == "coveredByProperty")
    print(f"verify-coverage/accessor-method: {swallowed_total} swallowed accessors are emitted beside their "
          f"property; methodsGenerated={report['totals']['methodsGenerated']} "
          f"coveredByProperty={report['totals']['methodsCoveredByProperty']}")
    evidence["accessorMethod"] = {"emitted": swallowed_total,
                                  "methodsGenerated": report["totals"]["methodsGenerated"],
                                  "coveredByProperty": report["totals"]["methodsCoveredByProperty"]}
    for step, mutate, expected in (
        ("swallowed-again", lambda r: _accessor_method_member(r, "Label", "get_text").update(
            status="coveredByProperty", reason="accessor of the generated property `text`", kotlin=None),
         "expected both spellings"),
        # Node is a hand-written wrapper, so the receiver the gate requires is `Node`, not the declaring class name
        # read straight from the report. A wrong receiver here must be caught by the spelling branch.
        ("wrapper-receiver", lambda r: _accessor_method_member(r, "Node", "get_owner").update(
            kotlin="fun GodotObject.getOwner(): Node?"),
         "expected it to start 'fun Node.getOwner('"),
        # The last key in sorted order: a gate that sampled the head of the list would miss this one.
        ("last-accessor", lambda r: _accessor_method_member(r, "ZIPPacker", "set_compression_level").update(
            status="skipped", reason="virtual (an override, not a call)", kotlin=None),
         "expected both spellings"),
        ("dropped-accessor", lambda r: _drop_accessor_method(r, "AStar2D", "is_neighbor_filter_enabled"),
         "no longer lists the accessor at all"),
        ("property-moved", lambda r: _accessor_member(r, "Label", "text").update(kotlin="var Label.text: Int"),
         "the property moved"),
        # beta3 renamed Line3D → LineBase3D; the three enum-typed Trail3D properties are exempt exactly on the
        # pinned old/new spelling pair. Widening the type must still trip the freeze (the reverted case is caught
        # by the beta3-rename moved-set gate below).
        ("renamed-widened", lambda r: _accessor_member(r, "Trail3D", "material_mode").update(
            kotlin="var Trail3D.materialMode: Long"),
         "the property moved"),
        ("skip-reason-changed", lambda r: _accessor_method_member(r, "Object", "emit_signal").update(
            reason="a different refusal"),
         "skip reason changed"),
        ("totals-drift", lambda r: r["totals"].update(methodsGenerated=r["totals"]["methodsGenerated"] - 1),
         "totals.methodsGenerated is"),
    ):
        mutated = json.loads(json.dumps(report))
        mutate(mutated)
        caught = [problem for problem in accessor_method_problems(mutated) if expected in problem]
        if not caught:
            raise RuntimeError(f"verify-coverage/accessor-method/{step}: the mutation was not caught")
        print(f"verify-coverage/accessor-method/{step}: caught — {caught[0][:150]}")

    # beta3 — the Line3D → LineBase3D rename must move exactly the named three Trail3D enum-typed properties,
    # and only on the pinned pair of spellings. A named one that reverted is silently equal to the baseline again,
    # so the freeze cannot see it; the moved-set total here does, mirroring the P5-332 handover. The six renamed
    # accessors and replace_by's dropped parameter are not moved-set-visible either (methods freeze nowhere else),
    # so all ten members are positively pinned to their beta3 spelling.
    rename_problems = beta3_renamed_member_problems(report)
    if rename_problems:
        raise RuntimeError("verify-coverage/beta3-rename: " + "; ".join(rename_problems[:4]))
    print(f"verify-coverage/beta3-rename: {len(BETA3_RENAMED_PROPERTY_SPELLINGS)} Trail3D properties renamed "
          f"Line3D.* → LineBase3D.*, {len(BETA3_RENAMED_MEMBER_SPELLINGS)} members pinned to the beta3 spellings")
    evidence["beta3Rename"] = {"moved": len(BETA3_RENAMED_PROPERTY_SPELLINGS),
                               "members": len(BETA3_RENAMED_MEMBER_SPELLINGS)}
    for step, mutate, expected in (
        ("reverted", lambda r: _accessor_member(r, "Trail3D", "material_mode").update(
            kotlin="var Trail3D.materialMode: Line3D.MaterialMode"),
         "properties changed declaration, expected 3"),
        ("widened", lambda r: _accessor_member(r, "Trail3D", "material_mode").update(
            kotlin="var Trail3D.materialMode: Long"),
         "declared 'var Trail3D.materialMode: Long'"),
        ("accessor-reverted", lambda r: _accessor_member(r, "Trail3D", "get_material_mode", kind="method").update(
            kotlin="fun Trail3D.getMaterialMode(): Line3D.MaterialMode"),
         "expected the pinned beta3 spelling"),
    ):
        mutated = json.loads(json.dumps(report))
        mutate(mutated)
        caught = [problem for problem in beta3_renamed_member_problems(mutated) if expected in problem]
        if not caught:
            raise RuntimeError(f"verify-coverage/beta3-rename/{step}: the mutation was not caught")
        print(f"verify-coverage/beta3-rename/{step}: caught — {caught[0][:150]}")

    # P5-301 — the 372 reference counted properties the ambient owner unlocked, each named. The denominator is
    # enumerated from the pre-change baseline by refusal reason, so it cannot shrink to agree with the new report.
    owner_problems = refcounted_property_problems(report)
    if owner_problems:
        raise RuntimeError("verify-coverage/refcounted-property: " + "; ".join(owner_problems[:4]))
    print(f"verify-coverage/refcounted-property: {REFCOUNTED_PROPERTY_TOTAL} reference counted properties read "
          f"through the ambient owner; propertiesGenerated={report['totals']['propertiesGenerated']} "
          f"propertiesSkipped={report['totals']['propertiesSkipped']}")
    evidence["refcountedProperty"] = {"unlocked": REFCOUNTED_PROPERTY_TOTAL,
                                      "reads": dict(REFCOUNTED_PROPERTY_READS),
                                      "propertiesGenerated": report["totals"]["propertiesGenerated"],
                                      "propertiesSkipped": report["totals"]["propertiesSkipped"]}
    for step, mutate, expected in (
        ("refused-again", lambda r: _accessor_member(r, "CollisionShape2D", "shape").update(
            status="skipped", reason="type Shape2D is reference counted: the Variant path keeps no reference",
            kotlin=None),
         "expected the owner read"),
        ("element-widened", lambda r: _accessor_member(r, "Shortcut", "events").update(
            kotlin="var Shortcut.events: List<Any?>"),
         "expected the owner read to answer List<InputEvent?>"),
        # The last key in sorted order: a gate that sampled the head of the list would miss this one.
        ("last-unlocked", lambda r: _accessor_member(r, "XRServer", "primary_interface").update(
            status="skipped", reason="type XRInterface is reference counted: the Variant path keeps no reference",
            kotlin=None),
         "expected the owner read"),
        ("dropped-property", lambda r: _drop_property(r, "AnimatedSprite2D", "sprite_frames"),
         "no longer lists the unlocked property"),
        # The bucket is empty after P5-301, so a before/after run cannot prove the gate reads it. Putting an
        # unrelated property back into it can.
        ("refusal-bucket-returns", lambda r: _accessor_member(r, "Label", "text").update(
            status="skipped", reason="type Texture2D is reference counted: the Variant path keeps no reference",
            kotlin=None),
         "still refused for ownership"),
        ("totals-drift", lambda r: r["totals"].update(
            propertiesGenerated=r["totals"]["propertiesGenerated"] - 1),
         "totals.propertiesGenerated is"),
    ):
        mutated = json.loads(json.dumps(report))
        mutate(mutated)
        caught = [problem for problem in refcounted_property_problems(mutated) if expected in problem]
        if not caught:
            raise RuntimeError(f"verify-coverage/refcounted-property/{step}: the mutation was not caught")
        print(f"verify-coverage/refcounted-property/{step}: caught — {caught[0][:150]}")

    # The lease lives in the emitted bytes, not in the report, so a report mutation cannot reach it. These two edit
    # the generated source and are restored afterwards.
    collider = GENERATED_API / "engine-collisionshape2d.kt"
    collider_bytes = collider.read_bytes()
    shape_read = ('EngineCall.ownedRef(godot.binding.ScriptOwner.require(), instanceId, '
                  '"CollisionShape2D", "get_shape"')
    try:
        for step, replacement, expected in (
            ("owner-dropped",
             'EngineCall.ownedRef(this, instanceId, "CollisionShape2D", "get_shape"',
             "takes no lease for the ambient owner"),
            ("read-rerouted",
             'EngineCall.ownedRefList(godot.binding.ScriptOwner.require(), "Shape2D", instanceId, '
             '"CollisionShape2D", "get_shape"',
             "properties read through ownedRef, expected 344"),
        ):
            text = collider_bytes.decode()
            if shape_read not in text:
                raise RuntimeError(f"verify-coverage/refcounted-property/{step}: {collider.name} no longer reads "
                                   f"the shape property through the ambient owner, so the negative has nothing "
                                   f"to mutate")
            collider.write_text(text.replace(shape_read, replacement, 1))
            caught = [problem for problem in refcounted_property_problems(report) if expected in problem]
            if not caught:
                raise RuntimeError(f"verify-coverage/refcounted-property/{step}: the mutation was not caught")
            print(f"verify-coverage/refcounted-property/{step}: caught — {caught[0][:150]}")
            collider.write_bytes(collider_bytes)
    finally:
        collider.write_bytes(collider_bytes)

    # P5-302 — the four callable/object properties P5-301 left refused, each named with the channel its read takes.
    # The denominator is enumerated from the P5-301 after-report by refusal reason, so it cannot shrink to agree.
    co_problems = callable_object_property_problems(report)
    if co_problems:
        raise RuntimeError("verify-coverage/callable-object-property: " + "; ".join(co_problems[:4]))
    print(f"verify-coverage/callable-object-property: {CALLABLE_OBJECT_PROPERTY_TOTAL} callable/object properties read "
          f"through the ambient owner (heldCallable={CALLABLE_OBJECT_PROPERTY_READS['heldCallable']}, "
          f"ownedObject={CALLABLE_OBJECT_PROPERTY_READS['ownedObject']})")
    evidence["callableObjectProperty"] = {"unlocked": CALLABLE_OBJECT_PROPERTY_TOTAL,
                                          "reads": dict(CALLABLE_OBJECT_PROPERTY_READS)}
    for step, mutate, expected in (
        ("refused-again", lambda r: _accessor_member(r, "SceneMultiplayer", "auth_callback").update(
            status="skipped", reason="type Callable", kotlin=None),
         "expected the owner read"),
        ("callable-widened", lambda r: _accessor_member(r, "MultiplayerSpawner", "spawn_function").update(
            kotlin="var MultiplayerSpawner.spawnFunction: Any?"),
         "expected 'var MultiplayerSpawner.spawnFunction: godot.scripting.Callable?'"),
        # The last key in sorted order: a gate that sampled the head of the list would miss this one.
        ("collider-readonly-lost", lambda r: _accessor_member(r, "PhysicsIntersectRayResult3D", "collider").update(
            kotlin="var PhysicsIntersectRayResult3D.collider: godot.scripting.GodotObject?"),
         "expected 'val PhysicsIntersectRayResult3D.collider: godot.scripting.GodotObject?'"),
        ("dropped-property", lambda r: _drop_property(r, "PhysicsIntersectRayResult2D", "collider"),
         "no longer lists the unlocked property"),
        # The bucket is empty after P5-302, so a before/after run cannot prove the gate reads it. Putting an
        # unrelated property back into it can.
        ("refusal-bucket-returns", lambda r: _accessor_member(r, "Label", "text").update(
            status="skipped", reason="type Callable", kotlin=None),
         "still refused"),
    ):
        mutated = json.loads(json.dumps(report))
        mutate(mutated)
        caught = [problem for problem in callable_object_property_problems(mutated) if expected in problem]
        if not caught:
            raise RuntimeError(f"verify-coverage/callable-object-property/{step}: the mutation was not caught")
        print(f"verify-coverage/callable-object-property/{step}: caught — {caught[0][:150]}")

    # The channel lives in the emitted bytes, not in the report, so a report mutation cannot reach it. These two
    # edit the generated source and are restored afterwards: dropping the ambient owner, and rerouting an Object
    # read through the reference counted `ownedRef` lease instead of `ownedObject`.
    spawner = GENERATED_API / "engine-multiplayerspawner.kt"
    spawner_bytes = spawner.read_bytes()
    callable_read = ('EngineCall.heldCallable(godot.binding.ScriptOwner.require(), instanceId, '
                     '"MultiplayerSpawner", "get_spawn_function"')
    result2d = GENERATED_API / "engine-physicsintersectrayresult2d.kt"
    result2d_bytes = result2d.read_bytes()
    object_read = ('EngineCall.ownedObject(godot.binding.ScriptOwner.require(), instanceId, '
                   '"PhysicsIntersectRayResult2D", "get_collider"')
    try:
        for step, path, original, needle, replacement, expected in (
            ("owner-dropped", spawner, spawner_bytes, callable_read,
             'EngineCall.heldCallable(this, instanceId, "MultiplayerSpawner", "get_spawn_function"',
             "takes no lease for the ambient owner"),
            ("read-rerouted", result2d, result2d_bytes, object_read,
             'EngineCall.ownedRef(godot.binding.ScriptOwner.require(), instanceId, '
             '"PhysicsIntersectRayResult2D", "get_collider"',
             "expected ownedObject"),
        ):
            text = original.decode()
            if needle not in text:
                raise RuntimeError(f"verify-coverage/callable-object-property/{step}: {path.name} no longer reads "
                                   f"through the ambient owner, so the negative has nothing to mutate")
            path.write_text(text.replace(needle, replacement, 1))
            caught = [problem for problem in callable_object_property_problems(report) if expected in problem]
            if not caught:
                raise RuntimeError(f"verify-coverage/callable-object-property/{step}: the mutation was not caught")
            print(f"verify-coverage/callable-object-property/{step}: caught — {caught[0][:150]}")
            path.write_bytes(original)
    finally:
        spawner.write_bytes(spawner_bytes)
        result2d.write_bytes(result2d_bytes)

    # P5-332 — the 166 typed-array answers that now declare their element, each named with the reader its emitted
    # bytes must take. The denominator is the before/after declaration delta, so it cannot shrink to agree.
    ta_problems = typed_array_member_problems(report)
    if ta_problems:
        raise RuntimeError("verify-coverage/typed-array-element: " + "; ".join(ta_problems[:4]))
    print(f"verify-coverage/typed-array-element: {TYPED_ARRAY_MEMBER_TOTAL} typed-array answers declare their element "
          f"({TYPED_ARRAY_PROPERTY_TOTAL} properties, typedArray={TYPED_ARRAY_READS['typedArray']}, "
          f"typedArrayRows={TYPED_ARRAY_READS['typedArrayRows']}, "
          f"typedArrayAnyRows={TYPED_ARRAY_READS['typedArrayAnyRows']})")
    evidence["typedArrayElement"] = {"members": TYPED_ARRAY_MEMBER_TOTAL, "properties": TYPED_ARRAY_PROPERTY_TOTAL,
                                     "reads": dict(TYPED_ARRAY_READS)}
    for step, mutate, expected in (
        ("erased-again", lambda r: _accessor_member(r, "CodeEdit", "line_length_guidelines").update(
            kotlin="var CodeEdit.lineLengthGuidelines: List<Any?>"),
         "expected 'var CodeEdit.lineLengthGuidelines: List<Long>'"),
        ("wrong-element", lambda r: _accessor_member(r, "GridMap", "get_used_cells", kind="method").update(
            kotlin="fun GridMap.getUsedCells(): List<godot.scripting.Vector2i>"),
         "expected 'fun GridMap.getUsedCells(): List<godot.scripting.Vector3i>'"),
        ("unnamed-moved", lambda r: _accessor_member(r, "Label", "text").update(kotlin="var Label.text: String?"),
         "changed declaration but P5-332 does not name it"),
        ("dropped-member", lambda r: _drop_property(r, "CodeEdit", "code_completion_prefixes"),
         "no longer lists the typed-array member"),
        ("refused-again", lambda r: _accessor_member(r, "XRServer", "get_interfaces", kind="method").update(
            status="skipped", reason="type Array", kotlin=None),
         "expected the typed element read"),
        # The last key in sorted order: a gate that sampled the head of the list would miss this one.
        ("last-key-erased", lambda r: _accessor_member(r, "XRServer", "get_interfaces", kind="method").update(
            kotlin="fun XRServer.getInterfaces(): List<Any?>"),
         "expected 'fun XRServer.getInterfaces(): List<Map<String, Any?>>'"),
        # A beta3 mover that declares something other than the pinned spelling stops being exempted and stays in
        # the moved set, so the totals catch it. (A pure revert to the baseline spelling drops out of the moved
        # set entirely — that case is caught by the beta3-rename pin instead.)
        ("renamed-widened", lambda r: _accessor_member(r, "Trail3D", "get_material_mode", kind="method").update(
            kotlin="fun Trail3D.getMaterialMode(): Int"),
         "167 members changed declaration, expected 166"),
    ):
        mutated = json.loads(json.dumps(report))
        mutate(mutated)
        caught = [problem for problem in typed_array_member_problems(mutated) if expected in problem]
        if not caught:
            raise RuntimeError(f"verify-coverage/typed-array-element/{step}: the mutation was not caught")
        print(f"verify-coverage/typed-array-element/{step}: caught — {caught[0][:150]}")

    # The reader lives in the emitted bytes, not in the report, so a report mutation cannot reach it. These two edit
    # the generated source and are restored afterwards: routing a value element back through the plain erased read,
    # and dropping a packed row's per-element check while keeping its list shape. Each needle carries the method's
    # declaration line because the same engine read is also emitted as the property getter, and that twin is not
    # always one of the named 166 — mutating it would leave the checked site untouched.
    query2d = GENERATED_API / "engine-physicsrayqueryparameters2d.kt"
    query2d_bytes = query2d.read_bytes()
    rid_read = ('fun getExclude(): List<godot.scripting.RID> =\n        '
                'EngineCall.typedArray<godot.scripting.RID>(instanceId, '
                '"PhysicsRayQueryParameters2D", "get_exclude"')
    gltf_state = GENERATED_API / "engine-gltfstate.kt"
    gltf_state_bytes = gltf_state.read_bytes()
    row_read = ('fun getBuffers(): List<List<Long>> =\n        '
                'EngineCall.typedArrayRows<Long>(instanceId, "GLTFState", "get_buffers"')
    try:
        for step, path, original, needle, replacement, expected in (
            ("read-rerouted", query2d, query2d_bytes, rid_read,
             'fun getExclude(): List<godot.scripting.RID> =\n        '
             'EngineCall.array(instanceId, "PhysicsRayQueryParameters2D", "get_exclude"',
             "the read calls 'array', expected typedArray"),
            ("row-check-dropped", gltf_state, gltf_state_bytes, row_read,
             'fun getBuffers(): List<List<Long>> =\n        '
             'EngineCall.typedArrayAnyRows(instanceId, "GLTFState", "get_buffers"',
             "expected typedArrayRows"),
        ):
            text = original.decode()
            hits = text.count(needle)
            if hits != 1:
                raise RuntimeError(f"verify-coverage/typed-array-element/{step}: {path.name} spells the checked read "
                                   f"{hits} time(s), expected exactly 1, so the negative cannot name its site")
            path.write_text(text.replace(needle, replacement, 1))
            caught = [problem for problem in typed_array_member_problems(report) if expected in problem]
            if not caught:
                raise RuntimeError(f"verify-coverage/typed-array-element/{step}: the mutation was not caught")
            print(f"verify-coverage/typed-array-element/{step}: caught — {caught[0][:150]}")
            path.write_bytes(original)
    finally:
        query2d.write_bytes(query2d_bytes)
        gltf_state.write_bytes(gltf_state_bytes)

    # P5-301 — the ambient owner has to be mounted at every boundary that runs the author's code, including the ones
    # no probe can reach. Each enumerated site gets its own negative in the real source: the mount naming it is
    # renamed to the wrong owner, which proves the gate reads that site rather than a neighbour that also matches.
    mount_problems = owner_mount_problems(ROOT)
    if mount_problems:
        raise RuntimeError("verify-coverage/owner-mount: " + "; ".join(mount_problems[:4]))
    boundary_count = sum(rule[4] for rule in OWNER_BOUNDARIES)
    print(f"verify-coverage/owner-mount: {boundary_count} user-code boundaries mount the ambient owner")
    evidence["ownerMount"] = {"boundaries": boundary_count,
                              "sites": [f"{rule[0]}/{rule[1]}" for rule in OWNER_BOUNDARIES]}
    native = BINDING / "src/nativeMain/kotlin/godot/binding"
    originals = {name: (native / name).read_bytes() for name in {rule[0] for rule in OWNER_BOUNDARIES}}
    try:
        for name, label, call, mount, occurrences in OWNER_BOUNDARIES:
            path = native / name
            wrong = ("ScriptOwner.withOwner(state.scriptUser)" if mount == "ScriptOwner.withOwner(null)"
                     else "ScriptOwner.withOwner(null)")
            for ordinal in range(occurrences):
                lines = originals[name].decode().splitlines(keepends=True)
                sites = [index for index, line in enumerate(lines) if call in line]
                target = next(index for index in range(max(0, sites[ordinal] - 3), sites[ordinal] + 1)
                              if mount in lines[index])
                lines[target] = lines[target].replace(mount, wrong, 1)
                path.write_text("".join(lines))
                caught = [problem for problem in owner_mount_problems(ROOT)
                          if f"{name}/{label}[{ordinal}]" in problem]
                if not caught:
                    raise RuntimeError(f"verify-coverage/owner-mount/{label}[{ordinal}]: the mutation was not caught")
                print(f"verify-coverage/owner-mount/{label}[{ordinal}]: caught — {caught[0][:150]}")
                path.write_bytes(originals[name])
        # A mount that encloses nothing enumerated, and a boundary that disappears: neither may pass unnoticed.
        for step, mutate, expected in (
            ("stray-mount", lambda text: text + "\nprivate fun strayMount() = ScriptOwner.withOwner(null) { }\n",
             "enclose an enumerated boundary"),
            ("boundary-dropped", lambda text: text.replace("state.snapshot()", "state.snapshotGone()", 1),
             "occurs 1 times, expected 2"),
        ):
            path = native / "KotlinScript.kt"
            path.write_text(mutate(originals["KotlinScript.kt"].decode()))
            caught = [problem for problem in owner_mount_problems(ROOT) if expected in problem]
            if not caught:
                raise RuntimeError(f"verify-coverage/owner-mount/{step}: the mutation was not caught")
            print(f"verify-coverage/owner-mount/{step}: caught — {caught[0][:150]}")
            path.write_bytes(originals["KotlinScript.kt"])
    finally:
        for name, data in originals.items():
            (native / name).write_bytes(data)

    report_bytes = COVERAGE_REPORT.read_bytes()
    timer = GENERATED_API / "engine-timer.kt"
    timer_bytes = timer.read_bytes()
    tables = BINDING / "godot-api.gradle.kts"
    tables_bytes = tables.read_bytes()
    tables_hash = hashlib.sha256(tables_bytes).hexdigest()
    negatives = []
    try:
        # 1. A generated source that no longer matches what was emitted. The four API_STATS counts are untouched by
        #    this edit, which is exactly why the digest is the check and not the counts.
        timer.write_text(timer_bytes.decode() + "// verify-coverage negative\n")
        _, problems = measured("edited-source")
        if not any("generated sources on disk digest to" in problem for problem in problems):
            raise RuntimeError(f"verify-coverage/edited-source: appending a comment to {timer.name} was not caught: "
                               f"{problems}")
        negatives.append(("edited-source", problems[0]))
        timer.write_bytes(timer_bytes)
        require("edited-source restored", measured("restore")[1])

        # 2. A summary number that no longer matches the member list beside it.
        edited = json.loads(report_bytes)
        edited["totals"]["methodsGenerated"] += 1
        COVERAGE_REPORT.write_text(json.dumps(edited, indent=2) + "\n")
        _, problems = measured("inflated-total")
        if not any("totals.methodsGenerated" in problem for problem in problems):
            raise RuntimeError(f"verify-coverage/inflated-total: +1 on totals.methodsGenerated was not caught: {problems}")
        negatives.append(("inflated-total", problems[0]))
        COVERAGE_REPORT.write_bytes(report_bytes)

        # 3. A member dropped from the list, leaving the summary describing something the list no longer contains.
        edited = json.loads(report_bytes)
        dropped = next(entry for entry in edited["classes"] if entry["name"] == "Timer")["members"].pop()
        COVERAGE_REPORT.write_text(json.dumps(edited, indent=2) + "\n")
        _, problems = measured("dropped-member")
        if not any("Timer" in problem for problem in problems):
            raise RuntimeError(f"verify-coverage/dropped-member: dropping {dropped['name']} was not caught: {problems}")
        negatives.append(("dropped-member", problems[0]))
        COVERAGE_REPORT.write_bytes(report_bytes)

        # 4. A report that is not JSON at all — the shape the emitter itself produced on the first run of this
        #    harness, when a prose field was written with Kotlin's `+` still in it.
        COVERAGE_REPORT.write_text(report_bytes.decode().replace('"classes"', '"classes" +', 1))
        try:
            measured("malformed")
        except RuntimeError as failure:
            negatives.append(("malformed", str(failure)))
        else:
            raise RuntimeError("verify-coverage/malformed: a report that is not valid JSON was read without complaint")
        COVERAGE_REPORT.write_bytes(report_bytes)

        # 5. A report the generator itself wrote inconsistently: one class emits a member and does not list it. This
        #    is the in-build half of the claim, so it has to fail the build rather than this command.
        spliced = tables_bytes.decode().replace(
            "            methodsGenerated++\n            members.add(\n"
            "                MemberReport(\"method\", method.name, signature, \"generated\", null, "
            "kotlinSignatureOf(generated)),\n            )",
            "            methodsGenerated++\n            if (className != \"Timer\") members.add(\n"
            "                MemberReport(\"method\", method.name, signature, \"generated\", null, "
            "kotlinSignatureOf(generated)),\n            )", 1)
        if spliced == tables_bytes.decode():
            raise RuntimeError("verify-coverage/unlisted-member: the splice point moved, so the negative did not run")
        tables.write_text(spliced)
        result = subprocess.run([str(BINDING / "gradlew"), "-p", str(BINDING), "--offline", "--console=plain",
                                 "generateEngineApi"], cwd=ROOT, env=java_env(), text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
        (LOGS / "coverage-generator-negative.log").write_text(result.stdout)
        if result.returncode == 0 or "does not describe this build" not in result.stdout:
            raise RuntimeError("verify-coverage/unlisted-member: a generator that emits a member and does not list "
                               "it still wrote its report; see logs/development/coverage-generator-negative.log")
        named = re.search(r"  - (the report lists \d+ generated method\(s\)[^\n]*)", result.stdout)
        negatives.append(("unlisted-member", named.group(1) if named else result.stdout.strip().splitlines()[-1]))
    finally:
        tables.write_bytes(tables_bytes)
        timer.write_bytes(timer_bytes)
        COVERAGE_REPORT.write_bytes(report_bytes)
        if hashlib.sha256(tables.read_bytes()).hexdigest() != tables_hash:
            raise RuntimeError("verify-coverage: godot-api.gradle.kts did not come back byte for byte")
    for step, problem in negatives:
        log.append(f"{step}: {problem}")
        print(f"verify-coverage/{step}: caught — {problem[:150]}")
    (LOGS / "coverage-negatives.log").write_text("\n".join(log) + "\n")

    # The generator splice rewrote build/generated, so put the tree back before anything else reads it.
    build()
    report, problems = measured("recovered")
    require("recovered", problems)
    recovered = {"input": report["manifest"]["input"], "generated": report["manifest"]["generated"]}
    if recovered != {"input": evidence["baseline"]["input"], "generated": evidence["baseline"]["generated"]}:
        raise RuntimeError(f"verify-coverage: recovery did not return the manifest to {evidence['baseline']} "
                           f"but to {recovered}")
    evidence["negatives"] = [{"step": step, "problem": problem} for step, problem in negatives]
    evidence["recovered"] = recovered

    # …and the product half: the running binary states the digest of the sources it was built from, which
    # `validate_scene_output` compares with the report field by field, `manifest=` included.
    run_scene("api_probe", "coverage-api-probe", expected="API_RESULT failures=0")
    printed = re.search(r"API_STATS=classes=(\d+) methods=(\d+) properties=(\d+) skipped=(\d+) manifest=([0-9a-f]{16})",
                        (LOGS / "coverage-api-probe.log").read_text())
    if printed is None or printed.group(5) != report["manifest"]["generated"][:16]:
        raise RuntimeError(f"verify-coverage: the product printed {printed and printed.group(0)} but the report "
                           f"records manifest {report['manifest']['generated'][:16]}")
    evidence["product"] = printed.group(0)
    print(f"verify-coverage/product: the binary states {printed.group(0)}")
    (LOGS / "coverage-evidence.json").write_text(json.dumps(evidence, indent=2) + "\n")


def virtual_census_problems(census):
    """Every claim in `logs/development/api-virtual-census.json` re-derived from the engine source on disk."""
    from parity.api_virtual_census import REVIEWED_MEMBER_CALLS

    problems = []
    if sum(census["buckets"].values()) != census["denominator"]:
        problems.append(f"the buckets hold {sum(census['buckets'].values())} of {census['denominator']} members")
    if census["buckets"] != VIRTUAL_CENSUS_BASELINE["buckets"]:
        problems.append(f"the split moved: {census['buckets']} against the pinned "
                        f"{VIRTUAL_CENSUS_BASELINE['buckets']} — re-derive the work list, then re-pin")
    if census["triggerableDistinctNames"] != VIRTUAL_CENSUS_BASELINE["triggerableDistinctNames"]:
        problems.append(f"{census['triggerableDistinctNames']} distinct triggerable names against the pinned "
                        f"{VIRTUAL_CENSUS_BASELINE['triggerableDistinctNames']}")
    if census["productReachableDistinctNames"] != VIRTUAL_CENSUS_BASELINE["productReachableDistinctNames"]:
        problems.append(f"a product can reach {census['productReachableDistinctNames']} of them against the pinned "
                        f"{VIRTUAL_CENSUS_BASELINE['productReachableDistinctNames']}")
    if census["bindsOutsideBindMethods"]:
        problems.append(f"{census['bindsOutsideBindMethods']} GDVIRTUAL_BIND line(s) sit outside any _bind_methods() "
                        "body, so their binder was guessed")
    if json.loads((ROOT / "tools.lock.json").read_text())["engine_commit"] != census["engineCommit"]:
        problems.append(f"the census describes {census['engineCommit'][:9]} but the lock pins a different commit")
    lines, unread = {}, []

    def engine_line(where):
        """One line of the pinned engine source, or `""` when the file is gone (that is recorded, not skipped)."""
        path, _, number = where.rpartition(":")
        if path not in lines:
            source = ENGINE_SOURCE / path
            lines[path] = source.read_text(errors="replace").splitlines() if source.is_file() else None
        held = lines[path]
        if held is None:
            unread.append(where)
            return ""
        if not 0 < int(number) <= len(held):
            problems.append(f"{where} is past the end of {path}")
            return ""
        return held[int(number) - 1]

    for row in census["members"]:
        if not row["bucket"].startswith("engine-calls-it"):
            continue
        if not row["callers"]:
            problems.append(f"{row['class']}.{row['method']}: no caller cited")
            continue
        for caller in row["callers"]:
            cited = engine_line(caller)
            if cited and not re.search(rf"GDVIRTUAL_CALL(?:_PTR)?\(\s*(?:[^,()]+,\s*)?{row['method']}\s*[,)]", cited):
                problems.append(f"{row['class']}.{row['method']}: {caller} is not a call site for it")
        # Leaving the product bucket is a claim about the engine's own call graph, so both halves of the citation are
        # read back: the line that calls the function holding the `GDVIRTUAL_CALL`, and the line that gates it. A row
        # that says `is_editor_hint()` without naming the branch, or a branch line that does not read the flag, is a
        # demotion nobody checked — which is the only way this file can quietly understate coverage.
        for entry in row.get("notProductBecause") or []:
            holder = entry.get("holder")
            if holder:
                method = holder.partition("::")[2]
                count = entry.get("nameOwnerCount")
                if type(count) is not int or count < 1 or entry.get("nameShared") is not (count > 1):
                    problems.append(f"{row['class']}.{row['method']}: invalid holder ownership metadata for {holder}")
                reviewed = REVIEWED_MEMBER_CALLS.get(holder)
                expected = [reviewed[0]] if reviewed else []
                if entry.get("verifiedCallers") != expected or any(where not in entry["callers"] for where in expected):
                    problems.append(f"{row['class']}.{row['method']}: unverified receiver citation for {holder}")
                if reviewed:
                    call, declaration, receiver, invocation = reviewed
                    if receiver not in engine_line(declaration) or invocation not in engine_line(call):
                        problems.append(f"{row['class']}.{row['method']}: receiver proof changed for {holder}")
                for where in entry["callers"]:
                    cited = engine_line(where)
                    if cited and not re.search(rf"(?:->|\.)\s*{method}\s*\(|\b{method}\s*\(", cited):
                        problems.append(f"{row['class']}.{row['method']}: {where} does not call {holder}")
            if entry.get("hintAt") and "is_editor_hint" not in engine_line(entry["hintAt"]):
                problems.append(f"{row['class']}.{row['method']}: {entry['hintAt']} is not an "
                                "`is_editor_hint()` branch")
            # P5-348b: a `#if` citation used to be prose nobody re-read, and the renderer had dropped the directive
            # kind, so six `#ifndef DISABLE_DEPRECATED` sites read as `#if DISABLE_DEPRECATED` and left the product
            # bucket. Each clause is now tied to the directive line it came from and re-rendered from the engine.
            if (guard := entry.get("guard")) is not None:
                clauses = [clause.strip() for clause in guard.split(" && ")]
                cited = entry.get("guardAt") or []
                if len(clauses) != len(cited):
                    problems.append(f"{row['class']}.{row['method']}: the guard `{guard}` has {len(clauses)} "
                                    f"clause(s) against {len(cited)} directive line(s)")
                for clause, where in zip(clauses, cited):
                    rendered = directive_clause(engine_line(where))
                    if rendered is None:
                        problems.append(f"{row['class']}.{row['method']}: {where} is not a `#if`-style directive")
                    elif rendered != clause:
                        problems.append(f"{row['class']}.{row['method']}: {where} reads {rendered} but the row "
                                        f"records `{clause}`")
                if clauses and all(clause in DEFAULT_ON_GUARD_CLAUSES for clause in clauses):
                    problems.append(f"{row['class']}.{row['method']}: demoted by `#if {guard}`, which every default "
                                    "product build compiles in")
        if row["bucket"] == "engine-calls-it-editor-hint-only" and \
                not any(entry.get("hintAt") for entry in row["notProductBecause"]):
            problems.append(f"{row['class']}.{row['method']}: the runtime-flag bucket needs a line that reads "
                            "`is_editor_hint()`")
    if unread:
        problems.append(f"cited callers missing from {ENGINE_SOURCE}: {', '.join(sorted(set(unread))[:3])}")
    return problems


def verify_virtual_census():
    """P5-342 — the `virtual (an override, not a call)` denominator split into lists that recompute from the engine.

    The coverage report skips one member per inherited virtual because the *engine*, not the wrapper, is the caller.
    That skip used to be a single number, so matrix 1.x/5.x's "pick what a current platform can trigger and cite the
    caller" had no work list under it. `parity/api_virtual_census.py` reads `GDVIRTUAL_BIND`/`GDVIRTUAL_CALL` out of
    the pinned engine tree and says, per member, whether anything asks for the override and where.

    This gate re-runs it, pins the split, and then reads the cited caller lines back out of the engine — a row whose
    file:line does not actually contain `GDVIRTUAL_CALL(<name>` is a fabrication, not evidence. The negatives mutate a
    loaded copy in memory, so they prove those branches run rather than passing on a self-consistent file.
    """
    execute([sys.executable, "parity/api_virtual_census.py", "--engine", str(ENGINE_SOURCE), "--write"],
            "virtual-census", timeout=900)
    census = json.loads(VIRTUAL_CENSUS.read_text())
    problems = virtual_census_problems(census)
    if problems:
        raise RuntimeError("verify-virtual-census: " + "; ".join(problems[:4]))
    print(f"verify-virtual-census: {census['denominator']} skipped virtual(s) placed by "
          f"{census['engineCommit'][:9]} in {len(census['members'])} rows; "
          + ", ".join(f"{bucket}={count}" for bucket, count in sorted(census["buckets"].items())) +
          f"; {census['triggerableDistinctNames']} distinct names, {census['productReachableDistinctNames']} of them "
          f"reachable from a product, {census['triggerableOverriddenInAProbe']} answered by a probe")

    first = next(row for row in census["members"] if row["bucket"] == "engine-calls-it")
    hinted = next((row for row in census["members"]
                   if any(entry.get("hintAt") for entry in row.get("notProductBecause") or [])), None)
    if hinted is None:
        raise RuntimeError("verify-virtual-census: no row cites the runtime editor flag, so the branch checks below "
                           "would pass without ever running")

    def copy_of(target, change):
        return {**census, "members": [{**target, **change(target)} if row is target else row
                                      for row in census["members"]]}

    def relabel_hints(row, **fields):
        """`row` with only the flag-citing entries rewritten, so a mutation cannot dodge itself."""
        return {"notProductBecause": [{**entry, **{name: pick(entry) for name, pick in fields.items()}}
                                      if entry.get("hintAt") else entry for entry in row["notProductBecause"]]}

    caption = next(row for row in census["members"]
                   if row["class"] == "AnimationNode" and row["method"] == "_get_caption")
    caption_evidence = next(entry for entry in caption["notProductBecause"]
                            if entry.get("holder") == "AnimationNode::get_caption")
    if not caption_evidence["nameShared"] or len(caption_evidence["verifiedCallers"]) != 1:
        raise RuntimeError("verify-virtual-census: AnimationNode caption must identify the shared name and verified caller")
    wrong_receiver = copy_of(caption, lambda row: {
        "notProductBecause": [{**entry, "verifiedCallers": [
            "modules/visual_shader/editor/visual_shader_editor_plugin.cpp:1053"
        ]} if entry.get("holder") == "AnimationNode::get_caption" else entry
            for entry in row["notProductBecause"]]
    })
    if not any("unverified receiver citation for AnimationNode::get_caption" in problem
               for problem in virtual_census_problems(wrong_receiver)):
        raise RuntimeError("verify-virtual-census: a VisualShaderNode call passed as AnimationNode evidence")
    print("verify-virtual-census/wrong-receiver: caught VisualShaderNode call attributed to AnimationNode")

    published = re.findall(r"(?m)^\| Reviewed caller \| (\w+::\w+) \| ([\w./]+:\d+) \|$",
                           (ROOT / "docs/API_SURFACE.md").read_text())
    reviewed = {(entry["holder"], where) for row in census["members"]
                for entry in row.get("notProductBecause", [])
                for where in entry.get("verifiedCallers", [])}
    if len(published) != len(reviewed) or set(published) != reviewed:
        raise RuntimeError("verify-virtual-census: API_SURFACE reviewed citations differ from verified engine calls")

    def with_guard(row, guard, at):
        """`row` plus one guard-citing demotion over `at`, the directive lines the claim rests on.

        P5-348b's sense fix left no row in this tree demoted by a `#if`, so the branch is driven the same way the
        runtime-flag branch is: a real engine line and the clause the census would render from it.
        """
        site = row["callers"][0]
        return {"notProductBecause": list(row.get("notProductBecause") or []) +
                [{"at": site, "guard": guard, "guardAt": list(at),
                  "why": f"{site} sits under `#if {guard}` (directives {', '.join(at)})"}]}

    # The three guard mutations below and the control after them all hang off one row that has call sites to cite.
    guarded = next(row for row in census["members"]
                   if row["bucket"] == "engine-calls-it-editor-or-module-only" and row["callers"])
    DEPRECATED_OPEN = "scene/3d/skeleton_modifier_3d.cpp:138"  # `#ifndef DISABLE_DEPRECATED`
    DEPRECATED_CALL = "scene/3d/skeleton_modifier_3d.cpp:139"  # the guarded `GDVIRTUAL_CALL`, ordinary code
    EDITOR_OPEN = "scene/animation/animation_tree.cpp:519"  # `#ifdef TOOLS_ENABLED`

    for step, mutated, needle in (
        # A cited caller that says something else: the row is the whole evidence, so this has to be caught.
        ("caller-not-a-call", copy_of(first, change=lambda row: {"callers": ["scene/main/node.cpp:1"]}),
         f"{first['class']}.{first['method']}: scene/main/node.cpp:1 is not a call site"),
        ("caller-missing", copy_of(first, change=lambda row: {"callers": ["scene/main/not_a_file.cpp:1"]}),
         "cited callers missing from"),
        # P5-346 put a second gate kind in the buckets, and it cites two engine lines: the call of the function
        # holding the `GDVIRTUAL_CALL` and the branch that gates it. For `Container._get_allowed_size_flags_horizontal`
        # those are `scene/gui/control.cpp:647` (reads the getter, not the flag) and `:642` (reads the flag, not the
        # getter), so each one swapped for the other's line, or for a line that calls nothing, has to refuse.
        ("flag-line-not-the-flag", copy_of(hinted, change=lambda row: relabel_hints(
            row, hintAt=lambda entry: entry["callers"][0])), "is not an `is_editor_hint()` branch"),
        ("caller-not-the-holder", copy_of(hinted, change=lambda row: relabel_hints(
            row, callers=lambda entry: ["scene/main/node.cpp:1"])), "does not call"),
        ("flag-bucket-without-a-branch", copy_of(hinted, change=lambda row: {
            "notProductBecause": [{key: value for key, value in entry.items() if key != "hintAt"}
                                  for entry in row["notProductBecause"]]}), "the runtime-flag bucket needs a line"),
        # P5-348b is the same argument about the third gate shape, `#if`. Nothing in this tree is demoted by a guard
        # any more, so each claim below is injected over a real directive line: a branch the ordinary build compiles
        # in may not move a row, a citation has to point at a directive, and the clause has to be what that line says.
        ("guard-demoting-a-live-branch", copy_of(guarded, change=lambda row: with_guard(
            row, "!defined(DISABLE_DEPRECATED)", [DEPRECATED_OPEN])),
         "demoted by `#if !defined(DISABLE_DEPRECATED)`"),
        ("guard-line-not-a-directive", copy_of(guarded, change=lambda row: with_guard(
            row, "!defined(DISABLE_DEPRECATED)", [DEPRECATED_OPEN.replace(":138", ":139")])),
         "is not a `#if`-style directive"),
        ("guard-clause-not-the-line", copy_of(guarded, change=lambda row: with_guard(
            row, "DISABLE_DEPRECATED", [DEPRECATED_OPEN])),
         "but the row records"),
    ):
        caught = [problem for problem in virtual_census_problems(mutated) if needle in problem]
        if not caught:
            raise RuntimeError(f"verify-virtual-census/{step}: the mutation was not caught")
        print(f"verify-virtual-census/{step}: caught — {caught[0][:150]}")
    # … and a citation of a guard that really does need a matching build has to pass, or the three refusals above
    # prove nothing but an appetite for refusing.
    control = virtual_census_problems(copy_of(guarded, change=lambda row: with_guard(
        row, "defined(TOOLS_ENABLED)", [EDITOR_OPEN])))
    named = [problem for problem in control if problem.startswith(f"{guarded['class']}.{guarded['method']}")]
    if named:
        raise RuntimeError(f"verify-virtual-census/guard-control: an editor-only `#ifdef` was refused: {named[0]}")
    print(f"verify-virtual-census/guard-control: {EDITOR_OPEN} cites itself as `defined(TOOLS_ENABLED)` and stays "
          "demoted, so the guard checks above are not refusing every `#if`")
    # The bucket counts are the work list, so a silent move has to read as a decision rather than a re-pin.
    shifted = {**census, "buckets": {**census["buckets"],
                                     "engine-calls-it": census["buckets"]["engine-calls-it"] - 1}}
    caught = [problem for problem in virtual_census_problems(shifted) if "the split moved" in problem]
    if not caught:
        raise RuntimeError("verify-virtual-census/split-moved: the mutation was not caught")
    print(f"verify-virtual-census/split-moved: caught — {caught[0][:150]}")
    (LOGS / "virtual-census-evidence.json").write_text(json.dumps(
        {"engineCommit": census["engineCommit"], "dumpVersion": census["dumpVersion"],
         "denominator": census["denominator"], "buckets": census["buckets"],
         "triggerableDistinctNames": census["triggerableDistinctNames"],
         "productReachableDistinctNames": census["productReachableDistinctNames"],
         "triggerableNamedInAProbe": census["triggerableNamedInAProbe"],
         "triggerableOverriddenInAProbe": census["triggerableOverriddenInAProbe"],
         "namedButNotOverriddenInAProbe": census["namedButNotOverriddenInAProbe"],
         "demoted": [{"class": row["class"], "method": row["method"], "bucket": row["bucket"],
                      "because": [entry["why"] for entry in row["notProductBecause"]],
                      "verifiedMemberCalls": sorted({where for entry in row["notProductBecause"]
                                                     for where in entry.get("verifiedCallers", [])})}
                     for row in census["members"] if row.get("notProductBecause")]},
        indent=1) + "\n")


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


# --------------------------------------------------------------------------- B7a: rebuilding with the editor open
#
# `verify-rebuild` above answers "does a recompile change what the *next* Godot process runs?" and it can only
# answer that by starting processes one at a time — every run there has no editor open. Matrix 4.5 asks the other
# question: what does a developer who leaves the editor open actually get? Measured on this machine, the pipeline
# has two shapes with opposite outcomes, so this pass proves both and ships the one that is safe:
#
#  * the in-place shape. `deployDebugMacos` is a Gradle `Copy`: it opens the destination and rewrites its bytes.
#    Nothing refuses that write while a Godot process maps the file — no `ETXTBSY`, same inode, exit 0, and the
#    running editor prints nothing. What the write leaves behind is a path the *next* process cannot map: dyld
#    dies in the page validator (`EXC_BAD_ACCESS` / `SIGKILL (Code Signature Invalid)` /
#    `termination {namespace: "CODESIGNING", indicator: "Invalid Page"}`) before any script runs. That is the
#    hazard `build()`'s `lsof` guard protects, and phase 5 reproduces it rather than asserting it.
#  * the staged shape. Link, copy the sources, then publish the library through `os.replace`: the running editor
#    keeps the inode it mapped, the path gets a new one, and the next process answers the new code.
#
# Between them sits the mixed state the developer lives through while the rename happens: the `.kt` on disk is
# the new generation and the machine code in every live process is the old one. Nothing migrates — the new method
# stays unreachable, the new script path stays on disk yet unresolvable (B6b: `_exists` answers from the registry
# compiled into the binary), and the live instance keeps counting on its own fields. The driver that says so with
# its own samples is `scene/editor_rebuild_probe.gd`; 运行态迁移 and 机器码换代 are separate cells in 4.6 because
# this pass shows that neither happens.

LATE_PROBE_SOURCE = """// B7a's second-generation script. `dev.py verify-editor-rebuild` writes this file, deploys it, and removes it
// again: it exists to be the thing the *old* mapped image has no registry entry for while the new one has.
package test.project

import godot.scripting.Node2D

class LateProbe : Node2D() {
    fun kotlin_late_ping(): String = "late-from-late-probe"

    fun kotlin_state(): String = "script=LateProbe"
}
"""


def resident_editor(name, *, timeout=120):
    """Start a headless editor that stays open, and wait until it has the deployed library mapped.

    This is the process a developer leaves running; `--headless` only takes away the window, not the mapping. The
    wait is on the inode rather than on `lsof -t <path>` because the file the editor maps is what the later phases
    reason about, and the path is a name that can be swapped out from under it.
    """
    log = LOGS / (name + ".log")
    LOGS.mkdir(parents=True, exist_ok=True)
    handle = log.open("w")
    reset_editor_session()
    process = subprocess.Popen([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT)],
                               cwd=str(ROOT), stdout=handle, stderr=subprocess.STDOUT, env=with_test_opener(None))
    deadline = time.time() + timeout
    while time.time() < deadline:
        if process.poll() is not None:
            handle.close()
            raise RuntimeError(f"{name}: the editor exited with {process.returncode} before mapping the library; "
                               f"see {log}")
        if DEPLOYED.stat().st_ino in mapped_inodes(process.pid):
            return process, handle, log
        time.sleep(0.5)
    process.kill()
    handle.close()
    raise RuntimeError(f"{name}: no editor mapped {DEPLOYED} within {timeout} s; see {log}")


def close_editor(live):
    """Terminate a resident editor and say how many lines and how many errors it left behind."""
    process, handle, log = live
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
    handle.close()
    text = log.read_text()
    return {"pid": process.pid, "exit": process.returncode, "lines": len(text.splitlines()),
            "error_lines": sum(1 for line in text.splitlines() if DIAGNOSTIC_MARKER.search(line)),
            "library_complaints": [line for line in text.splitlines() if LIB_NAME in line][:4]}


def run_scene_live(scene, name, *, env, at_ready, timeout=180, quit_after=1200):
    """Run `scene` in a live Godot process and call `at_ready` while that process is still ticking.

    The handoff is a file, not the child's stdout: Godot's `print` goes through a stream that is fully buffered
    whenever stdout is not a terminal, so reading the pipe would deliver the first sample only after the process
    had already exited — the mid-run deploy would then land after the run and prove nothing. The scene writes
    `GODOT_KOTLIN_REBUILD_READY` itself, and its output goes to a log file rather than a pipe, which also removes
    the other classic failure here: mixing `readline()` with `communicate()` on one pipe discards whatever the
    child had already buffered, which made an earlier measurement of this shape report exit 0 with no child
    output at all. `--quit-after` is lifted above the scene's own frame budget so `probe_result.finish`'s closing
    frames are not what ends the run.
    """
    ready = LOGS / (name + "-ready.flag")
    if ready.exists():
        ready.unlink()
    log = LOGS / (name + ".log")
    env = dict(env)
    env["GODOT_KOTLIN_REBUILD_READY"] = str(ready)
    LOGS.mkdir(parents=True, exist_ok=True)
    handle = log.open("w")
    process = subprocess.Popen([str(ENGINE), "--headless", "--path", str(PROJECT), "--quit-after", str(quit_after),
                                "res://scene/" + scene + ".tscn"], cwd=str(ROOT), env=env,
                               stdout=handle, stderr=subprocess.STDOUT)
    try:
        deadline = time.time() + timeout
        while not ready.exists():
            if process.poll() is not None:
                raise RuntimeError(f"{name}: exited with {process.returncode} before taking its first sample; "
                                   f"see {log}")
            if time.time() > deadline:
                raise RuntimeError(f"{name}: no first sample within {timeout} s; see {log}")
            time.sleep(0.05)
        at_ready()
        still_running = process.poll() is None
        code = process.wait(timeout=timeout)
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        handle.close()
    if ready.exists():
        ready.unlink()
    output = log.read_text()
    log.write_text(output + f"DEVELOPMENT_EXIT_CODE={code}\n")
    return code, output, still_running


def codesign_reports(pids):
    """The OS reports for the processes in `pids` that were killed over a page they could not validate.

    This death is not a Kotlin fault and never lists our dylib in `usedImages`: dyld is killed while it is still
    mapping the file, so `read_crash_reports`' UUID filter cannot see it. The match is on the pid the report
    records, not on file dates — measured here: ReportCrash wrote this pass's report and left the previous one
    with the *same* mtime, so "written since the kill" would have handed back last pass's death as evidence.
    """
    for path in sorted(DIAGNOSTIC_REPORTS.glob("*.ips"), key=lambda item: item.stat().st_mtime):
        try:
            doc = json.loads(path.read_text().split("\n", 1)[1])
        except (IndexError, ValueError):
            continue
        if doc.get("pid") not in pids:
            continue
        exception = doc.get("exception") or {}
        termination = doc.get("termination") or {}
        if termination.get("namespace") == "CODESIGNING" or "Code Signature" in (exception.get("signal") or ""):
            yield {"report": str(path), "pid": doc.get("pid"), "exception": exception,
                   "termination": termination,
                   "region": (doc.get("vmRegionInfo") or "").splitlines()[:4]}


def wait_codesign_report(pids, seconds=None):
    """The codesigning report for one of `pids`, or None — the OS writes these up to half a minute late."""
    deadline = time.time() + (REPORT_WAIT_SECONDS if seconds is None else seconds)
    while time.time() < deadline:
        found = list(codesign_reports(pids))
        if found:
            return found[0]
        time.sleep(1)
    return None


def restart_path(phase):
    """The editor phases that measure the restart path (P3-3/P3-4/M2-F/4.5) run with `reloadable = false`.

    Since P5-16 the library is reloadable: a windowed editor that gets its focus back after a build — and these
    phases play a game and stop it, which hands the focus back for real — reloads the library, and the engine ends a
    reload by reloading every script, which cancels the probe's own suspended GDScript functions (as it would for a
    C++ extension). Those phases are about what a *restart* does, so for their duration the manifest says what it
    said before P5-16, and it is put back byte for byte afterwards. Hot reload has its own acceptance,
    `verify-editor-hot-reload`, which runs with the shipped manifest."""
    import functools

    @functools.wraps(phase)
    def run(*args, **kwargs):
        manifest = PROJECT / "addons/godot-kotlin/godot_kotlin.gdextension"
        shipped = manifest.read_bytes()
        if b"reloadable = true" not in shipped:
            raise RuntimeError("the shipped .gdextension is expected to say `reloadable = true`")
        manifest.write_bytes(shipped.replace(b"reloadable = true", b"reloadable = false"))
        try:
            return phase(*args, **kwargs)
        finally:
            manifest.write_bytes(shipped)
    return run


@restart_path
def verify_editor_rebuild():
    """Matrix 4.5 (and the 4.6 cells): measure both deploy shapes with a real editor open, ship the safe one."""
    source = BINDING / "src/scripts/kotlin/player.kt"
    late = BINDING / "src/scripts/kotlin/late_probe.kt"
    original = source.read_text()
    staged_ping, hazard_ping = "pong-staged-deploy", "pong-hazard-image"
    insertion = 'fun kotlin_ping(): String = "pong"'
    if insertion not in original or late.exists():
        raise RuntimeError("verify-editor-rebuild expects the untouched player.kt and no late_probe.kt")
    live, evidence = [], {}
    base = {"deployed_digest": digest(DEPLOYED), "deployed_inode": DEPLOYED.stat().st_ino,
            "built_digest": digest(BUILT)}

    def keep(entry):
        live.append(entry)
        return entry

    try:
        # Phase 1 — the baseline, so every later claim has a "before" to be measured against.
        run_scene("revision_probe", "rebuild-editor-baseline", expected="REVISION_RESULT failures=0",
                  extra_env={"GODOT_KOTLIN_EXPECT_PING": "pong"})
        evidence["phase1_baseline"] = base

        # Phase 2 — a resident editor, and the guard is now true: `build()` refuses, and refusing changes nothing.
        editor_a = keep(resident_editor("editor-rebuild-a"))
        evidence["phase2_editor"] = {"pid": editor_a[0].pid, "inode_mapped": sorted(mapped_inodes(editor_a[0].pid))}
        refused = None
        try:
            build()
        except RuntimeError as failure:
            refused = str(failure)
        if refused is None or "build-staged" not in refused:
            raise RuntimeError("phase 2: `dev.py build` deployed over a live mapper instead of refusing: " + str(refused))
        if digest(DEPLOYED) != base["deployed_digest"] or DEPLOYED.stat().st_ino != base["deployed_inode"]:
            raise RuntimeError("phase 2: the refusal still changed the deployed library")
        evidence["phase2_guard_refused"] = refused

        # Phase 3 — the safe recompile: new sources and a new image, published by rename, with the editor open.
        source.write_text(original.replace(insertion,
                                            f'fun kotlin_ping(): String = "{staged_ping}"\n\n'
                                            "    fun kotlin_late_method(): String = \"late-on-player\"", 1))
        late.write_text(LATE_PROBE_SOURCE)
        link_debug("editor-rebuild-link")
        built_now, deployed_now = digest(BUILT), digest(DEPLOYED)
        evidence["phase3_link"] = {
            "built_changed": built_now != base["built_digest"],
            "deployed_untouched": deployed_now == base["deployed_digest"],
            "inode_untouched": DEPLOYED.stat().st_ino == base["deployed_inode"],
            "late_source_deployed": (PROJECT / "scripts/late_probe.kt").exists()}
        if not all(evidence["phase3_link"].values()):
            raise RuntimeError(f"phase 3: linking with the editor open gave {evidence['phase3_link']}")

        # Phase 4 — the mixed state, live: the driver starts on the old image, the library is swapped while it
        # ticks, and it reports whether anything inside it moved.
        env = os.environ.copy()
        env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
        env.update({"GODOT_KOTLIN_PROBE": "editor_rebuild_probe", "GODOT_KOTLIN_REBUILD_STATE": "before",
                    "GODOT_KOTLIN_EXPECT_PING": "pong"})
        swap = {}
        code, output, ticking = run_scene_live(
            "editor_rebuild_probe", "editor-rebuild-mixed", env=env,
            at_ready=lambda: swap.update(dict(zip(("before", "after"), staged_deploy()))))
        validate_scene_output("editor_rebuild_probe", "editor-rebuild-mixed", output,
                              expected="REBUILD_RESULT failures=0", extra_env=env, error_lines=1)
        if code != 0:
            raise RuntimeError(f"phase 4: the live mixed-state run exited {code}; see {LOGS / 'editor-rebuild-mixed.log'}")
        if not ticking:
            raise RuntimeError("phase 4: the driver process had already exited when the staged deploy ran, so the "
                               "swap was not a mid-run swap")
        samples = re.findall(r"REBUILD_SAMPLE (\S+) frame=\d+ (ping=\S+ late_method=\S+ late_disk=\S+ late_registered=\S+) bumps=(\d+)", output)
        cells = {sample[1] for sample in samples}
        bumps = [int(sample[2]) for sample in samples]
        if len(samples) < 15 or len(cells) != 1:
            raise RuntimeError(f"phase 4: {len(samples)} samples covering {len(cells)} distinct cells; the live "
                               "process was expected to answer one way throughout")
        if bumps != list(range(bumps[0], bumps[0] + len(bumps))):
            raise RuntimeError(f"phase 4: the live instance's counter is not one per sample: {bumps}")
        if swap["before"] != base["deployed_inode"] or swap["after"] == swap["before"]:
            raise RuntimeError(f"phase 4: the staged deploy did not move the path to a new inode: {swap}")
        if editor_a[0].poll() is not None:
            raise RuntimeError("phase 4: the resident editor exited when the deployed library was replaced")
        if base["deployed_inode"] not in mapped_inodes(editor_a[0].pid):
            raise RuntimeError("phase 4: the resident editor is no longer holding the inode it mapped")
        evidence["phase4_mixed_state"] = {
            "samples": len(samples), "distinct_cells": cells.pop(), "first_frame": samples[0][0],
            "last_frame": samples[-1][0], "bump_span": [bumps[0], bumps[-1]], "inode_swap": swap,
            "deploy_landed_while_ticking": ticking,
            "editor_pid_still_mapping_old_inode": base["deployed_inode"]}

        # Phase 5 — a fresh process on the new image answers every one of those the other way.
        run_scene("editor_rebuild_probe", "editor-rebuild-after", expected="REBUILD_RESULT failures=0",
                  extra_env={"GODOT_KOTLIN_PROBE": "editor_rebuild_probe", "GODOT_KOTLIN_REBUILD_STATE": "after",
                             "GODOT_KOTLIN_EXPECT_PING": staged_ping}, error_lines=0, quit_after=1200)
        evidence["phase5_after_rename"] = {"deployed_digest": digest(DEPLOYED), "built_digest": digest(BUILT),
                                            "identity": digest(DEPLOYED) == digest(BUILT)}
        if not evidence["phase5_after_rename"]["identity"]:
            raise RuntimeError("phase 5: the deployed library is not what Gradle built")
        evidence["phase5_editor_closed"] = close_editor(live.pop(0))

        # Phase 6 — the hazard, reproduced on the project's own task rather than asserted: an editor maps the
        # path as it now stands, `deployDebugMacos` rewrites it in place, and the next process dies for it.
        editor_b = keep(resident_editor("editor-rebuild-b"))
        mapped_inode = DEPLOYED.stat().st_ino
        staged_digest = digest(DEPLOYED)
        source.write_text(original.replace(insertion, f'fun kotlin_ping(): String = "{hazard_ping}"', 1))
        execute([str(BINDING / "gradlew"), "-p", str(BINDING), "--console=plain", "deployDebugMacos"],
                "editor-rebuild-hazard-deploy", env=java_env(), timeout=900)
        hazard_digest = digest(DEPLOYED)
        evidence["phase6_inplace_deploy"] = {
            "editor_pid": editor_b[0].pid, "inode_before": mapped_inode, "inode_after": DEPLOYED.stat().st_ino,
            "digest_before": staged_digest[:16], "digest_after": digest(DEPLOYED)[:16],
            "editor_alive": editor_b[0].poll() is None}
        if not evidence["phase6_inplace_deploy"]["editor_alive"] or DEPLOYED.stat().st_ino != mapped_inode \
                or digest(DEPLOYED) == staged_digest:
            raise RuntimeError(f"phase 6: the in-place deploy was not the shape documented: "
                               f"{evidence['phase6_inplace_deploy']}")

        probe_env = os.environ.copy()
        probe_env["GODOT_KOTLIN_EXPECT_PING"] = hazard_ping
        probe_env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
        handle = (LOGS / "editor-rebuild-hazard-probe.log").open("w")
        probe = subprocess.Popen([str(ENGINE), "--headless", "--path", str(PROJECT), "--quit-after", "600",
                                  "res://scene/revision_probe.tscn"], cwd=str(ROOT), env=probe_env,
                                 stdout=handle, stderr=subprocess.STDOUT)
        killed = probe.wait(timeout=120)
        handle.close()
        (LOGS / "editor-rebuild-hazard-probe.log").write_text(
            (LOGS / "editor-rebuild-hazard-probe.log").read_text() + f"DEVELOPMENT_EXIT_CODE={killed}\n")
        report = wait_codesign_report({probe.pid}) if killed != 0 else None
        if killed >= 0 or report is None:
            raise RuntimeError("phase 6: the in-place deploy did not poison the path — the fresh probe exited "
                               f"{killed} and the report for pid {probe.pid} is {report}; the guard's premise "
                               "needs re-measuring before this pass keeps claiming it")
        evidence["phase6_codesign_kill"] = {"pid": probe.pid, "exit": killed, "report": report}

        # Recovery, which is also the contrast: the same in-place write with nobody mapping the file. It has to be
        # a write Gradle actually performs — `deployDebugMacos` is up-to-date-checked, so asking it to put the very
        # bytes that are already on disk back there leaves the poisoned inode poisoned (measured: the next process
        # still died with `Invalid Page`). Restoring the baseline source is what makes the rewrite happen, and the
        # rewrite is in place, on the same inode, which is what says the poison was never permanent.
        evidence["phase6_hazard_editor_closed"] = close_editor(live.pop(0))
        late.unlink()
        source.write_text(original)
        build()
        if DEPLOYED.stat().st_ino != mapped_inode or digest(DEPLOYED) == hazard_digest:
            raise RuntimeError("phase 6: recovery was not an in-place rewrite of the poisoned inode: "
                               f"inode {DEPLOYED.stat().st_ino} vs {mapped_inode}, "
                               f"digest {digest(DEPLOYED)[:16]} vs hazard {hazard_digest[:16]}")
        run_scene("revision_probe", "editor-rebuild-recovered", expected="REVISION_RESULT failures=0",
                  extra_env={"GODOT_KOTLIN_EXPECT_PING": "pong"})
        evidence["phase6_recovery"] = {"deployed_inode": DEPLOYED.stat().st_ino,
                                       "deployed_digest": digest(DEPLOYED)[:16], "fresh_probe_exit": 0}
    finally:
        for entry in live:
            evidence.setdefault("editors_closed", []).append(close_editor(entry))
        if late.exists():
            late.unlink()
        if source.read_text() != original:
            source.write_text(original)
        if not DEPLOYED.exists() or digest(DEPLOYED) != digest(BUILT):
            # The up-to-date check above is also the trap in this `finally`: a deploy that Gradle skips cannot
            # repair a poisoned inode, so drop the file and make the Copy write it again.
            DEPLOYED.unlink(missing_ok=True)
        (LOGS / "editor-rebuild-evidence.json").write_text(json.dumps(evidence, indent=2, default=str) + "\n")
        build()
    print("Editor-open recompile: staged rename keeps the live process on its own image and publishes the new one; "
          "the in-place Copy poisons the path for the next process and is what the guard refuses")


PATH_LIFECYCLE_SOURCE = """// P1-12 — written, renamed and deleted by `dev.py verify-path-lifecycle`; never committed.
package test.project

import godot.scripting.GodotScript

class TmpPathLife : GodotScript() {
    fun kotlin_state(): String = "script=TmpPathLife"
}
"""


def verify_path_lifecycle():
    """P1-12: add → rename → delete a script source, a real build after each step, and the engine's view after each.

    Every step checks both halves: the deployed copies under res://scripts (exactly the source set, no stale file
    left behind by the rename or the delete) and a fresh Godot process asked about the old and new paths
    (`scene/path_probe.gd`). A rename that left the old copy deployed, or a registry still answering for it, is
    the failure this exists to catch — the path would load the previous generation's table.
    """
    sources = BINDING / "src/scripts/kotlin"
    first, second = sources / "tmp_path_life_a.kt", sources / "tmp_path_life_b.kt"
    old_path, new_path = "res://scripts/tmp_path_life_a.kt", "res://scripts/tmp_path_life_b.kt"
    evidence = {}

    def step(label, expect, deployed_present, deployed_absent):
        build()
        for name in deployed_present:
            if not (SCRIPT_COPIES / name).exists():
                raise RuntimeError(f"path-lifecycle-{label}: {name} was not deployed")
        for name in deployed_absent:
            if (SCRIPT_COPIES / name).exists():
                raise RuntimeError(f"path-lifecycle-{label}: {name} is still deployed — a stale copy survived")
        wanted = sorted(p.name for p in sources.glob("*.kt"))
        copies = sorted(p.name for p in SCRIPT_COPIES.glob("*.kt"))
        if wanted != copies:
            raise RuntimeError(f"path-lifecycle-{label}: deployed copies {copies} differ from the sources {wanted}")
        run_scene("path_probe", "path-lifecycle-" + label, expected="PATH_RESULT failures=0",
                  extra_env={"GODOT_KOTLIN_PATH_EXPECT": expect})
        evidence[label] = {"expect": expect, "deployed": len(copies)}
        print(f"path-lifecycle-{label}: passed ({expect})")

    if first.exists() or second.exists():
        raise RuntimeError("verify-path-lifecycle expects no tmp_path_life_*.kt before it starts")
    try:
        first.write_text(PATH_LIFECYCLE_SOURCE)
        step("added", f"{old_path}=TmpPathLife;{new_path}=-", [first.name], [second.name])
        first.rename(second)
        step("renamed", f"{old_path}=-;{new_path}=TmpPathLife", [second.name], [first.name])
        second.unlink()
        step("deleted", f"{old_path}=-;{new_path}=-", [], [first.name, second.name])
    finally:
        first.unlink(missing_ok=True)
        second.unlink(missing_ok=True)
        build()
    (LOGS / "path-lifecycle.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print("verify-path-lifecycle: add, rename and delete each left exactly the source set deployed and resolvable")


def verify_deploy_transaction():
    """#66: a deploy that cannot finish has to leave the old library, symbols, sources and manifest behind.

    The staged path publishes three things and the loader reads all three, so "the deploy failed" is only safe if
    the failure leaves every one of them where it was — plus the manifest, which is the record of what the project
    is supposed to be holding. Two real failures are produced here, and neither is a flag or a mock: the link's
    dSYM is really renamed away, and a deployed script copy really is made unwritable after the library has already
    been swapped. After each attempt the whole deployed state is compared against a digest of itself taken before
    the attempt, inode included, and the temp siblings the transaction creates are checked to be gone.
    """
    evidence, refusals = {}, []
    built_dsym = Path(str(BUILT) + ".dSYM")
    aside = built_dsym.with_name(built_dsym.name + ".aside")
    if aside.exists():
        raise RuntimeError(f"{aside.name} is left over from an earlier interrupted run; remove it first")
    base = deploy_state()
    evidence["base"] = base
    if base["leftovers"] or base["lib_uuid"] != base["dsym_uuid"] or base["library"] != digest(BUILT):
        raise RuntimeError(f"verify-deploy-transaction needs a clean, in-sync deployment to start from: {base}")
    sources = {p.name: p.read_bytes() for p in SCRIPT_SOURCES.glob("*.kt")}
    names = sorted(sources)
    first, last = names[0], names[-1]
    locked = SCRIPT_COPIES / last
    locked_mode = locked.stat().st_mode
    if len(names) < 2:
        raise RuntimeError("negative 2 needs two script copies: one that is written before the failure and one "
                           "whose write fails")

    def archive():
        (LOGS / "deploy-transaction-evidence.json").write_text(json.dumps(evidence, indent=2, default=str) + "\n")
        (LOGS / "deploy-transaction-negatives.log").write_text(
            "".join(f"{name}: {message}\n" for name, message in refusals))

    try:
        # Positive control: the same call with nothing sabotaged publishes a new inode and changes no digest.
        swapped = staged_deploy()
        positive = deploy_state()
        evidence["positive_control"] = {"inode_swap": swapped, "state": positive}
        if swapped[0] == swapped[1]:
            raise RuntimeError(f"the staged deploy did not move the path to a new inode: {swapped}")
        if {k: v for k, v in positive.items() if k != "inode"} != {k: v for k, v in base.items() if k != "inode"}:
            raise RuntimeError("a successful staged deploy changed something other than the deployed inode")

        # Negative 1 — the build produced no symbols. Nothing under the project may move at all.
        os.rename(built_dsym, aside)
        try:
            staged_deploy()
        except Exception as failure:  # noqa: BLE001 — the refusal has to be recognised by what it says, not by its type
            refusals.append(("missing-dsym", f"{type(failure).__name__}: {failure}"))
        else:
            raise RuntimeError("negative 1: a build with no dSYM was published instead of refused")
        os.rename(aside, built_dsym)
        evidence["negative_missing_dsym"] = {"refusal": refusals[-1][1], "state": deploy_state()}
        if "produced no symbols" not in refusals[-1][1]:
            raise RuntimeError("negative 1: a symbol-less build failed for some other reason than being refused: "
                               + refusals[-1][1])
        if evidence["negative_missing_dsym"]["state"] != positive:
            raise RuntimeError("negative 1: refusing a build with no symbols still changed the deployed state — "
                               f"{evidence['negative_missing_dsym']['state']} vs {positive}")

        # Negative 2 — the publish fails halfway: two inputs differ from their copies, the library and dSYM are
        # already swapped when the second copy turns out to be unwritable, and everything has to come back. The
        # script copies are the last thing published, so a `PermissionError` naming one of them is itself the proof
        # that both renames ran; the first copy's mtime is the proof that a real write landed before the failure,
        # which is what makes the state comparison below a test of the rollback rather than of an early exit.
        (SCRIPT_SOURCES / first).write_bytes(sources[first] + b"\n// deploy-transaction negative\n")
        (SCRIPT_SOURCES / last).write_bytes(sources[last] + b"\n// deploy-transaction negative\n")
        os.chmod(locked, 0o444)
        first_copy = SCRIPT_COPIES / first
        written_before = first_copy.stat().st_mtime_ns
        try:
            staged_deploy()
        except Exception as failure:  # noqa: BLE001 — see negative 1
            refusals.append(("unwritable-script-copy", f"{type(failure).__name__}: {failure}"))
        else:
            raise RuntimeError("negative 2: an unwritable script copy was published over instead of refused")
        if last not in refusals[-1][1]:
            raise RuntimeError("negative 2: the publish failed somewhere other than the unwritable copy, so the "
                               "rollback below is not the one under test: " + refusals[-1][1])
        evidence["negative_publish_failure"] = {"refusal": refusals[-1][1], "state": deploy_state(),
                                                "copy_written_then_restored": first_copy.stat().st_mtime_ns > written_before,
                                                "copy_digest_restored": digest(first_copy) == base["scripts"][first]}
        if not evidence["negative_publish_failure"]["copy_written_then_restored"]:
            raise RuntimeError("negative 2: the failure arrived before any script copy was written, so the rollback "
                               "this negative exercised is not the one that has to put a half-published set back")
        if evidence["negative_publish_failure"]["state"] != positive:
            raise RuntimeError("negative 2: the rollback did not restore the state the publish started from — "
                               f"{evidence['negative_publish_failure']['state']} vs {positive}")
    finally:
        os.chmod(locked, locked_mode)
        for name, blob in sources.items():
            if (SCRIPT_SOURCES / name).read_bytes() != blob:
                (SCRIPT_SOURCES / name).write_bytes(blob)
        if aside.exists():
            if built_dsym.exists():
                shutil.rmtree(aside)
            else:
                os.rename(aside, built_dsym)
        archive()
        build()
    recovered = deploy_state()
    evidence["recovery"] = recovered
    archive()
    if {k: v for k, v in recovered.items() if k != "inode"} != {k: v for k, v in base.items() if k != "inode"}:
        raise RuntimeError(f"recovery did not return the deployment to the state this pass started from: {recovered}")
    print("Deploy transaction: passed — a refused build with no symbols and a publish that fails after the swap "
          "both leave library, dSYM, script copies, manifest and inode exactly as they were, with no temp siblings")


@restart_path
def verify_editor_build():
    """P3-3: the editor's Kotlin build panel, driven in a windowed editor (see the probe's `_build_loop`).

    Three real staged builds run from inside the editor: a generator refusal and a compiler error (each must be listed
    at its `.kt:line`, open in the external-editor command at that line, and leave the deployed library unchanged),
    then a clean build that must restart the game the editor is running. Finally a fresh script opens in Godot's
    script editor at a line. The temporary source is removed whatever happens, and a final build restores the
    deployment if the run left it different from where it started.
    """
    probe_source = SCRIPT_SOURCES / "tmp_build_probe.kt"
    opened_log = LOGS / "editor-opened.marker"
    if opened_log.exists():
        opened_log.unlink()
    for shot in ("editor-build-errors.png", "editor-build-open.png"):
        if (LOGS / shot).exists():
            (LOGS / shot).unlink()
    start = json.loads((LOGS / "deployment.json").read_text())["dylib_sha256"]
    env = os.environ.copy()
    env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "build"
    env["GODOT_KOTLIN_SHOT_DIR"] = str(LOGS)
    try:
        output = execute([str(ENGINE), "--editor", "--single-window", "--path", str(PROJECT), "--quit-after", "400000"],
                         "editor-build", env=env, timeout=1500)
    finally:
        if probe_source.exists():
            probe_source.unlink()
    if "EDITOR_BUILD_RESULT failures=0" not in output or re.search(
            r"ERROR:|EDITOR_PLACEHOLDER_FAIL|Required virtual method", output):
        raise RuntimeError("editor-build: see logs/development/editor-build.log")
    for shot in ("editor-build-errors.png", "editor-build-open.png"):
        if not (LOGS / shot).exists() or (LOGS / shot).stat().st_size < 10000:
            raise RuntimeError(f"editor-build: no screenshot {shot}")
    opened = opened_log.read_text().split() if opened_log.exists() else []
    if len(opened) != 2 or not opened[0].endswith("/tmp_build_probe.kt:6:1") or "/player.kt:" not in opened[1]:
        raise RuntimeError(f"editor-build: the external editor got {opened}, expected the probe file at 6:1 then player.kt")
    end = json.loads((LOGS / "deployment.json").read_text())["dylib_sha256"]
    originals = {p.name: digest(p) for p in SCRIPT_SOURCES.glob("*.kt")}
    copies = {p.name: digest(p) for p in SCRIPT_COPIES.glob("*.kt")}
    if originals != copies:
        raise RuntimeError("editor-build: the deployed .kt set differs from the build inputs after the run")
    print(f"editor-build: generator and compiler errors listed at .kt:line, deployment kept on failure, clean build "
          f"restarted the game, .kt opened externally at the build input (opened: {' '.join(opened)}; "
          f"deployment {start[:16]} → {end[:16]})")


@restart_path
def verify_editor_loop():
    """P3-4: the build loop with the editor kept open, each cell recorded on its own (probe `_loop_phase`).

    Editor A edits a scene without saving, runs a game, and builds a change that adds a script: the restarted game must
    be a new process that can use it, while editor A itself must still lack its table (the image it mapped). The
    panel's restart then saves and restarts; editor B — a new process, which inherits this pipe — must reopen the
    scene with the edit and see the new table. The added source and scene are removed and the deployment rebuilt.
    """
    probe_source = SCRIPT_SOURCES / "tmp_loop_probe.kt"
    scene = PROJECT / "scene/editor_loop.tscn"
    marker = LOGS / "editor-loop-phase.txt"
    b_result = LOGS / "editor-loop-b.txt"
    for stale in (marker, b_result, probe_source, SCRIPT_COPIES / probe_source.name, SCRIPT_COPIES / (probe_source.name + ".uid"), scene, Path(str(scene) + ".uid")):
        if stale.exists():
            stale.unlink()
    # A known baseline: the deployed library must not already carry the script this run adds.
    build()
    env = os.environ.copy()
    env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "loop"
    env["GODOT_KOTLIN_SHOT_DIR"] = str(LOGS)
    try:
        output = execute([str(ENGINE), "--editor", "--single-window", "--path", str(PROJECT), "--quit-after", "400000"],
                         "editor-loop", env=env, timeout=1500)
        # Editor B is the restart editor A asked for: a new process that does not share this pipe. Wait for its
        # report, then for it to be gone, before anything it uses is cleaned up.
        deadline = time.time() + 300
        while time.time() < deadline and not b_result.exists():
            time.sleep(1)
        while time.time() < deadline and library_holders(DEPLOYED):
            time.sleep(1)
        if not b_result.exists():
            raise RuntimeError("editor-loop: the restarted editor never reported (logs/development/editor-loop-b.txt)")
        output += b_result.read_text()
        (LOGS / "editor-loop.log").write_text((LOGS / "editor-loop.log").read_text() + "\n# editor B\n" + b_result.read_text())
    finally:
        for stale in (probe_source, SCRIPT_COPIES / probe_source.name, SCRIPT_COPIES / (probe_source.name + ".uid"), scene, Path(str(scene) + ".uid"), marker):
            if stale.exists():
                stale.unlink()
        build()
    for needed in ("EDITOR_LOOP_A_RESULT failures=0", "EDITOR_LOOP_B_RESULT failures=0", "EDITOR_LOOP_B pid="):
        if needed not in output:
            raise RuntimeError(f"editor-loop: missing {needed!r}; see logs/development/editor-loop.log")
    if re.search(r"ERROR:|EDITOR_PLACEHOLDER_FAIL|Required virtual method", output):
        raise RuntimeError("editor-loop: an engine error or probe failure; see logs/development/editor-loop.log")
    pids = re.findall(r"EDITOR_LOOP_B pid=(\d+) restarted from pid (\d+)", output)
    if not pids or pids[0][0] == pids[0][1]:
        raise RuntimeError(f"editor-loop: editor B is not a new process: {pids}")
    print(f"editor-loop: game restarted onto the new library, editor kept its image, editor restart (pid "
          f"{pids[0][1]} → {pids[0][0]}) kept the unsaved edit and loaded the new table")


DEBUGGABLE_ENGINE = ROOT / "tools/Godot-debuggable.app"


def konan_lldb_script():
    """Kotlin/Native's own LLDB formatters, from the distribution this build compiles with."""
    version = re.search(r'kotlin\("multiplatform"\) version "([^"]+)"', (BINDING / "build.gradle.kts").read_text()).group(1)
    konan = Path(os.environ.get("KONAN_DATA_DIR", str(Path.home() / ".konan")))
    script = konan / f"kotlin-native-prebuilt-macos-aarch64-{version}/tools/konan_lldb.py"
    if not script.exists():
        raise RuntimeError(f"no konan_lldb.py for Kotlin {version} at {script}")
    return script


def debuggable_engine():
    """P5-1: a local copy of the official editor binary that a debugger may attach to.

    The official build is signed with the hardened runtime and without `get-task-allow`, so LLDB is refused
    ("Not allowed to attach to process", measured). The copy keeps every entitlement the official signature carries
    and adds that one, ad-hoc signed. It is a development tool under tools/ (never shipped, never exported); it is
    rebuilt whenever the official binary changes.
    """
    official = ENGINE
    stamp = DEBUGGABLE_ENGINE.parent / "Godot-debuggable.json"
    want = {"official_sha256": digest(official)}
    if DEBUGGABLE_ENGINE.exists() and stamp.exists() and json.loads(stamp.read_text()) == want:
        return DEBUGGABLE_ENGINE / "Contents/MacOS/Godot"
    if DEBUGGABLE_ENGINE.exists():
        shutil.rmtree(DEBUGGABLE_ENGINE)  # exclusively this function's output
    shutil.copytree(ENGINE.parents[2], DEBUGGABLE_ENGINE, symlinks=True)
    import plistlib
    raw = subprocess.run(["codesign", "-d", "--entitlements", "-", "--xml", str(ENGINE.parents[2])],
                         capture_output=True).stdout
    entitlements = plistlib.loads(raw[raw.index(b"<?xml"):])
    entitlements["com.apple.security.get-task-allow"] = True
    plist = LOGS / "godot-debuggable-entitlements.plist"
    plist.write_bytes(plistlib.dumps(entitlements))
    subprocess.run(["codesign", "--force", "--sign", "-", "--options", "runtime", "--entitlements", str(plist),
                    str(DEBUGGABLE_ENGINE)], check=True, capture_output=True)
    stamp.write_text(json.dumps(want, indent=2) + "\n")
    return DEBUGGABLE_ENGINE / "Contents/MacOS/Godot"


def lldb_session(name, commands, scene):
    engine = debuggable_engine()
    argv = ["lldb", "--batch", "-o", f"command script import {konan_lldb_script()}"]
    for command in commands:
        argv += ["-o", command]
    argv += ["-o", "kill", "--", str(engine), "--headless", "--path", str(PROJECT), "--quit-after", "600",
             f"res://scene/{scene}.tscn"]
    return execute(argv, name, timeout=300)


@restart_path
def verify_ide_debug():
    """P5-1: breakpoints, stepping, arguments/locals, object fields, the call stack and the throw site of user Kotlin
    code, in a running Godot, through LLDB (the debugger Kotlin/Native's DWARF targets; VS Code's CodeLLDB drives the
    same one — `.vscode/launch.json`). The debugger_probe scene is the driver: it calls `DebugStore.debug_capture` and
    `debug_throw`, and both stop lines are found by searching `debug_store.kt` rather than assumed."""
    source = (SCRIPT_SOURCES / "debug_store.kt").read_text().splitlines()
    call_line = next(i + 1 for i, text in enumerate(source) if "val fired = hook.callWith(note, times)" in text)
    throw_line = next(i + 1 for i, text in enumerate(source) if 'error("debug-boom")' in text)
    first = lldb_session("ide-debug-step", [
        f"breakpoint set --file debug_store.kt --line {call_line}", "run",
        "frame variable", "bt 3", "next", "frame variable", "frame variable -P 1 _this"], "debugger_probe")

    def stopped_at(reason, line):
        # LLDB can locate the DWARF frame even when it cannot print the source excerpt.
        return re.search(rf"^\* thread [^\n]+stop reason = {re.escape(reason)}\n"
                         rf"[ \t]*(?:\* )?frame #0: [^\n]*debug_capture\([^\n]*"
                         rf" at (?:[^\n]*/)?debug_store\.kt:{line}(?::\d+)?[ \t]*$",
                         first, re.MULTILINE) is not None

    checks = {
        "stopped at the .kt line": stopped_at("breakpoint 1.1", call_line),
        "arguments read": "(long) times = 3" in first and "note = borrowed" in first,
        "local before the step": "(bool) fired = false" in first,
        "stack names the .kt frame and the generated bridge": f"debug_store.kt:{call_line}" in first
                                                              and "debugstore-script.generated.kt" in first,
        "step over lands on the next line": stopped_at("step over", call_line + 1),
        "local after the step": "(bool) fired = true" in first,
        "object fields": re.search(r"_this = test\.project\.DebugStore@\w+ \{", first) is not None
                         and "scriptName = DebugStore" in first and "label = " in first,
    }
    # Godot may load a timestamped copy of the library after the hot-reload probe.
    second = lldb_session("ide-debug-throw", [
        "breakpoint set -n ThrowException", "run", "bt 4"], "debugger_probe")
    checks["throw site located"] = (
        re.search(r"frame #0: [^\n]*libgodot_kotlin_binding(?:\.\d+)?\.dylib`ThrowException\b", second)
        is not None
        and re.search(rf"frame #\d+: [^\n]*debug_throw\([^\n]* at (?:[^\n]*/)?debug_store\.kt:{throw_line}(?::\d+)?\b",
                      second) is not None
    )
    failed = [name for name, ok in checks.items() if not ok]
    (LOGS / "ide-debug.json").write_text(json.dumps({"engine": str(DEBUGGABLE_ENGINE), "call_line": call_line,
                                                     "throw_line": throw_line, "checks": checks}, indent=2) + "\n")
    if failed:
        raise RuntimeError(f"ide-debug: {failed}; see logs/development/ide-debug-step.log / ide-debug-throw.log")
    print(f"ide-debug: breakpoint at debug_store.kt:{call_line}, locals and arguments, step over to "
          f":{call_line + 1}, object fields, stack through the generated bridge, Kotlin throw at :{throw_line}")


@restart_path
def verify_editor_new_script():
    """Matrix 3.1: a `.kt` created through the editor's "New Script" dialog, then built (probe `_new_script`)."""
    source = SCRIPT_SOURCES / "tmp_new_hero.kt"
    shot = LOGS / "editor-new-script.png"
    # P5-165 — the editor gives a listed `.kt` a `.uid` sidecar; a temporary script's goes with it.
    for stale in (source, SCRIPT_COPIES / source.name, SCRIPT_COPIES / (source.name + ".uid"), shot):
        if stale.exists():
            stale.unlink()
    env = os.environ.copy()
    env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "newscript"
    env["GODOT_KOTLIN_SHOT_DIR"] = str(LOGS)
    try:
        output = execute([str(ENGINE), "--editor", "--single-window", "--path", str(PROJECT), "--quit-after", "400000"],
                         "editor-new-script", env=env, timeout=1200)
    finally:
        for stale in (source, SCRIPT_COPIES / source.name, SCRIPT_COPIES / (source.name + ".uid")):
            if stale.exists():
                stale.unlink()
        build()
    output = without_taskbar_progress_error(output, "editor-new-script")
    if "EDITOR_NEW_SCRIPT_RESULT failures=0" not in output or re.search(
            r"ERROR:|EDITOR_PLACEHOLDER_FAIL|Required virtual method", output):
        raise RuntimeError("editor-new-script: see logs/development/editor-new-script.log")
    if not shot.exists():
        raise RuntimeError("editor-new-script: no screenshot of the dialog")
    print("editor-new-script: the New Script dialog created a Kotlin class in the build input and the project, "
          "and the next build compiled it")


def verify_editor_workflow():
    """P3-1: create → edit → undo/redo → connect → save in one editor, reopen in another, then run the saved scene.

    The two editor phases run *windowed* (no --headless) because their evidence includes a screenshot of the editor
    itself; the game phase runs headless like every scene. The saved scene is removed afterwards so the next run starts
    from nothing.
    """
    scene = PROJECT / "scene/editor_workflow.tscn"
    item = PROJECT / "scene/editor_workflow_item.tres"
    produced = (scene, Path(str(scene) + ".uid"), item, Path(str(item) + ".uid"))
    for stale in produced:
        if stale.exists():
            stale.unlink()
    env = os.environ.copy()
    env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
    env["GODOT_KOTLIN_SHOT_DIR"] = str(LOGS)
    try:
        for phase in ("a", "b"):
            env["GODOT_KOTLIN_EDITOR_PROBE"] = "workflow_" + phase
            output = execute([str(ENGINE), "--editor", "--single-window", "--path", str(PROJECT), "--quit-after", "1200"],
                             "editor-workflow-" + phase, env=env, timeout=120)
            marker = f"EDITOR_WORKFLOW_{phase.upper()}_RESULT failures=0"
            if marker not in output or re.search(r"ERROR:|EDITOR_PLACEHOLDER_FAIL|Required virtual method", output):
                raise RuntimeError(f"editor-workflow-{phase}: see logs/development/editor-workflow-{phase}.log")
            shot = LOGS / f"editor-workflow-{phase}.png"
            if not shot.exists() or shot.stat().st_size < 10000:
                raise RuntimeError(f"editor-workflow-{phase}: no editor screenshot at {shot}")
            print(f"editor-workflow-{phase}: passed ({shot.name}, {shot.stat().st_size} B)")
        picker = LOGS / "editor-workflow-picker.png"
        if not picker.exists() or picker.stat().st_size < 1000:
            raise RuntimeError("editor-workflow-a: no screenshot of the resource picker's menu")
        run_scene("editor_workflow_run", "editor-workflow-run", expected="EDITOR_WORKFLOW_RUN_RESULT failures=0")
    finally:
        for stale in produced:
            if stale.exists():
                stale.unlink()
    print("verify-editor-workflow: created, edited, undone/redone, connected, saved, reopened and run")


class preserved_editor_layout:
    """The editor saves its layout (open scenes, current scene) into the project on exit. A phase that opens a scene
    it later deletes, or a scene whose tool nodes are live, would otherwise decide what the *next* editor start opens
    (`verify_editor` then reads "no edited scene" or a tool instance it never asked for). The layout found is put
    back byte for byte."""

    def __enter__(self):
        self.path = PROJECT / ".godot/editor/editor_layout.cfg"
        self.before = self.path.read_bytes() if self.path.exists() else None
        return self

    def __exit__(self, *exc):
        if self.before is not None:
            self.path.write_bytes(self.before)
        elif self.path.exists():
            self.path.unlink()
        return False


TASKBAR_PROGRESS_ERROR = re.compile(
    r'ERROR: Condition "p_window != DisplayServerEnums::MAIN_WINDOW_ID" is true\.\n'
    r'\s+at: window_set_taskbar_progress_value \(platform/macos/display_server_macos\.mm:\d+\)\n')


# P5-36 — every windowed editor phase runs with `--single-window`. Their clicks are input events pushed into the
# editor's viewport; with native windows, hover follows the *OS* pointer's window (`Viewport::_update_mouse_over`,
# `windowmanager_window_over`), so a click landed only while the real mouse happened to rest over the editor. With
# the dialogs and docks embedded, hover is computed from the event position, and the outcome no longer depends on
# where the person at this machine left the mouse (`editor-new-script` failed once this way: "a real click on Build
# Kotlin did not start a build").
def without_taskbar_progress_error(output, name):
    """Drop one engine-side error pair, and only that one, from a windowed editor phase's output.

    `ProgressDialog` sets the dock-tile progress on its *base* window (editor/gui/progress_dialog.cpp:138/259); when a
    filesystem-scan progress starts while a native editor dialog (the New Script dialog) is that base window,
    `DisplayServerMacOS::window_set_taskbar_progress_value` refuses every window but the main one
    (display_server_macos.mm:2732) and prints this pair. It depends on when the scan lands relative to the dialog —
    reruns print none — and involves no Kotlin code (`logs/qoder-parity/p520-editor-new-script-taskbar-error.log`).
    Counted and printed, so its presence stays visible; every other ERROR still fails the phase."""
    cleaned, count = TASKBAR_PROGRESS_ERROR.subn("", output)
    if count:
        print(f"{name}: tolerated {count} engine taskbar-progress error pair(s) (macOS dock progress on a dialog window)")
    return cleaned


def verify_editor_gui():
    """P5-15: the editor's own GUI driven by input events — Connections dock and the Inspector's typed pickers.

    The probe pushes mouse and key events into the root window in root coordinates, the entry the OS window feeds, so
    the engine's own routing picks the control: the Node tab, the signal row, "Connect...", the target node, "Pick",
    the method row, "Connect"; then the Inspector tab, the KotlinItem picker's menu (arrow keys + Enter) and the
    CharacterBody2D node picker (which must offer only the CharacterBody2D). `--single-window` embeds the dialogs in
    the main window: with native sub-windows, hover follows the *OS* pointer's window
    (`Viewport::_update_mouse_over`, `windowmanager_window_over`), so an event pushed into a dialog cannot hover —
    and therefore cannot press — anything in it (`logs/qoder-parity/p5-15-native-window-before.log`). The saved scene
    is then run headless and the GUI-made connection and assignments have to work in Kotlin.
    """
    scene = PROJECT / "scene/editor_gui.tscn"
    produced = (scene, Path(str(scene) + ".uid"))
    for stale in produced:
        if stale.exists():
            stale.unlink()
    layout = preserved_editor_layout().__enter__()
    env = os.environ.copy()
    env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
    env["GODOT_KOTLIN_SHOT_DIR"] = str(LOGS)
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "gui"
    command = [str(ENGINE), "--editor", "--single-window", "--path", str(PROJECT), "--quit-after", "3000"]
    try:
        output = execute(command, "editor-gui", env=env, timeout=180)
        if "EDITOR_GUI_RESULT failures=0" not in output or re.search(
                r"(?:SCRIPT )?ERROR:|EDITOR_PLACEHOLDER_FAIL|Leaked instance", output):
            raise RuntimeError("editor-gui: see logs/development/editor-gui.log")
        for shot, least in (("editor-gui-connect.png", 20000), ("editor-gui-picker.png", 3000),
                            ("editor-gui-node-picker.png", 10000), ("editor-gui-array-row.png", 10000),
                            # P5-108 — the accessor export's picker menu and the Resource row's picker menu.
                            ("editor-gui-accessor-picker.png", 3000), ("editor-gui-resource-row.png", 3000),
                            ("editor-gui-script-row.png", 3000)):
            path = LOGS / shot
            if not path.exists() or path.stat().st_size < least:
                raise RuntimeError(f"editor-gui: no screenshot {shot}")
        text = scene.read_text()
        if '[connection signal="kotlin_damaged" from="Player" to="Holder" method="kotlin_hit"]' not in text or \
                'body = NodePath("../Rider")' not in text:
            raise RuntimeError("editor-gui: the saved scene lacks the GUI-made connection or node assignment")
        print("editor-gui: passed (Connections dock, KotlinItem picker, CharacterBody2D picker)")
        run_scene("editor_gui_run", "editor-gui-run", expected="EDITOR_GUI_RUN_RESULT failures=0")
    finally:
        for stale in produced:
            if stale.exists():
                stale.unlink()
        layout.__exit__(None, None, None)
    print("verify-editor-gui: connected and assigned through the editor GUI, saved, and run")


def verify_debugger_try_continuations():
    """A complete source try stays inside its original argument, Elvis or short-circuit branch."""
    run_scene("try_continuation_probe", "try-continuation-probe", expected="TRY_CONTINUATION_RESULT failures=0")
    source = (SCRIPT_COPIES / "try_continuation_store.kt").read_text().splitlines()
    markers = ("ARGUMENT", "INITIALIZER", "ELVIS", "AND", "OR")
    anchors = [next(i + 1 for i, value in enumerate(source) if "// TRY_" + marker in value)
               for marker in markers]
    expected = [(anchors[0], "kotlin_argument")] * 2 + [(anchors[1], "kotlin_initializer")] * 2 + [
        (anchors[2], "kotlin_elvis"), (anchors[3], "kotlin_and"), (anchors[4], "kotlin_or")]
    result = subprocess.run([str(ENGINE), "--headless", "-d", "-b",
                             ",".join(f"res://scripts/try_continuation_store.kt:{line}" for line in anchors),
                             "--path", str(PROJECT), "res://scene/try_continuation_probe.tscn"], cwd=ROOT,
                            input="lv\nmv\nc\n" * len(expected) + "c\n" * 10, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
    log = LOGS / "try-continuation-break.log"
    log.write_text("\n".join(line.rstrip() for line in result.stdout.splitlines()) + "\n")
    if result.returncode != 0:
        raise RuntimeError(f"try-continuation-break: exit {result.returncode}; see {log}")
    validate_scene_output("try_continuation_probe", "try-continuation-break", result.stdout,
                          expected="TRY_CONTINUATION_RESULT failures=0")
    actual = [(int(line), method) for line, method in re.findall(
        r"^\*Frame 0 - res://scripts/try_continuation_store.kt:(\d+) in function '(.*?)'$", result.stdout, re.M)]
    traces = re.findall(r"^(?:debug> )?trace:[ \t]*(.*)$", result.stdout, re.M)
    if (actual != expected or traces != ["L", "L", "", "", "", "", ""] or
            len(re.findall(r"^(?:debug> )?live: 12$", result.stdout, re.M)) != 2):
        raise RuntimeError(f"try-continuation-break: stops {actual}, traces {traces}; see {log}")
    print("verify-debugger-try-continuations: passed (7 ordered stops, skipped branches, catch/finally effects)")


def verify_debugger_lazy():
    """Read standard lazy delegates through real backtraces and three terminal debugger stops."""
    run_scene("lazy_debug_probe", "lazy-debug-probe", expected="LAZY_DEBUG_RESULT failures=0", error_lines=1)
    source = (SCRIPT_COPIES / "lazy_debug_store.kt").read_text().splitlines()
    line = next(i + 1 for i, value in enumerate(source) if "fun debug_capture(" in value)
    result = subprocess.run([str(ENGINE), "--headless", "-d", "-b",
                             f"res://scripts/lazy_debug_store.kt:{line}", "--path", str(PROJECT),
                             "res://scene/lazy_debug_probe.tscn"], cwd=ROOT,
                            input="mv\nc\nmv\nc\nmv\nc\nc\nc\n", text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
    log = LOGS / "lazy-debug-break.log"
    log.write_text(result.stdout)
    if result.returncode != 0:
        raise RuntimeError(f"lazy-debug-break: exit {result.returncode}; see {log}")
    validate_scene_output("lazy_debug_probe", "lazy-debug-break", result.stdout,
                          expected="LAZY_DEBUG_RESULT failures=0", error_lines=1)
    needed = ["captured: <lazy: not initialized>", "captured: captured-lazy-value",
              "cold: <lazy: not initialized>"]
    if (result.stdout.count("Debugger Break, Reason: 'Breakpoint'") != 3 or
            any(value not in result.stdout for value in needed)):
        raise RuntimeError(f"lazy-debug-break: cold/warm/replaced lazy members were not observed; see {log}")
    print("verify-debugger-lazy: passed (3 real breakpoints, weak capture cleanup)")


def verify_debugger_break(log_name="debugger-break"):
    """P5-25: Godot's own debugger stops in Kotlin (matrix 5.1/5.2).

    The terminal debugger (`-d`) is driven over stdin with a breakpoint on `kotlin_outer`'s declaration line, read
    from the deployed `break_store.kt` rather than hard-coded. It must stop in the Kotlin frame with its arguments and
    the script's members; "step" goes to the next executed line (the GDScript lambda the Kotlin body calls), and the
    next "step" into `kotlin_inner`, with `kotlin_outer` still the caller frame; after "c" the scene completes. The
    terminal and the editor's debugger panel are two front ends of one `ScriptDebugger::debug` call, which the
    language reaches through `EngineDebugger.script_debug`.
    """
    source = (SCRIPT_COPIES / "break_store.kt").read_text().splitlines()
    outer = next(i + 1 for i, line in enumerate(source) if "fun kotlin_outer(" in line)
    inner = next(i + 1 for i, line in enumerate(source) if "fun kotlin_inner(" in line)
    # P5-111 — the statement lines of kotlin_outer, which the line hooks make steppable.
    add_line = next(i + 1 for i, line in enumerate(source) if "hits += times" in line)
    call_line = next(i + 1 for i, line in enumerate(source) if "val inner = hook.callWith(times)" in line)
    return_line = next(i + 1 for i, line in enumerate(source) if 'return "outer:' in line)
    commands = "bt\nlv\nmv\ns\ns\ns\ns\nbt\nlv\nmv\nc\nc\nc\n"
    log = LOGS / f"{log_name}.log"
    result = subprocess.run([str(ENGINE), "--headless", "-d", "-b", f"res://scripts/break_store.kt:{outer}", "--path",
                             str(PROJECT), "res://scene/break_probe.tscn"], cwd=ROOT, input=commands, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    log.write_text(result.stdout)
    out = result.stdout
    needed = [
        "Debugger Break, Reason: 'Breakpoint'",
        f"*Frame 0 - res://scripts/break_store.kt:{outer} in function 'kotlin_outer'",
        "note: probe\ntimes: 3",
        "label: under-debugger\nhits: 0",
        # P5-111 — "step" walks kotlin_outer's own lines before the lambda it calls.
        f"*Frame 0 - res://scripts/break_store.kt:{add_line} in function 'kotlin_outer'",
        f"*Frame 0 - res://scripts/break_store.kt:{call_line} in function 'kotlin_outer'",
        "*Frame 0 - res://scene/break_probe.gd:",
        f"*Frame 0 - res://scripts/break_store.kt:{inner} in function 'kotlin_inner'\n"
        f" Frame 1 - res://scripts/break_store.kt:{call_line} in function 'kotlin_outer'",
        "value: 3",
        "label: under-debugger\nhits: 3",
        "BREAK_ANSWER outer:probe:3:true",
        "BREAK_RESULT failures=0",
    ]
    missing = [n for n in needed if n not in out]
    if missing or result.returncode != 0:
        raise RuntimeError(f"{log_name}: exit {result.returncode}, missing {missing[:2]}; see {log}")
    # P5-111 — a breakpoint on a *body* line, and "next" over a line whose call runs a GDScript lambda and another
    # Kotlin method: it must land on the following line of the same frame, with the inner call's effect visible.
    line_log = LOGS / f"{log_name}-line.log"
    line_run = subprocess.run([str(ENGINE), "--headless", "-d", "-b", f"res://scripts/break_store.kt:{call_line}", "--path",
                               str(PROJECT), "res://scene/break_probe.tscn"], cwd=ROOT, input="bt\nmv\nn\nbt\nmv\nlv\np times * 2 + hits\np note.to_upper()\np label.length() + times\np set(\"hits\", 99)\nc\nc\nc\n",
                              text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    line_log.write_text(line_run.stdout)
    line_needed = [
        f"*Frame 0 - res://scripts/break_store.kt:{call_line} in function 'kotlin_outer'",
        "label: under-debugger\nhits: 3",
        f"*Frame 0 - res://scripts/break_store.kt:{return_line} in function 'kotlin_outer'",
        "label: under-debugger\nhits: 6",
        # P5-112 — the body local `inner`, declared on the line `next` stepped over, is now a local of the frame.
        "inner: true",
        # P5-113 — composite expressions through the engine's Expression evaluator over locals and members; a
        # mutating call is refused (const calls only), so the run ends with hits still 6.
        "debug> 12\n", "debug> PROBE\n", "debug> 17\n",
        # P5-114 — fields with no statically named type, read dynamically (the lateinit one is not listed).
        'hits: 3\ncontinuationTrace: \nrecent: ["first"]\norigin: (spawn, 7)\nwarm: <lazy: not initialized>\nheavy: <lazy: not initialized>',
        # P5-115 — `by lazy` members: `warm` initialized by kotlin_inner (run by the `next`), `heavy` still not, and
        # reading them never ran an initializer.
        'hits: 6\ncontinuationTrace: \nrecent: ["first"]\norigin: (spawn, 7)\nwarm: 42\nheavy: <lazy: not initialized>',
        "BREAK_ANSWER outer:probe:3:true state=script=BreakStore label=under-debugger hits=6",
        "BREAK_RESULT failures=0",
    ]
    line_missing = [n for n in line_needed if n not in line_run.stdout]
    if "later:" in line_run.stdout:
        line_missing.append("the unassigned lateinit field `later` was listed")
    if line_missing or line_run.returncode != 0:
        raise RuntimeError(f"{log_name}: body-line break exit {line_run.returncode}, missing {line_missing[:2]}; see {line_log}")
    # P5-119 — locals a body binds without `val x = …`: a destructuring declaration, a `for` variable, a lambda parameter
    # (the lambda body's first line is a breakpoint site too). Breakpoints inside the loop and inside the lambda.
    loop_line = next(i + 1 for i, line in enumerate(source) if "total += step * first - second" in line)
    lambda_line = next(i + 1 for i, line in enumerate(source) if "total += unit" in line)
    it_line = next(i + 1 for i, line in enumerate(source) if "total += it" in line)
    scope_log = LOGS / f"{log_name}-scopes.log"
    scope_run = subprocess.run([str(ENGINE), "--headless", "-d", "-b",
                                f"res://scripts/break_store.kt:{loop_line},res://scripts/break_store.kt:{lambda_line},"
                                f"res://scripts/break_store.kt:{it_line}",
                                "--path", str(PROJECT), "res://scene/break_probe.tscn"], cwd=ROOT,
                               input="lv\nc\nc\nc\nlv\nc\nlv\nc\nc\n", text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    scope_log.write_text(scope_run.stdout)
    scope_needed = [
        f"*Frame 0 - res://scripts/break_store.kt:{loop_line} in function 'kotlin_tally'",
        "n: 3\nfirst: 3\nsecond: 2\ntotal: 0\nstep: 1",
        f"*Frame 0 - res://scripts/break_store.kt:{lambda_line} in function 'kotlin_tally'",
        "n: 3\nfirst: 3\nsecond: 2\ntotal: 12\nunit: 1",
        # P5-125 — the implicit `it` of a lambda whose body uses it.
        f"*Frame 0 - res://scripts/break_store.kt:{it_line} in function 'kotlin_tally'",
        "n: 3\nfirst: 3\nsecond: 2\ntotal: 13\nit: 2",
        "BREAK_TALLY 15",
        "BREAK_RESULT failures=0",
    ]
    scope_missing = [n for n in scope_needed if n not in scope_run.stdout]
    if scope_missing or scope_run.returncode != 0:
        raise RuntimeError(f"{log_name}: scope locals exit {scope_run.returncode}, missing {scope_missing[:2]}; see {scope_log}")
    # P5-140 — a local declared without an initializer (`val base: Long`) is listed from the statement after its first
    # assignment in the declaring block; `pending`, assigned in both if/else bodies, is listed after them (P5-148).
    sum_line = next(i + 1 for i, line in enumerate(source) if "val sum = base + pending" in line)
    return_sum = sum_line + 1
    deferred_log = LOGS / f"{log_name}-deferred.log"
    deferred_run = subprocess.run([str(ENGINE), "--headless", "-d", "-b",
                                   f"res://scripts/break_store.kt:{sum_line},res://scripts/break_store.kt:{return_sum}",
                                   "--path", str(PROJECT), "res://scene/break_probe.tscn"], cwd=ROOT,
                                  input="lv\nc\nlv\nc\n" + "c\n" * 10, text=True, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, timeout=120)
    deferred_log.write_text(deferred_run.stdout)
    deferred_needed = [
        f"*Frame 0 - res://scripts/break_store.kt:{sum_line} in function 'kotlin_deferred'",
        # P5-148 — `pending` is assigned in both branches of its if/else, so it is listed after it too.
        "n: 4\nbase: 40\npending: 1\n",
        f"*Frame 0 - res://scripts/break_store.kt:{return_sum} in function 'kotlin_deferred'",
        "n: 4\nbase: 40\npending: 1\nsum: 41",
        "BREAK_DEFERRED 41",
        "BREAK_RESULT failures=0",
    ]
    deferred_missing = [n for n in deferred_needed if n not in deferred_run.stdout]
    if deferred_missing or deferred_run.returncode != 0:
        raise RuntimeError(f"{log_name}: deferred locals exit {deferred_run.returncode}, missing {deferred_missing[:2]}; see {deferred_log}")
    # P5-147 — a brace-less `if` body whose call continues on the next line: a breakpoint on its first line stops
    # with the locals. `next` reaches the argument continuation, then `return total` with the new value.
    wrapped_line = next(i + 1 for i, line in enumerate(source) if "total += listOf(n," in line)
    wrapped_argument = wrapped_line + 1
    wrapped_return = wrapped_line + 2
    wrapped_log = LOGS / f"{log_name}-wrapped.log"
    wrapped_run = subprocess.run([str(ENGINE), "--headless", "-d", "-b", f"res://scripts/break_store.kt:{wrapped_line}",
                                  "--path", str(PROJECT), "res://scene/break_probe.tscn"], cwd=ROOT,
                                 input="lv\nn\nlv\nn\nlv\nc\n" + "c\n" * 10, text=True, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, timeout=120)
    wrapped_log.write_text(wrapped_run.stdout)
    wrapped_needed = [
        f"*Frame 0 - res://scripts/break_store.kt:{wrapped_line} in function 'kotlin_wrapped'",
        "n: 4\ntotal: 0",
        f"*Frame 0 - res://scripts/break_store.kt:{wrapped_argument} in function 'kotlin_wrapped'",
        f"*Frame 0 - res://scripts/break_store.kt:{wrapped_return} in function 'kotlin_wrapped'",
        "n: 4\ntotal: 12",
        "BREAK_WRAPPED 12",
        "BREAK_RESULT failures=0",
    ]
    wrapped_missing = [n for n in wrapped_needed if n not in wrapped_run.stdout]
    wrapped_stops = re.findall(
        r"^\*Frame 0 - res://scripts/break_store.kt:(\d+) in function 'kotlin_wrapped'\n"
        r'Enter "help" for assistance.\ndebug> n: 4\ntotal: (\d+)\n', wrapped_run.stdout, re.M)
    if (wrapped_stops != [(str(wrapped_line), "0"), (str(wrapped_argument), "0"), (str(wrapped_return), "12")] or
            wrapped_missing or wrapped_run.returncode != 0):
        raise RuntimeError(f"{log_name}: wrapped body exit {wrapped_run.returncode}, missing {wrapped_missing[:2]}; see {wrapped_log}")
    # P5-148 — `sign`/`size` are assigned in every branch of an if/else chain and listed after it; `maybe`, assigned
    # only by an `if` without `else`, is not listed until its plain assignment.
    maybe_line = next(i + 1 for i, line in enumerate(source) if line.strip() == "if (n > 1) maybe = n")
    tail_line = next(i + 1 for i, line in enumerate(source) if line.strip() == "return sign * (maybe + n) + size - 2")
    chain_log = LOGS / f"{log_name}-branch-assigned.log"
    chain_run = subprocess.run([str(ENGINE), "--headless", "-d", "-b",
                                f"res://scripts/break_store.kt:{maybe_line},res://scripts/break_store.kt:{tail_line}",
                                "--path", str(PROJECT), "res://scene/break_probe.tscn"], cwd=ROOT,
                               input="lv\nc\nlv\nc\n" + "c\n" * 10, text=True, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, timeout=120)
    chain_log.write_text(chain_run.stdout)
    chain_needed = [
        f"*Frame 0 - res://scripts/break_store.kt:{maybe_line} in function 'kotlin_branch_assigned'",
        "n: 7\nsign: 1\nsize: 2\ndebug>",
        f"*Frame 0 - res://scripts/break_store.kt:{tail_line} in function 'kotlin_branch_assigned'",
        "n: 7\nsign: 1\nsize: 2\nmaybe: 1000",
        "BREAK_BRANCH_ASSIGNED 1007",
        "BREAK_RESULT failures=0",
    ]
    chain_missing = [n for n in chain_needed if n not in chain_run.stdout.replace("\ndebug> ", "\ndebug>")]
    if chain_missing or chain_run.returncode != 0:
        raise RuntimeError(f"{log_name}: branch-assigned locals exit {chain_run.returncode}, missing {chain_missing[:2]}; see {chain_log}")
    # P5-152 — `tier`, assigned by every branch of a `when` with `else`, is listed after it; `parity`, assigned by a
    # `when` without `else`, is not listed until its plain assignment.
    parity_line = next(i + 1 for i, line in enumerate(source) if line.strip() == "parity = n % 2L")
    when_return = parity_line + 1
    when_log = LOGS / f"{log_name}-when-assigned.log"
    when_run = subprocess.run([str(ENGINE), "--headless", "-d", "-b",
                               f"res://scripts/break_store.kt:{parity_line},res://scripts/break_store.kt:{when_return}",
                               "--path", str(PROJECT), "res://scene/break_probe.tscn"], cwd=ROOT,
                              input="lv\nc\nlv\nc\n" + "c\n" * 10, text=True, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=120)
    when_log.write_text(when_run.stdout)
    when_needed = [
        f"*Frame 0 - res://scripts/break_store.kt:{parity_line} in function 'kotlin_when_assigned'",
        "n: 7\ntier: 1\ndebug>",
        f"*Frame 0 - res://scripts/break_store.kt:{when_return} in function 'kotlin_when_assigned'",
        "n: 7\ntier: 1\nparity: 1",
        "BREAK_WHEN_ASSIGNED 101",
        "BREAK_RESULT failures=0",
    ]
    when_missing = [n for n in when_needed if n not in when_run.stdout.replace("\ndebug> ", "\ndebug>")]
    if when_missing or when_run.returncode != 0:
        raise RuntimeError(f"{log_name}: when-assigned locals exit {when_run.returncode}, missing {when_missing[:2]}; see {when_log}")
    # P5-161 — a `for` and a `while` as brace-less bodies stop with their locals, and `n` steps over the whole loop.
    for_line = next(i + 1 for i, line in enumerate(source) if line.strip() == "for (i in 1..n) total += i")
    while_line = next(i + 1 for i, line in enumerate(source) if line.strip() == "while (total < 100) total *= 2")
    compound_log = LOGS / f"{log_name}-compound.log"
    compound_run = subprocess.run([str(ENGINE), "--headless", "-d", "-b",
                                   f"res://scripts/break_store.kt:{for_line},res://scripts/break_store.kt:{while_line}",
                                   "--path", str(PROJECT), "res://scene/break_probe.tscn"], cwd=ROOT,
                                  input="lv\nn\nc\nlv\nc\n" + "c\n" * 10, text=True, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, timeout=120)
    compound_log.write_text(compound_run.stdout)
    compound_needed = [
        f"*Frame 0 - res://scripts/break_store.kt:{for_line} in function 'kotlin_compound'",
        "n: 4\ntotal: 0",
        f"*Frame 0 - res://scripts/break_store.kt:{for_line + 1} in function 'kotlin_compound'",
        f"*Frame 0 - res://scripts/break_store.kt:{while_line} in function 'kotlin_compound'",
        "n: 4\ntotal: 10",
        "BREAK_COMPOUND 160",
        "BREAK_RESULT failures=0",
    ]
    compound_missing = [n for n in compound_needed if n not in compound_run.stdout]
    if compound_missing or compound_run.returncode != 0:
        raise RuntimeError(f"{log_name}: compound bodies exit {compound_run.returncode}, missing {compound_missing[:2]}; see {compound_log}")
    # The enclosing body may be brace-less even when its inner compound statement has braces. Stop on the inner
    # entry, step into it, then next through catch/finally and repeated do-loop iterations without reading delegates.
    structured_lines = [
        next(i + 1 for i, line in enumerate(source) if line.strip() == marker)
        for marker in ("if (n == 4L) {", "when (n) {", "try {",
                       "total += problem.message?.length?.toLong() ?: 0L", "do {")
    ]
    nested_if, nested_when, nested_try, catch_line, nested_do = structured_lines
    structured_log = LOGS / f"{log_name}-structured.log"
    structured_run = subprocess.run(
        [str(ENGINE), "--headless", "-d", "-b",
         ",".join(f"res://scripts/break_store.kt:{line}" for line in structured_lines),
         "--path", str(PROJECT), "res://scene/break_probe.tscn"],
        cwd=ROOT, input=("lv\ns\nlv\nc\n" "lv\nc\n" "lv\ns\nlv\nc\n" "lv\nn\nlv\nc\n"
                         "lv\ns\nlv\nn\nlv\nc\n" + "c\n" * 20),
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    structured_log.write_text(structured_run.stdout)
    expected_stops = [
        (nested_if, "total: 0"),
        (nested_if + 1, "total: 0"),
        (nested_when, "total: 1"),
        (nested_try, "total: 11"),
        (nested_try + 1, "total: 11"),
        (catch_line, "total: 11\nlazyLocal: <delegated value>\nproblem: BreakProbeException"),
        (catch_line + 2, "total: 15"),
        (nested_do, "total: 45"),
        (nested_do + 1, "total: 45"),
        (nested_do + 1, "total: 46"),
    ]
    stops = structured_run.stdout.split("Debugger Break, Reason: 'Breakpoint'\n")[1:]
    if len(stops) < len(expected_stops):
        raise RuntimeError(f"{log_name}: expected {len(expected_stops)} structured stops; see {structured_log}")
    for stop, (line, locals_text) in zip(stops, expected_stops):
        frame = f"*Frame 0 - res://scripts/break_store.kt:{line} in function 'kotlin_structured_body'"
        if not stop.startswith(frame + "\n") or f"n: 4\n{locals_text}\n" not in stop:
            raise RuntimeError(f"{log_name}: missing structured stop or locals at break_store.kt:{line}; see {structured_log}")
    structured_out = structured_run.stdout
    if (structured_run.returncode or re.search(r"ERROR:|BREAK_FAIL", structured_out) or
            "lazyLocal: <delegated value>" not in structured_out or
            re.search(r"lazyLocal: (?!<delegated value>)", structured_out) or
            "BREAK_STRUCTURED [1050, 1157, 999]" not in structured_out or
            "BREAK_RESULT failures=0" not in structured_out or
            not re.search(r"script counters: created=1 freed=1 .*instance_create=1 .*instance_free=1 .*instances_alive=0",
                          structured_out)):
        raise RuntimeError(f"{log_name}: structured body behavior or cleanup failed; see {structured_log}")
    # Exercise the conditions in their actual evaluation order. Explicit breakpoints on the skipped operands
    # make eager evaluation observable. Step into the unbraced inner if, and next from a condition to its body.
    conditions_start = next(i for i, line in enumerate(source) if "fun kotlin_condition_sites(" in line)

    def condition_line(marker):
        return next(i + 1 for i in range(conditions_start, len(source)) if source[i].strip() == marker)

    first_test = condition_line("0L < n &&")
    null_test = condition_line("text != null &&")
    final_test = condition_line("2L < n")
    smart_cast_body = condition_line("total += text.length")
    inner_if = condition_line("if (n == 4L)")
    inner_body = condition_line("total += 10L")
    first_case = condition_line("4L,")
    second_case = condition_line("5L -> total += 100L")
    loop_test = condition_line("1L > rounds")
    condition_stops = [
        (first_test, 4, 0, "s"), (null_test, 4, 0, "s"), (final_test, 4, 0, "n"), (smart_cast_body, 4, 0, "c"),
        (inner_if, 4, 4, "s"), (inner_body, 4, 4, "c"), (first_case, 4, 14, "c"),
        (loop_test, 4, 114, "c"), (loop_test, 4, 114, "c"),
        (first_test, 5, 0, "c"), (inner_if, 5, 0, "c"), (first_case, 5, 20, "c"), (second_case, 5, 20, "c"),
        (first_test, -1, 0, "c"), (first_case, -1, -1, "c"), (second_case, -1, -1, "c"),
    ]
    condition_breaks = (first_test, final_test, inner_if, first_case, second_case, loop_test)
    condition_log = LOGS / f"{log_name}-conditions.log"
    condition_run = subprocess.run(
        [str(ENGINE), "--headless", "-d", "-b",
         ",".join(f"res://scripts/break_store.kt:{line}" for line in condition_breaks),
         "--path", str(PROJECT), "res://scene/break_probe.tscn"],
        cwd=ROOT, input="".join(f"lv\n{action}\n" for _, _, _, action in condition_stops) + "c\n" * 10,
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    condition_out = condition_run.stdout
    condition_log.write_text("\n".join(line.rstrip() for line in condition_out.splitlines()) + "\n")
    stops = condition_out.split("Debugger Break, Reason: 'Breakpoint'\n")[1:]
    if len(stops) != len(condition_stops):
        raise RuntimeError(f"{log_name}: expected {len(condition_stops)} condition stops, got {len(stops)}; see {condition_log}")
    for stop, (line, n, total, _) in zip(stops, condition_stops):
        frame = f"*Frame 0 - res://scripts/break_store.kt:{line} in function 'kotlin_condition_sites'"
        if not stop.startswith(frame + "\n") or f"debug> n: {n}\n" not in stop or f"\ntotal: {total}\n" not in stop:
            raise RuntimeError(f"{log_name}: missing condition stop or locals at break_store.kt:{line}; see {condition_log}")
    loop_stops = [stop for stop, (line, _, _, _) in zip(stops, condition_stops) if line == loop_test]
    if ("\nrounds: 0\n" not in loop_stops[0] or "\nrounds: 1\n" not in loop_stops[1] or
            condition_run.returncode or re.search(r"ERROR:|BREAK_FAIL", condition_out) or
            "BREAK_CONDITIONS [115, 120, 999]" not in condition_out or "BREAK_RESULT failures=0" not in condition_out):
        raise RuntimeError(f"{log_name}: control-flow behavior failed; see {condition_log}")
    # Compiler IR continuations: Byte literal context, positional and reordered named arguments,
    # and selectors/fallback on the two mutually exclusive safe-call paths.
    continuation_start = next(i for i, line in enumerate(source) if "fun kotlin_continuation_sites(" in line)

    def continuation_line(marker):
        return next(i + 1 for i in range(continuation_start, len(source)) if source[i].strip() == marker)

    initializer = continuation_line("5")
    argument = continuation_line("7,")
    next_argument = continuation_line('continuationPart("p", 2),')
    named_second = continuation_line('second = continuationPart("s", 4),')
    named_first = continuation_line('first = continuationPart("f", 1),')
    drop = continuation_line("?.drop(1)")
    uppercase = continuation_line("?.uppercase()")
    fallback = continuation_line("?: continuationFallback()")
    leading = [initializer, argument, next_argument, named_second, named_first]
    expected = leading + [drop, uppercase] + leading + [fallback]
    # The second positional argument has no explicit breakpoint. Next from the first has to find it.
    breakpoints = (initializer, argument, named_second, named_first, drop, uppercase, fallback)
    actions = ["n" if line == argument else "c" for line in expected]
    trace_before = ["", "", "", "p", "ps", "psfr", "psfr", "", "", "", "p", "ps", "psfr"]
    continuation_log = LOGS / f"{log_name}-continuations.log"
    continuation_run = subprocess.run(
        [str(ENGINE), "--headless", "-d", "-b",
         ",".join(f"res://scripts/break_store.kt:{line}" for line in breakpoints),
         "--path", str(PROJECT), "res://scene/break_probe.tscn"],
        cwd=ROOT, input="".join(f"mv\n{action}\n" for action in actions) + "c\n" * 10,
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    continuation_out = continuation_run.stdout
    continuation_log.write_text("\n".join(line.rstrip() for line in continuation_out.splitlines()) + "\n")
    actual = re.findall(r"^\*Frame 0 - res://scripts/break_store.kt:(\d+) in function 'kotlin_continuation_sites'$",
                        continuation_out, re.M)
    traces = re.findall(r"^(?:debug> )?continuationTrace:[ \t]*(.*)$", continuation_out, re.M)
    if (list(map(int, actual)) != expected or traces != trace_before or continuation_run.returncode or
            re.search(r"ERROR:|BREAK_FAIL", continuation_out) or
            'BREAK_CONTINUATIONS ["5:72:14:BC:psfr", "5:72:14:fallback:psfre"]' not in continuation_out or
            "BREAK_RESULT failures=0" not in continuation_out):
        raise RuntimeError(f"{log_name}: expected continuation stops {expected}, got {actual}; see {continuation_log}")
    # The callback literal remains an inline argument. Break on its opening line only
    # when invoked, and observe the side effects before the return and spread operands.
    inline_start = next(i for i, line in enumerate(source) if "fun kotlin_inline_continuation(" in line)

    def inline_line(marker):
        return next(i + 1 for i in range(inline_start, len(source)) if source[i].strip() == marker)

    entry = inline_line("{")
    non_local_return = inline_line("continuationExit()")
    labeled_return = inline_line('continuationPart("l", 4)')
    condition = inline_line("continuationCondition()")
    alternative = inline_line("continuationOr()")
    spread = inline_line("*continuationArray(),")
    inline_breakpoints = (entry, non_local_return, labeled_return, condition, alternative, spread)
    inline_expected = [spread, entry, non_local_return, entry, labeled_return, condition, alternative, spread]
    inline_trace = ["", "", "i", "", "i", "il", "ilb", "ilbo"]
    inline_log = LOGS / f"{log_name}-inline-continuations.log"
    inline_run = subprocess.run(
        [str(ENGINE), "--headless", "-d", "-b",
         ",".join(f"res://scripts/break_store.kt:{line}" for line in inline_breakpoints),
         "--path", str(PROJECT), "res://scene/break_probe.tscn"],
        cwd=ROOT, input="mv\nc\n" * len(inline_expected) + "c\n" * 10,
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    inline_out = inline_run.stdout
    inline_log.write_text("\n".join(line.rstrip() for line in inline_out.splitlines()) + "\n")
    inline_actual = re.findall(
        r"^\*Frame 0 - res://scripts/break_store.kt:(\d+) in function 'kotlin_inline_continuation'$", inline_out, re.M)
    traces = re.findall(r"^(?:debug> )?continuationTrace:[ \t]*(.*)$", inline_out, re.M)
    if (list(map(int, inline_actual)) != inline_expected or traces != inline_trace or inline_run.returncode or
            re.search(r"ERROR:|BREAK_FAIL", inline_out) or
            'BREAK_INLINE_CONTINUATIONS ["0:false:true:5:a", "early:in", "4:true:true:5:ilboa"]' not in inline_out or
            "BREAK_RESULT failures=0" not in inline_out):
        raise RuntimeError(f"{log_name}: expected inline continuation stops {inline_expected}, got {inline_actual}; see {inline_log}")
    # Callable references stop before their bound receiver is evaluated. SAM conversions stop
    # on creation, preserve the adapted function, and do not run on a skipped short-circuit branch.
    callable_start = next(i for i, line in enumerate(source) if "fun kotlin_callable_continuations(" in line)
    reference_lines = [
        i + 1 for i in range(callable_start, len(source))
        if source[i].strip() in ("continuationBoundReceiver(", "String::length",
                                 "::continuationReference,", '{ continuationPart("l", 6) },')
    ]
    bound, unbound, inlined, converted, adapted = reference_lines
    callable_expected = [bound, unbound, inlined, adapted, bound, unbound, inlined, converted, adapted]
    callable_trace = ["", "b", "b", "br", "", "b", "b", "br", "brsl"]
    callable_log = LOGS / f"{log_name}-callable-continuations.log"
    callable_run = subprocess.run(
        [str(ENGINE), "--headless", "-d", "-b",
         ",".join(f"res://scripts/break_store.kt:{line}" for line in reference_lines),
         "--path", str(PROJECT), "res://scene/break_probe.tscn"],
        cwd=ROOT, input="mv\nc\n" * len(callable_expected) + "c\n" * 10,
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    callable_out = callable_run.stdout
    callable_log.write_text("\n".join(line.rstrip() for line in callable_out.splitlines()) + "\n")
    callable_actual = re.findall(
        r"^\*Frame 0 - res://scripts/break_store.kt:(\d+) in function 'kotlin_callable_continuations'$",
        callable_out, re.M)
    traces = re.findall(r"^(?:debug> )?continuationTrace:[ \t]*(.*)$", callable_out, re.M)
    if (list(map(int, callable_actual)) != callable_expected or traces != callable_trace or callable_run.returncode or
            re.search(r"ERROR:|BREAK_FAIL", callable_out) or
            'BREAK_CALLABLE_CONTINUATIONS ["length:5:4:6:false:true:brsr", "length:5:4:6:true:true:brslsr"]'
            not in callable_out or "BREAK_RESULT failures=0" not in callable_out):
        raise RuntimeError(f"{log_name}: expected callable and SAM stops {callable_expected} with traces "
                           f"{callable_trace}, got {callable_actual} with {traces}; see {callable_log}")
    # Explicit casts and type checks run on the source continuation before evaluating their operand.
    type_sites = [
        next(i + 1 for i, line in enumerate(source) if line.strip().startswith(f'continuationTypeValue("{tag}",'))
        for tag in ("c", "i", "n", "s")
    ]
    cast, check, inverted, strict = type_sites
    type_expected = [cast, check, inverted, cast, check, inverted, strict]
    type_trace = ["", "c", "ci", "", "c", "ci", "cin"]
    type_log = LOGS / f"{log_name}-type-continuations.log"
    type_run = subprocess.run(
        [str(ENGINE), "--headless", "-d", "-b",
         ",".join(f"res://scripts/break_store.kt:{line}" for line in type_sites),
         "--path", str(PROJECT), "res://scene/break_probe.tscn"],
        cwd=ROOT, input="mv\nc\n" * len(type_expected) + "c\n" * 10,
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    type_output = type_run.stdout
    type_log.write_text("\n".join(line.rstrip() for line in type_output.splitlines()) + "\n")
    type_actual = re.findall(
        r"^\*Frame 0 - res://scripts/break_store.kt:(\d+) in function 'kotlin_type_continuations'$", type_output, re.M)
    traces = re.findall(r"^(?:debug> )?continuationTrace:[ \t]*(.*)$", type_output, re.M)
    if (type_run.returncode or list(map(int, type_actual)) != type_expected or traces != type_trace or
            re.search(r"ERROR:|BREAK_FAIL", type_output) or "BREAK_RESULT failures=0" not in type_output):
        raise RuntimeError(f"{log_name}: expected type operator stops {type_expected} with {type_trace}, "
                           f"got {type_actual} with {traces}; see {type_log}")
    # A destructuring temporary evaluates before its component calls, and template text is not an operand.
    synthetic_start = next(i for i, line in enumerate(source) if "fun kotlin_synthetic_continuations(" in line)
    synthetic_sites = [
        next(i + 1 for i in range(synthetic_start, len(source)) if source[i].strip() == marker)
        for marker in ('continuationSyntheticPair()', 'left,', 'right,', '"$left/$right"', 'continuationInterpolation()')
    ]
    template_boundary = next(i + 1 for i in range(synthetic_start, len(source)) if source[i].strip().startswith('}:$label'))
    synthetic_trace = ["", "p", "pl", "plr", "plr"]
    synthetic_log = LOGS / f"{log_name}-synthetic-continuations.log"
    synthetic_run = subprocess.run(
        [str(ENGINE), "--headless", "-d", "-b",
         ",".join(f"res://scripts/break_store.kt:{line}" for line in (*synthetic_sites, template_boundary)),
         "--path", str(PROJECT), "res://scene/break_probe.tscn"],
        cwd=ROOT, input="mv\nc\n" * len(synthetic_sites) + "c\n" * 10,
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    synthetic_output = synthetic_run.stdout
    synthetic_log.write_text("\n".join(line.rstrip() for line in synthetic_output.splitlines()) + "\n")
    synthetic_actual = re.findall(
        r"^\*Frame 0 - res://scripts/break_store.kt:(\d+) in function 'kotlin_synthetic_continuations'$",
        synthetic_output, re.M)
    traces = re.findall(r"^(?:debug> )?continuationTrace:[ \t]*(.*)$", synthetic_output, re.M)
    if (synthetic_run.returncode or list(map(int, synthetic_actual)) != synthetic_sites or traces != synthetic_trace or
            re.search(r"ERROR:|BREAK_FAIL", synthetic_output) or "BREAK_RESULT failures=0" not in synthetic_output):
        raise RuntimeError(f"{log_name}: expected synthetic expression stops {synthetic_sites} with {synthetic_trace}, "
                           f"got {synthetic_actual} with {traces}; see {synthetic_log}")
    indexed_start = next(i for i, line in enumerate(source) if "fun kotlin_indexed_continuations(" in line)
    indexed_sites = [
        next(i + 1 for i in range(indexed_start, len(source)) if source[i].strip() == marker)
        for marker in ("continuationIndex()", "continuationIncrement()")
    ]
    indexed_log = LOGS / f"{log_name}-indexed-continuations.log"
    indexed_run = subprocess.run(
        [str(ENGINE), "--headless", "-d", "-b",
         ",".join(f"res://scripts/break_store.kt:{line}" for line in indexed_sites),
         "--path", str(PROJECT), "res://scene/break_probe.tscn"],
        cwd=ROOT, input="mv\nc\n" * len(indexed_sites) + "c\n" * 10,
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    indexed_output = indexed_run.stdout
    indexed_log.write_text("\n".join(line.rstrip() for line in indexed_output.splitlines()) + "\n")
    indexed_actual = re.findall(
        r"^\*Frame 0 - res://scripts/break_store.kt:(\d+) in function 'kotlin_indexed_continuations'$",
        indexed_output, re.M)
    traces = re.findall(r"^(?:debug> )?continuationTrace:[ \t]*(.*)$", indexed_output, re.M)
    if (indexed_run.returncode or list(map(int, indexed_actual)) != indexed_sites or traces != ["", "x"] or
            re.search(r"ERROR:|BREAK_FAIL", indexed_output) or "BREAK_RESULT failures=0" not in indexed_output):
        raise RuntimeError(f"{log_name}: expected indexed assignment stops {indexed_sites}, got {indexed_actual} "
                           f"with traces {traces}; see {indexed_log}")
    updates_start = next(i for i, line in enumerate(source) if "fun kotlin_indexed_updates(" in line)
    updates_sites = [
        next(i + 1 for i in range(updates_start, len(source))
             if re.match(rf'continuationUpdate(?:Index|Value)\("{tag}"', source[i].strip()))
        for tag in "abcdefghijkl"
    ]
    elvis_start = next(i for i, line in enumerate(source) if "fun kotlin_split_elvis(" in line)
    elvis_operator = next(i + 1 for i in range(elvis_start, len(source)) if source[i].strip() == "?:")
    elvis_fallback = next(i + 1 for i in range(elvis_start, len(source))
                          if source[i].strip() == "continuationElvisFallback()")
    lowered_sites = [(line, "kotlin_indexed_updates") for line in updates_sites] + [(elvis_fallback, "kotlin_split_elvis")]
    lowered_traces = ["abcdefghijkl"[:i] for i in range(12)] + ["s"]
    lowered_log = LOGS / f"{log_name}-lowered-updates.log"
    lowered_run = subprocess.run(
        [str(ENGINE), "--headless", "-d", "-b",
         ",".join(f"res://scripts/break_store.kt:{line}" for line in (*updates_sites, elvis_operator, elvis_fallback)),
         "--path", str(PROJECT), "res://scene/break_probe.tscn"],
        cwd=ROOT, input="mv\nc\n" * len(lowered_sites) + "c\n" * 10,
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    lowered_output = lowered_run.stdout
    lowered_log.write_text("\n".join(line.rstrip() for line in lowered_output.splitlines()) + "\n")
    lowered_actual = [(int(line), name) for line, name in re.findall(
        r"^\*Frame 0 - res://scripts/break_store.kt:(\d+) in function '([^']+)'$", lowered_output, re.M)]
    traces = re.findall(r"^(?:debug> )?continuationTrace:[ \t]*(.*)$", lowered_output, re.M)
    if (lowered_run.returncode or lowered_actual != lowered_sites or traces != lowered_traces or
            re.search(r"ERROR:|BREAK_FAIL", lowered_output) or "BREAK_RESULT failures=0" not in lowered_output):
        raise RuntimeError(f"{log_name}: expected lowered update and Elvis stops {lowered_sites}, got {lowered_actual} "
                           f"with traces {traces}; see {lowered_log}")
    split_start = next(i for i, line in enumerate(source) if "fun kotlin_split_operators(" in line)
    split_markers = [f'continuationBoolean("{tag}", {value})' for tag, value in
                     (("a", "enabled"), ("b", "true"), ("c", "!enabled"), ("d", "true"))]
    split_markers += ["drop(1)", "uppercase()", "length"]
    split_sites = [next(i + 1 for i in range(split_start, len(source)) if source[i].strip() == marker)
                   for marker in split_markers]
    split_boundaries = [i + 1 for i in range(split_start, split_sites[-1]) if source[i].strip() in {"?.", "."}]
    a, b, c, d, drop, uppercase, length = split_sites
    # The false run skips the AND RHS and both safe selectors, then the true run executes them.
    split_expected = [a, c, length, a, b, c, d, drop, uppercase, length]
    split_traces = ["", "a", "acr", "", "a", "ab", "abc", "abcdr", "abcdr", "abcdr"]
    split_log = LOGS / f"{log_name}-split-operators.log"
    split_run = subprocess.run(
        [str(ENGINE), "--headless", "-d", "-b",
         ",".join(f"res://scripts/break_store.kt:{line}" for line in (*split_sites, *split_boundaries)),
         "--path", str(PROJECT), "res://scene/break_probe.tscn"],
        cwd=ROOT, input="mv\nc\n" * len(split_expected) + "c\n" * 10,
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    split_output = split_run.stdout
    split_log.write_text("\n".join(line.rstrip() for line in split_output.splitlines()) + "\n")
    split_actual = [(int(line), name) for line, name in re.findall(
        r"^\*Frame 0 - res://scripts/break_store.kt:(\d+) in function '([^']+)'$", split_output, re.M)]
    split_expected_frames = [(line, "kotlin_split_operators") for line in split_expected]
    traces = re.findall(r"^(?:debug> )?continuationTrace:[ \t]*(.*)$", split_output, re.M)
    if (split_run.returncode or split_actual != split_expected_frames or traces != split_traces or
            re.search(r"ERROR:|BREAK_FAIL", split_output) or "BREAK_RESULT failures=0" not in split_output):
        raise RuntimeError(f"{log_name}: expected split operator stops {split_expected} with {split_traces}, "
                           f"got {split_actual} with {traces}; see {split_log}")
    trivia_start = next(i for i, line in enumerate(source) if "fun kotlin_operator_trivia(" in line)
    trivia_sites = [next(i + 1 for i in range(trivia_start, len(source)) if source[i].strip() == marker)
                    for marker in ("drop(1)", "continuationElvisFallback()", "length")]
    trivia_boundaries = [i + 1 for i in range(trivia_start, trivia_sites[-1])
                         if source[i].strip() in {"?.", "?:", "."} or
                         source[i].strip().startswith(("//", "/*", "*/")) or not source[i].strip()]
    drop, fallback, length = trivia_sites
    trivia_expected = [(line, "kotlin_operator_trivia") for line in (fallback, length, drop, length)]
    trivia_traces = ["r", "rfr", "r", "rr"]
    trivia_log = LOGS / f"{log_name}-operator-trivia.log"
    trivia_run = subprocess.run(
        [str(ENGINE), "--headless", "-d", "-b",
         ",".join(f"res://scripts/break_store.kt:{line}" for line in (*trivia_sites, *trivia_boundaries)),
         "--path", str(PROJECT), "res://scene/break_probe.tscn"],
        cwd=ROOT, input="mv\nc\n" * len(trivia_expected) + "c\n" * 10,
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    trivia_output = trivia_run.stdout
    trivia_log.write_text("\n".join(line.rstrip() for line in trivia_output.splitlines()) + "\n")
    trivia_actual = [(int(line), name) for line, name in re.findall(
        r"^\*Frame 0 - res://scripts/break_store.kt:(\d+) in function '([^']+)'$", trivia_output, re.M)]
    traces = re.findall(r"^(?:debug> )?continuationTrace:[ \t]*(.*)$", trivia_output, re.M)
    if (trivia_run.returncode or trivia_actual != trivia_expected or traces != trivia_traces or
            re.search(r"ERROR:|BREAK_FAIL", trivia_output) or "BREAK_RESULT failures=0" not in trivia_output):
        raise RuntimeError(f"{log_name}: expected trivia-separated stops {trivia_expected} with {trivia_traces}, "
                           f"got {trivia_actual} with {traces}; see {trivia_log}")
    trailing_start = next(i for i, line in enumerate(source) if "fun kotlin_trailing_operators(" in line)
    trailing_sites = [next(i + 1 for i in range(trailing_start, len(source)) if source[i].endswith(marker))
                      for marker in ("*/ drop(1)", "*/ continuationElvisFallback()", "*/ length")]
    drop, fallback, length = trailing_sites
    trailing_expected = [(line, "kotlin_trailing_operators") for line in (fallback, length, drop, length)]
    trailing_traces = ["r", "rfr", "r", "rr"]
    trailing_log = LOGS / f"{log_name}-trailing-operators.log"
    trailing_run = subprocess.run(
        [str(ENGINE), "--headless", "-d", "-b",
         ",".join(f"res://scripts/break_store.kt:{line}" for line in trailing_sites),
         "--path", str(PROJECT), "res://scene/break_probe.tscn"],
        cwd=ROOT, input="mv\nc\n" * len(trailing_expected) + "c\n" * 10,
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    trailing_output = trailing_run.stdout
    trailing_log.write_text("\n".join(line.rstrip() for line in trailing_output.splitlines()) + "\n")
    trailing_actual = [(int(line), name) for line, name in re.findall(
        r"^\*Frame 0 - res://scripts/break_store.kt:(\d+) in function '([^']+)'$", trailing_output, re.M)]
    traces = re.findall(r"^(?:debug> )?continuationTrace:[ \t]*(.*)$", trailing_output, re.M)
    if (trailing_run.returncode or trailing_actual != trailing_expected or traces != trailing_traces or
            re.search(r"ERROR:|BREAK_FAIL", trailing_output) or "BREAK_RESULT failures=0" not in trailing_output):
        raise RuntimeError(f"{log_name}: expected trailing operator stops {trailing_expected} with {trailing_traces}, "
                           f"got {trailing_actual} with {traces}; see {trailing_log}")
    unbraced_start = next(i for i, line in enumerate(source) if "fun kotlin_unbraced_operators(" in line)
    unbraced_sites = [next(i + 1 for i in range(unbraced_start, len(source))
                           if f'continuationPart("{tag}",' in source[i]) for tag in "abcd"]
    a, b, c, d = unbraced_sites
    group_boundaries = (c - 1, c + 1, d - 1, d + 1)
    unbraced_expected = [(line, "kotlin_unbraced_operators") for line in (b, d, a, c)]
    unbraced_traces = ["", "b", "", "a"]
    unbraced_log = LOGS / f"{log_name}-unbraced-operators.log"
    unbraced_run = subprocess.run(
        [str(ENGINE), "--headless", "-d", "-b",
         ",".join(f"res://scripts/break_store.kt:{line}" for line in (*unbraced_sites, *group_boundaries)),
         "--path", str(PROJECT), "res://scene/break_probe.tscn"],
        cwd=ROOT, input="mv\nc\n" * len(unbraced_expected) + "c\n" * 10,
        text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    unbraced_output = unbraced_run.stdout
    unbraced_log.write_text("\n".join(line.rstrip() for line in unbraced_output.splitlines()) + "\n")
    unbraced_actual = [(int(line), name) for line, name in re.findall(
        r"^\*Frame 0 - res://scripts/break_store.kt:(\d+) in function '([^']+)'$", unbraced_output, re.M)]
    traces = re.findall(r"^(?:debug> )?continuationTrace:[ \t]*(.*)$", unbraced_output, re.M)
    if (unbraced_run.returncode or unbraced_actual != unbraced_expected or traces != unbraced_traces or
            re.search(r"ERROR:|BREAK_FAIL", unbraced_output) or "BREAK_RESULT failures=0" not in unbraced_output):
        raise RuntimeError(f"{log_name}: expected unbraced branch stops {unbraced_expected} with {unbraced_traces}, "
                           f"got {unbraced_actual} with {traces}; see {unbraced_log}")
    def verify_continuation_stops(suffix, function, sites, expected, expected_traces):
        log = LOGS / f"{log_name}-{suffix}.log"
        run = subprocess.run(
            [str(ENGINE), "--headless", "-d", "-b",
             ",".join(f"res://scripts/break_store.kt:{line}" for line in sites),
             "--path", str(PROJECT), "res://scene/break_probe.tscn"],
            cwd=ROOT, input="mv\nc\n" * len(expected) + "c\n" * 10,
            text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        output = run.stdout
        log.write_text("\n".join(line.rstrip() for line in output.splitlines()) + "\n")
        stops = [(int(line), name) for line, name in re.findall(
            r"^\*Frame 0 - res://scripts/break_store.kt:(\d+) in function '([^']+)'$", output, re.M)]
        traces = re.findall(r"^(?:debug> )?continuationTrace:[ \t]*(.*)$", output, re.M)
        expected_stops = [(line, function) for line in expected]
        if (run.returncode or stops != expected_stops or traces != expected_traces or
                re.search(r"ERROR:|BREAK_FAIL", output) or "BREAK_RESULT failures=0" not in output):
            raise RuntimeError(f"{log_name}: expected {suffix} stops {expected_stops} with {expected_traces}, "
                               f"got {stops} with {traces}; see {log}")

    membership_start = next(i for i, line in enumerate(source) if "fun kotlin_membership_continuations(" in line)
    membership_lines = [
        next(i + 1 for i in range(membership_start, len(source)) if marker in source[i])
        for marker in ('continuationMembershipExtension("y", 4)', 'continuationMembershipMember("d", 4)',
                       'continuationMembershipMember("b", 4)')
    ]
    membership_label = next(i + 1 for i in range(membership_start, len(source)) if source[i].strip() == "in")
    negated, label, member = membership_lines
    verify_continuation_stops("membership-continuations", "kotlin_membership_continuations",
                              (*membership_lines, membership_label), (negated, label, member, label),
                              ["", "yxzs", "", "bacs"])

    property_update_start = next(i for i, line in enumerate(source) if "fun kotlin_custom_property_updates(" in line)
    property_update_lines = [
        next(i + 1 for i in range(property_update_start, len(source)) if source[i].strip() == marker)
        for marker in ("observed +=", "continuationPropertyDelta()", "observed", "observed--")
    ]
    property_safe_operator = next(i + 1 for i in range(property_update_start, len(source))
                                  if source[i].strip() == "?.")
    compound, delta, prefix, postfix = property_update_lines
    verify_continuation_stops("custom-property-updates", "kotlin_custom_property_updates",
                              (*property_update_lines, property_safe_operator),
                              (prefix, postfix, compound, delta, prefix, postfix),
                              ["ab", "abgisgc", "a", "ag", "agrpsb", "agrpsbgisgc"])

    custom_indexed_start = next(i for i, line in enumerate(source) if "fun kotlin_custom_indexed_updates(" in line)
    custom_indexed_sites = [
        next(i + 1 for i in range(custom_indexed_start, len(source)) if f'continuationIndexedAxis("{tag}",' in source[i])
        for tag in "xymnvw"
    ]
    custom_indexed_delta = next(i + 1 for i in range(custom_indexed_start, len(source))
                                if source[i].strip() == "continuationPropertyDelta()")
    custom_indexed_operator = next(i + 1 for i in range(custom_indexed_start, len(source))
                                    if source[i].strip() == "] +=")
    x, y, m, n, v, w = custom_indexed_sites
    verify_continuation_stops(
        "custom-indexed-updates", "kotlin_custom_indexed_updates",
        (*custom_indexed_sites, custom_indexed_delta, custom_indexed_operator),
        (m, n, v, w, x, y, custom_indexed_delta, m, n, v, w),
        ["b", "bm", "bmngdsc", "bmngdscv", "a", "ax", "axyg", "axygrpsb", "axygrpsbm",
         "axygrpsbmngdsc", "axygrpsbmngdscv"])

    nested_if_start = next(i for i, line in enumerate(source) if "fun kotlin_unbraced_negation(" in line)
    nested_if_leaves = [
        next(i + 1 for i in range(nested_if_start, len(source)) if f'!continuationDecision("{tag}",' in source[i])
        for tag in "abcdt"
    ]
    nested_if_line = next(i + 1 for i in range(nested_if_start, len(source))
                          if source[i].strip() == 'if (continuationBoolean("i", inner))')
    nested_else_line = next(i + 1 for i in range(nested_if_start, len(source))
                            if source[i].strip() == "else")
    a, b, c, d, t = nested_if_leaves
    verify_continuation_stops(
        "unbraced-nested-if", "kotlin_unbraced_negation",
        (*nested_if_leaves, nested_if_line, nested_else_line),
        (c, d, t, nested_if_line, b, d, t, nested_if_line, a, d, t),
        ["o", "oc!w", "oc!wd!w", "o", "oi", "oib!w", "oib!wd!w", "o", "oi", "oia!w", "oia!wd!w"])

    loops_start = next(i for i, line in enumerate(source) if "fun kotlin_unbraced_loops(" in line)
    a, b, c = [next(i + 1 for i in range(loops_start, len(source)) if f'continuationPart("{tag}",' in source[i])
               for tag in "abc"]
    verify_continuation_stops("unbraced-loops", "kotlin_unbraced_loops", (a, b, c, c - 1, c + 1),
                      (b, a, a, b, b, c, c),
                      ["w", "w", "waw", "wawaw", "wawawbd", "wawawbdbd", "wawawbdbdc"])

    x = next(i + 1 for i, line in enumerate(source) if 'continuationLoopCondition("x",' in line)
    y = next(i + 1 for i, line in enumerate(source) if 'continuationLoopCondition("y",' in line)
    z = next(i + 1 for i, line in enumerate(source) if 'continuationPart("z",' in line)
    verify_continuation_stops("loop-headers-destructuring", "kotlin_loop_header_and_destructuring",
                      (x, y, z, x + 1, y + 1, z - 1, z + 1), (x, y, x, x, x, y, y, z, z),
                      ["", "xb", "", "xa", "xaxa", "xaxaxb", "xaxaxbyb", "xaxaxbybylr", "xaxaxbybylrzlr"])

    range_source = next(i + 1 for i, line in enumerate(source) if line.strip() == "continuationForRange(rounds)")
    iterable_source = next(i + 1 for i, line in enumerate(source) if line.strip() == "continuationForValues(rounds)")
    verify_continuation_stops("for-sources", "kotlin_for_sources",
                      (range_source, iterable_source, range_source + 1, iterable_source - 1, iterable_source + 1,
                       iterable_source + 2),
                      (range_source, iterable_source, range_source, iterable_source), ["", "r", "", "r"])

    throw_call = next(i + 1 for i, line in enumerate(source) if line.strip() == 'continuationThrowValue("a")')
    throw_constructor = next(i + 1 for i, line in enumerate(source)
                             if line.strip() == 'IllegalArgumentException(continuationThrowLabel("b"))')
    verify_continuation_stops("throw-sources", "kotlin_throw_sources",
                              (throw_call, throw_constructor, throw_constructor + 1),
                              (throw_call, throw_constructor), ["s", "s"])

    return_constructor = next(i + 1 for i, line in enumerate(source) if 'Vector2i(continuationReturnPart("a",' in line)
    labeled_constructor = next(i + 1 for i, line in enumerate(source) if 'Vector2i(continuationReturnPart("c",' in line)
    verify_continuation_stops("return-sources", "kotlin_return_sources",
                              (return_constructor, return_constructor + 1, labeled_constructor, labeled_constructor + 1),
                              (return_constructor, labeled_constructor), ["s", "s"])

    def verify_continuation_locals(suffix, function, sites, expected_locals, marker):
        log = LOGS / f"{log_name}-{suffix}.log"
        run = subprocess.run(
            [str(ENGINE), "--headless", "-d", "-b",
             ",".join(f"res://scripts/break_store.kt:{line}" for line in dict.fromkeys(sites)),
             "--path", str(PROJECT), "res://scene/break_probe.tscn"],
            cwd=ROOT, input="lv\nc\n" * len(sites), text=True, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, timeout=120)
        output = run.stdout
        log.write_text("\n".join(line.rstrip() for line in output.splitlines()) + "\n")
        stops = re.findall(r"^\*Frame 0 - (.*)$", output, re.M)
        snapshots = re.findall(r'^Enter "help" for assistance\.\ndebug> (.*?)\ndebug>', output, re.M | re.S)
        expected_stops = [f"res://scripts/break_store.kt:{line} in function '{function}'" for line in sites]
        if (run.returncode or stops != expected_stops or snapshots != expected_locals or marker not in output or
                "BREAK_RESULT failures=0" not in output or re.search(r"ERROR:|BREAK_FAIL", output)):
            raise RuntimeError(f"{log_name}: expected {suffix} stops {expected_stops} with {expected_locals}, "
                               f"got {stops} with {snapshots}; see {log}")

    live_local_site = next(i + 1 for i, line in enumerate(source)
                           if line.strip() == "continuationLiveLocal(subtotal),")
    verify_continuation_locals("live-locals", "kotlin_continuation_live_locals", (live_local_site,),
                               ["n: 3\nsubtotal: 7\nfixed: 10"], "BREAK_CONTINUATION_LIVE_LOCALS 24")

    scoped_sites = tuple(next(i + 1 for i, line in enumerate(source)
                              if line.strip() == f"continuation{scope}Scalar(subtotal),")
                         for scope in ("Nested", "Outer"))
    verify_continuation_locals("scoped-locals", "kotlin_continuation_scoped_locals", scoped_sites,
                               ["n: 3\ninherited: 9\nnestedResult: 0\nsubtotal: 17\nfixed: 10",
                                "n: 3\nsubtotal: 10\ninherited: 9\nnestedResult: 44"],
                               "BREAK_CONTINUATION_SCOPED_LOCALS 73")

    delayed_sites = tuple(next(i + 1 for i, line in enumerate(source) if line.strip() == anchor)
                          for anchor in ("continuationDelayedInit(n)",
                                         "continuationDelayedLive(subtotal + branchTotal + fixed + caught),"))
    verify_continuation_locals(
        "delayed-locals", "kotlin_continuation_delayed_locals", delayed_sites * 2 + delayed_sites[:1],
        ["n: 3", "n: 3\nsubtotal: 7\ncleanup: 1\nbranchTotal: 9\nfixed: 11\ncaught: 13",
         "n: 0", "n: 0\nsubtotal: 4\ncleanup: 1\nbranchTotal: 5\nfixed: 19\ncaught: 17", "n: -3"],
        "BREAK_CONTINUATION_DELAYED_LOCALS [48, 50, -10]")

    captured_sites = tuple(next(i + 1 for i, line in enumerate(source) if line.strip() == anchor)
                           for anchor in ("continuationInlineCaptured(subtotal + delta),",
                                          "continuationOpaqueCaptured(subtotal),"))
    verify_continuation_locals("captured-locals", "kotlin_continuation_captured_locals", captured_sites,
                               ["n: 3\nsubtotal: 7\ndelta: 9", "n: 3\nsubtotal: 7\ninlined: 23"],
                               "BREAK_CONTINUATION_CAPTURED_LOCALS 41")

    scope_function_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                      if line.strip().startswith(f"continuationScope{name}("))
                                 for name in ("Let", "Also", "Apply", "With"))
    verify_continuation_locals(
        "scope-function-locals", "kotlin_continuation_scope_function_locals", scope_function_sites,
        ["n: 3\nit: 105\nsubtotal: 11\ndelta: 5", "n: 3\nsubtotal: 7\nletResult: 132\nit: 13",
         "n: 3\nsubtotal: 13\nit: 105\nletResult: 132\nalsoResult: 13",
         "n: 3\nsubtotal: 21\nit: 105\nletResult: 132\nalsoResult: 13\napplied: [13, 39]"],
        "BREAK_CONTINUATION_SCOPE_FUNCTION_LOCALS 396")

    custom_inline_sites = tuple(next(i + 1 for i, line in enumerate(source) if line.strip() == anchor)
                                for anchor in ("continuationDirectInlineScalar(total + shared + delta),",
                                               "continuationCrossInlineScalar(total + value),"))
    verify_continuation_locals(
        "custom-inline-locals", "kotlin_continuation_custom_inline_locals", custom_inline_sites,
        ["n: 3\nshared: 9\ntotal: 10\ndelta: 7", "n: 3\ntotal: 3\nshared: 9\ndirect: 36\nvalue: 12"],
        "BREAK_CONTINUATION_CUSTOM_INLINE_LOCALS 79")

    cross_file_sites = tuple(next(i + 1 for i, line in enumerate(source) if line.strip() == anchor)
                             for anchor in ("continuationCrossFileInlineScalar(total + tally + local),",
                                            "continuationCrossFileFallbackScalar(total + value),"))
    verify_continuation_locals(
        "cross-file-locals", "kotlin_continuation_cross_file_locals", cross_file_sites,
        ["n: 3\ntally: 9\ntotal: 11\nlocal: 11", "n: 3\ntotal: 3\ntally: 9\nfresh: 42\norder: start:before\nvalue: 13"],
        "BREAK_CONTINUATION_CROSS_FILE_LOCALS 98")

    branch_inline_site = next(i + 1 for i, line in enumerate(source)
                              if line.strip() == "continuationBranchInlineScalar(count + calls + delta),")
    verify_continuation_locals(
        "branch-inline-locals", "kotlin_continuation_branch_inline_locals", (branch_inline_site, branch_inline_site),
        ["n: 3\ncalls: 1\ncount: 11\ndelta: 7", "n: -3\ncalls: 1\ncount: 13\ndelta: 7"],
        "BREAK_CONTINUATION_BRANCH_INLINE_LOCALS [34, 32]")

    nested_branch_site = next(i + 1 for i, line in enumerate(source)
                              if line.strip() == "continuationNestedBranchInlineScalar(count + calls + delta),")
    verify_continuation_locals(
        "nested-branch-inline-locals", "kotlin_continuation_nested_branch_inline_locals", (nested_branch_site,) * 3,
        ["n: 3\ncalls: 1\ncount: 11\ndelta: 7", "n: 0\ncalls: 1\ncount: 13\ndelta: 7",
         "n: -3\ncalls: 1\ncount: 17\ndelta: 7"],
        "BREAK_CONTINUATION_NESTED_BRANCH_INLINE_LOCALS [34, 35, 40]")

    computed_guard_site = next(i + 1 for i, line in enumerate(source)
                               if line.strip() == "continuationComputedGuardScalar(count + calls + delta),")
    verify_continuation_locals(
        "computed-guard-locals", "kotlin_continuation_computed_guard_locals", (computed_guard_site,) * 4,
        ["n: 1\ncalls: 1\ncount: 13\ndelta: 7", "n: 0\ncalls: 1\ncount: 11\ndelta: 7",
         "n: -1\ncalls: 1\ncount: 11\ndelta: 7", "n: -2\ncalls: 1\ncount: 13\ndelta: 7"],
        "BREAK_CONTINUATION_COMPUTED_GUARD_LOCALS [36, 31, 30, 33]")

    subject_guard_site = next(i + 1 for i, line in enumerate(source)
                              if line.strip() == "continuationSubjectGuardScalar(count + calls + delta),")
    verify_continuation_locals(
        "subject-guard-locals", "kotlin_continuation_subject_guard_locals", (subject_guard_site,) * 3,
        ["n: 1\ncalls: 1\ncount: 11\ndelta: 7", "n: 2\ncalls: 1\ncount: 13\ndelta: 7",
         "n: -2\ncalls: 1\ncount: 17\ndelta: 7"],
        "BREAK_CONTINUATION_SUBJECT_GUARD_LOCALS [32, 37, 41]")

    grouped_subject_sites = tuple(next(i + 1 for i, line in enumerate(source) if line.strip() == anchor)
                                  for anchor in ("continuationIntSubjectScalar(count + calls + delta),",
                                                 "continuationCharSubjectScalar(count + calls + delta),"))
    verify_continuation_locals(
        "grouped-subject-locals", "kotlin_continuation_grouped_subject_locals", grouped_subject_sites * 3,
        ["n: 0\ncalls: 1\ncount: 13\ndelta: 7", "n: 0\ncalls: 2\nfirst: 34\ncount: 17\ndelta: 7",
         "n: 1\ncalls: 1\ncount: 11\ndelta: 7", "n: 1\ncalls: 2\nfirst: 30\ncount: 17\ndelta: 7",
         "n: 3\ncalls: 1\ncount: 11\ndelta: 7", "n: 3\ncalls: 2\nfirst: 30\ncount: 19\ndelta: 7"],
        "BREAK_CONTINUATION_GROUPED_SUBJECT_LOCALS [79, 76, 82]")

    range_subject_site = next(i + 1 for i, line in enumerate(source)
                              if line.strip() == "continuationRangeSubjectScalar(count + calls + delta),")
    verify_continuation_locals(
        "range-subject-locals", "kotlin_continuation_range_subject_locals", (range_subject_site,) * 5,
        ["n: 1\ncalls: 1\ncount: 11\ndelta: 7", "n: 3\ncalls: 1\ncount: 11\ndelta: 7",
         "n: 4\ncalls: 1\ncount: 13\ndelta: 7", "n: 5\ncalls: 1\ncount: 17\ndelta: 7",
         "n: 8\ncalls: 1\ncount: 17\ndelta: 7"],
        "BREAK_CONTINUATION_RANGE_SUBJECT_LOCALS [32, 34, 39, 48, 51]")

    builtin_range_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                     if line.strip() == f"continuation{kind}RangeScalar(count + calls + delta),")
                                for kind in ("Int", "Char", "Long"))
    range_snapshots = []
    for n, int_count, char_count, long_count in [(0, 13, 17, 23), (1, 11, 17, 29), (3, 11, 19, 29), (4, 13, 19, 23)]:
        first, second = 2 * int_count + 8, 2 * char_count + 9
        range_snapshots.extend([
            f"n: {n}\ncalls: 1\ncount: {int_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\ncount: {char_count}\ndelta: 7",
            f"n: {n}\ncalls: 3\nfirst: {first}\nsecond: {second}\ncount: {long_count}\ndelta: 7",
        ])
    verify_continuation_locals(
        "builtin-range-locals", "kotlin_continuation_builtin_range_locals", builtin_range_sites * 4, range_snapshots,
        "BREAK_CONTINUATION_BUILTIN_RANGE_LOCALS [136, 145, 151, 144]")

    parameter_range_site = next(i + 1 for i, line in enumerate(source)
                                if line.strip() == "continuationParameterRangeScalar(count + calls + delta),")
    verify_continuation_locals(
        "parameter-range-locals", "kotlin_continuation_parameter_range_locals", (parameter_range_site,) * 5,
        [f"n: {n}\ncalls: 1\nbounds: 123\ncount: {count}\ndelta: 7"
         for n, count in [(1, 11), (3, 11), (4, 17), (5, 17), (8, 13)]],
        "BREAK_CONTINUATION_PARAMETER_RANGE_LOCALS [155, 157, 170, 171, 166]")

    type_subject_site = next(i + 1 for i, line in enumerate(source)
                             if line.strip() == "continuationTypeSubjectScalar(count + calls + delta),")
    verify_continuation_locals(
        "type-subject-locals", "kotlin_continuation_type_subject_locals", (type_subject_site,) * 4,
        [f"n: {n}\ncalls: 1\ncount: {count}\ndelta: 7" for n, count in [(1, 11), (2, 17), (3, 13), (4, 17)]],
        "BREAK_CONTINUATION_TYPE_SUBJECT_LOCALS [32, 45, 38, 47]")

    computed_range_site = next(i + 1 for i, line in enumerate(source)
                               if line.strip() == "continuationComputedRangeScalar(count + calls + delta),")
    verify_continuation_locals(
        "computed-range-locals", "kotlin_continuation_computed_range_locals", (computed_range_site,) * 6,
        [f"n: {n}\ncalls: 1\ncount: {count}\ndelta: 7"
         for n, count in [(1, 11), (3, 11), (4, 13), (5, 17), (8, 17), (9, 13)]],
        "BREAK_CONTINUATION_COMPUTED_RANGE_LOCALS [32, 34, 39, 48, 51, 44]")

    reified_subject_site = next(i + 1 for i, line in enumerate(source)
                                if line.strip() == "continuationReifiedSubjectScalar(count + calls + delta),")
    verify_continuation_locals(
        "reified-subject-locals", "kotlin_continuation_reified_subject_locals", (reified_subject_site,) * 4,
        [f"n: {n}\ncalls: 1\ncount: {count}\ndelta: 7" for n, count in [(1, 11), (2, 17), (3, 13), (4, 11)]],
        "BREAK_CONTINUATION_REIFIED_SUBJECT_LOCALS [32, 45, 38, 35]")

    product_range_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                     if line.strip() == f"continuation{kind}ProductRangeScalar(count + calls + delta),")
                                for kind in ("Int", "Long"))
    product_range_snapshots = []
    for n, int_count, long_count in [(-3, 13, 19), (-2, 11, 17), (0, 11, 17), (1, 13, 17), (2, 13, 19)]:
        first = 2 * int_count + 8
        product_range_snapshots.extend([
            f"n: {n}\ncalls: 1\ncount: {int_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\ncount: {long_count}\ndelta: 7",
        ])
    verify_continuation_locals(
        "product-range-locals", "kotlin_continuation_product_range_locals", product_range_sites * 5,
        product_range_snapshots, "BREAK_CONTINUATION_PRODUCT_RANGE_LOCALS [80, 73, 75, 80, 85]")

    division_range_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                      if line.strip() == f"continuation{kind}DivisionRangeScalar(count + calls + delta),")
                                 for kind in ("Int", "Long", "Dynamic"))
    division_range_snapshots = []
    for n, int_count, long_count in [(-3, 11, 17), (-2, 11, 19), (-1, 13, 19)]:
        first, second = 2 * int_count + 8, 2 * long_count + 9
        division_range_snapshots.extend([
            f"n: {n}\ncalls: 1\ncount: {int_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\ncount: {long_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\nsecond: {second}\ncount: 23\ndelta: 2",
        ])
    verify_continuation_locals(
        "division-range-locals", "kotlin_continuation_division_range_locals", division_range_sites * 3,
        division_range_snapshots, "BREAK_CONTINUATION_DIVISION_RANGE_LOCALS [129, 134, 139]")

    bitwise_range_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                     if line.strip() == f"continuation{kind}BitwiseRangeScalar(count + calls + delta),")
                                for kind in ("Int", "Long"))
    bitwise_range_snapshots = []
    for n, int_count, long_count in [(-3, 13, 19), (-2, 13, 17), (2, 11, 17), (4, 11, 17), (5, 13, 17), (6, 13, 19)]:
        first = 2 * int_count + 8
        bitwise_range_snapshots.extend([
            f"n: {n}\ncalls: 1\ncount: {int_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\ncount: {long_count}\ndelta: 7",
        ])
    verify_continuation_locals(
        "bitwise-range-locals", "kotlin_continuation_bitwise_range_locals", bitwise_range_sites * 6,
        bitwise_range_snapshots, "BREAK_CONTINUATION_BITWISE_RANGE_LOCALS [80, 77, 77, 79, 84, 89]")

    shift_range_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                  if line.strip() == f"continuation{kind}ShiftRangeScalar(count + calls + delta),")
                             for kind in ("Int", "Long", "Opaque"))
    shift_range_snapshots = []
    for n, int_count, long_count in [(-5, 13, 19), (-4, 13, 17), (-2, 11, 17), (0, 11, 17), (1, 13, 17),
                                     (4, 13, 17), (5, 13, 19)]:
        first, second = 2 * int_count + 8, 2 * long_count + 9
        shift_range_snapshots.extend([
            f"n: {n}\ncalls: 1\ncount: {int_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\ncount: {long_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: 1\ncount: 23\ndelta: 2",
        ])
    verify_continuation_locals(
        "shift-range-locals", "kotlin_continuation_shift_range_locals", shift_range_sites * 7,
        shift_range_snapshots, "BREAK_CONTINUATION_SHIFT_RANGE_LOCALS [136, 133, 131, 133, 138, 141, 146]")

    conversion_range_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                        if line.strip() == f"continuation{kind}RangeScalar(count + calls + delta),")
                                   for kind in ("Narrowed", "Widened", "OpaqueConversion"))
    conversion_range_snapshots = []
    for n, int_count, long_count in [(-6, 13, 19), (-5, 13, 17), (-3, 11, 17), (1, 11, 17), (2, 13, 17),
                                     (4, 13, 17), (5, 13, 19)]:
        first, second = 2 * int_count + 8, 2 * long_count + 9
        conversion_range_snapshots.extend([
            f"n: {n}\ncalls: 1\ncount: {int_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\ncount: {long_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: 1\ncount: 23\ndelta: 2",
        ])
    verify_continuation_locals(
        "conversion-range-locals", "kotlin_continuation_conversion_range_locals", conversion_range_sites * 7,
        conversion_range_snapshots, "BREAK_CONTINUATION_CONVERSION_RANGE_LOCALS [135, 132, 130, 134, 139, 141, 146]")

    relation_guard_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                       if line.strip() == f"continuation{kind}RelationScalar(count + calls + delta),")
                                  for kind in ("Int", "Long", "Opaque"))
    relation_guard_snapshots = []
    for n, int_count, long_count in [(-5, 13, 19), (-4, 13, 17), (-2, 11, 17), (1, 11, 17), (2, 13, 17),
                                     (4, 13, 17), (5, 13, 19)]:
        first, second = 2 * int_count + 8, 2 * long_count + 9
        reads, opaque_count = (1, 23) if n <= 4 else (0, 29)
        relation_guard_snapshots.extend([
            f"n: {n}\ncalls: 1\ncount: {int_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\ncount: {long_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "relation-guard-locals", "kotlin_continuation_relation_guard_locals", relation_guard_sites * 7,
        relation_guard_snapshots, "BREAK_CONTINUATION_RELATION_GUARD_LOCALS [136, 133, 131, 134, 139, 141, 157]")

    equality_guard_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                       if line.strip() == f"continuation{kind}EqualityScalar(count + calls + delta),")
                                  for kind in ("Int", "Long", "Opaque"))
    equality_guard_snapshots = []
    for n, int_count, long_count in [(-5, 13, 19), (-4, 13, 17), (-2, 11, 17), (1, 13, 17), (2, 11, 17),
                                     (4, 13, 19), (5, 13, 17)]:
        first, second = 2 * int_count + 8, 2 * long_count + 9
        reads, opaque_count = (1, 23) if n != 5 else (0, 29)
        equality_guard_snapshots.extend([
            f"n: {n}\ncalls: 1\ncount: {int_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\ncount: {long_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "equality-guard-locals", "kotlin_continuation_equality_guard_locals", equality_guard_sites * 7,
        equality_guard_snapshots, "BREAK_CONTINUATION_EQUALITY_GUARD_LOCALS [136, 133, 131, 138, 135, 145, 153]")

    boolean_char_guard_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                          if line.strip() == f"continuation{kind}EqualityScalar(count + calls + delta),")
                                     for kind in ("Boolean", "Char", "OpaqueBoolean"))
    boolean_char_guard_snapshots = []
    for n, bool_count, char_count in [(-2, 11, 19), (-1, 13, 17), (0, 11, 19), (1, 13, 17),
                                     (2, 13, 19), (3, 13, 19), (4, 13, 17)]:
        first, second = 2 * bool_count + 8, 2 * char_count + 9
        reads, opaque_count = (1, 23) if n != 4 else (0, 29)
        boolean_char_guard_snapshots.extend([
            f"n: {n}\ncalls: 1\ncount: {bool_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\ncount: {char_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "boolean-char-guard-locals", "kotlin_continuation_boolean_char_guard_locals", boolean_char_guard_sites * 7,
        boolean_char_guard_snapshots, "BREAK_CONTINUATION_BOOLEAN_CHAR_GUARD_LOCALS [135, 136, 137, 138, 143, 144, 152]")

    primitive_null_guard_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                            if line.strip() == f"continuation{kind}NullScalar(count + calls + delta),")
                                       for kind in ("Numeric", "BooleanChar", "Opaque"))
    primitive_null_guard_snapshots = []
    for n in range(7):
        numeric_count, boolean_char_count = (13, 17) if n == 3 else (11, 19)
        first, second = 2 * numeric_count + 8, 2 * boolean_char_count + 9
        reads, opaque_count = (1, 23) if n != 6 else (0, 29)
        primitive_null_guard_snapshots.extend([
            f"n: {n}\ncalls: 1\ncount: {numeric_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\ncount: {boolean_char_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "primitive-null-guard-locals", "kotlin_continuation_primitive_null_guard_locals", primitive_null_guard_sites * 7,
        primitive_null_guard_snapshots, "BREAK_CONTINUATION_PRIMITIVE_NULL_GUARD_LOCALS [137, 138, 139, 140, 141, 142, 154]")

    computed_subject_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                         if line.strip() == f"continuation{kind}ComputedSubjectScalar(count + calls + delta),")
                                    for kind in ("Int", "Long", "Opaque"))
    computed_subject_snapshots = []
    for n in range(-3, 4):
        int_count = 11 if n in (-2, 1) else 13
        long_count = 17 if -2 <= n <= 2 else 19
        first, second = 2 * int_count + 8, 2 * long_count + 9
        reads, opaque_count = (1, 23) if n != 3 else (0, 29)
        computed_subject_snapshots.extend([
            f"n: {n}\ncalls: 1\ncount: {int_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\ncount: {long_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "computed-subject-locals", "kotlin_continuation_computed_subject_locals", computed_subject_sites * 7,
        computed_subject_snapshots, "BREAK_CONTINUATION_COMPUTED_SUBJECT_LOCALS [138, 131, 136, 137, 134, 139, 155]")

    computed_label_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                       if line.strip() == f"continuation{kind}ComputedLabelScalar(count + calls + delta),")
                                  for kind in ("Int", "Long", "Opaque"))
    computed_label_snapshots = []
    for n in range(-3, 4):
        int_count = 11 if n in (-2, 2) else 13
        long_count = {-1: 17, 1: 21}.get(n, 19)
        first, second = 2 * int_count + 8, 2 * long_count + 9
        reads = int(n != 3)
        opaque_count = 23 if n in (0, 3) else 29
        computed_label_snapshots.extend([
            f"n: {n}\ncalls: 1\ncount: {int_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\ncount: {long_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "computed-label-locals", "kotlin_continuation_computed_label_locals", computed_label_sites * 7,
        computed_label_snapshots, "BREAK_CONTINUATION_COMPUTED_LABEL_LOCALS [150, 147, 148, 141, 158, 151, 143]")

    parameterized_reified_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                              if line.strip() == f"continuation{kind}ReifiedScalar(count + calls + delta),")
                                         for kind in ("Star", "Nested", "Opaque"))
    parameterized_reified_snapshots = []
    payloads = ['["text"]', '[42]', '{ "key": [8] }', '<null>', '{1=[text]}', '42', 'text']
    for n, list_count, map_count in [(-3, 11, 29), (-2, 11, 29), (-1, 13, 23), (0, 17, 23), (1, 13, 23),
                                      (2, 17, 31), (3, 13, 29)]:
        first, second = 2 * list_count + 8, 2 * map_count + 9
        reads, opaque_count = (1, 37) if n != 3 else (0, 41)
        parameterized_reified_snapshots.extend([
            f"n: {n}\ncalls: 1\npayload: {payloads[n + 3]}\ncount: {list_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\npayload: {payloads[n + 3]}\nfirst: {first}\ncount: {map_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\npayload: {payloads[n + 3]}\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "parameterized-reified-locals", "kotlin_continuation_parameterized_reified_locals", parameterized_reified_sites * 7,
        parameterized_reified_snapshots, "BREAK_CONTINUATION_PARAMETERIZED_REIFIED_LOCALS [182, 183, 176, 185, 178, 203, 199]")

    mixed_integer_range_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                             if line.strip() == f"continuation{kind}RangeScalar(count + calls + delta),")
                                        for kind in ("LongInt", "IntLong", "OpaqueMixed"))
    mixed_integer_range_snapshots = []
    for n in range(-3, 4):
        long_int_count = 11 if n <= 1 else 13
        int_long_count = 17 if n >= -2 else 19
        first, second = 2 * long_int_count + 8, 2 * int_long_count + 9
        reads, opaque_count = (1, 23) if n != 3 else (0, 29)
        mixed_integer_range_snapshots.extend([
            f"n: {n}\ncalls: 1\ncount: {long_int_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\ncount: {int_long_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "mixed-integer-range-locals", "kotlin_continuation_mixed_integer_range_locals", mixed_integer_range_sites * 7,
        mixed_integer_range_snapshots, "BREAK_CONTINUATION_MIXED_INTEGER_RANGE_LOCALS [134, 131, 132, 133, 134, 139, 151]")

    mixed_quotient_range_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                              if line.strip() == f"continuation{kind}QuotientRangeScalar(count + calls + delta),")
                                         for kind in ("LongInt", "IntLong", "Opaque"))
    mixed_quotient_range_snapshots = []
    for n in range(-3, 4):
        long_int_count = 11 if n <= 1 else 13
        int_long_count = 17 if n <= -2 else 19
        first, second = 2 * long_int_count + 8, 2 * int_long_count + 9
        reads, opaque_count = (1, 23) if n != 3 else (0, 29)
        mixed_quotient_range_snapshots.extend([
            f"n: {n}\ncalls: 1\ncount: {long_int_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\ncount: {int_long_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "mixed-quotient-range-locals", "kotlin_continuation_mixed_quotient_range_locals", mixed_quotient_range_sites * 7,
        mixed_quotient_range_snapshots, "BREAK_CONTINUATION_MIXED_QUOTIENT_RANGE_LOCALS [130, 131, 136, 137, 138, 143, 155]")

    computed_char_range_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                              if line.strip() == f"continuation{kind}CharRangeScalar(count + calls + delta),")
                                         for kind in ("Computed", "Wrapped", "Opaque"))
    computed_char_range_snapshots = []
    for n in range(7):
        computed_count = 11 if n in (2, 3) else 13
        wrapped_count = 17 if n <= 1 else 19
        first, second = 2 * computed_count + 8, 2 * wrapped_count + 9
        reads = int(n != 6)
        opaque_count = 23 if 1 <= n <= 4 else 29
        computed_char_range_snapshots.extend([
            f"n: {n}\ncalls: 1\ncount: {computed_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\ncount: {wrapped_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "computed-char-range-locals", "kotlin_continuation_computed_char_range_locals", computed_char_range_sites * 7,
        computed_char_range_snapshots, "BREAK_CONTINUATION_COMPUTED_CHAR_RANGE_LOCALS [149, 138, 139, 140, 145, 158, 158]")

    computed_char_cases_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                              if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                                         for kind in ("ComputedCharSubject", "ComputedCharLabel", "OpaqueCharLabel"))
    computed_char_cases_snapshots = []
    for n in range(7):
        subject_count = 11 if n in (2, 6) else 13
        label_count = {0: 17, 3: 21}.get(n, 19)
        first, second = 2 * subject_count + 8, 2 * label_count + 9
        reads = int(n != 6)
        opaque_count = 23 if n in (2, 6) else 29
        computed_char_cases_snapshots.extend([
            f"n: {n}\ncalls: 1\ncount: {subject_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\ncount: {label_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "computed-char-cases-locals", "kotlin_continuation_computed_char_cases_locals", computed_char_cases_sites * 7,
        computed_char_cases_snapshots, "BREAK_CONTINUATION_COMPUTED_CHAR_CASES_LOCALS [149, 154, 139, 160, 157, 158, 142]")

    computed_boolean_cases_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                                 if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                                            for kind in ("ComputedBooleanSubject", "ComputedBooleanLabel", "OpaqueBooleanLabel"))
    computed_boolean_cases_snapshots = []
    for n in range(7):
        subject_count = 11 if n in (2, 4) else 13
        label_count = 17 if n in (0, 2, 5, 6) else 19
        first, second = 2 * subject_count + 8, 2 * label_count + 9
        reads = n % 2
        opaque_count = 29 if n == 3 else 23
        computed_boolean_cases_snapshots.extend([
            f"n: {n}\ncalls: 1\ncount: {subject_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\ncount: {label_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "computed-boolean-cases-locals", "kotlin_continuation_computed_boolean_cases_locals", computed_boolean_cases_sites * 7,
        computed_boolean_cases_snapshots, "BREAK_CONTINUATION_COMPUTED_BOOLEAN_CASES_LOCALS [136, 142, 134, 156, 140, 142, 142]")

    subjectless_type_guard_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                               if line.strip() == f"continuation{kind}TypeGuardScalar(count + calls + delta),")
                                          for kind in ("Direct", "Reified", "Opaque"))
    subjectless_type_guard_snapshots = []
    for n in range(7):
        direct_count = 11 if n in (0, 4, 6) else 13
        reified_count = 19 if n in (2, 3, 4) else 17
        first, second = 2 * direct_count + 8, 2 * reified_count + 9
        reads = int(n != 6)
        opaque_count = 23 if n in (0, 2, 4) else 29
        subjectless_type_guard_snapshots.extend([
            f"n: {n}\ncalls: 1\ncount: {direct_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\ncount: {reified_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "subjectless-type-guard-locals", "kotlin_continuation_subjectless_type_guard_locals", subjectless_type_guard_sites * 7,
        subjectless_type_guard_snapshots, "BREAK_CONTINUATION_SUBJECTLESS_TYPE_GUARD_LOCALS [133, 150, 143, 156, 141, 154, 150]")

    star_type_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                            for kind in ("StarSubject", "StarGuard", "OpaqueStarGuard"))
    star_type_snapshots = []
    payloads = ['["entry"]', "{ \"key\": 7 }", "<null>", "plain", "8", "[5]"]
    for n, payload in enumerate(payloads):
        subject_count = 11 if n in (0, 1, 5) else 13
        guard_count = 17 if n == 0 else 19
        opaque_count = 23 if n == 1 else 29
        first, second = 2 * subject_count + 8, 2 * guard_count + 9
        reads = int(n != 5)
        prefix = f"n: {n}\npayload: {payload}"
        star_type_snapshots.extend([
            f"{prefix}\ncalls: 1\ncount: {subject_count}\ndelta: 7",
            f"{prefix}\ncalls: 2\nfirst: {first}\ncount: {guard_count}\ndelta: 7",
            f"{prefix}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "star-type-locals", "kotlin_continuation_star_type_locals", star_type_sites * 6,
        star_type_snapshots, "BREAK_CONTINUATION_STAR_TYPE_LOCALS [145, 138, 155, 156, 157, 153]")

    eager_boolean_guard_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                            if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                                       for kind in ("BooleanAndXor", "BooleanOrAnd", "OpaqueBooleanOps"))
    eager_boolean_guard_snapshots = []
    for n in range(7):
        first_count = 11 if n >= 3 else 13
        second_count = 17 if n in (0, 2, 3, 4) else 19
        first, second = 2 * first_count + 8, 2 * second_count + 9
        opaque_count = 23 if n in (0, 4) else 29
        eager_boolean_guard_snapshots.extend([
            f"n: {n}\ncalls: 1\ncount: {first_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\ncount: {second_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: 12\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "eager-boolean-guard-locals", "kotlin_continuation_eager_boolean_guard_locals", eager_boolean_guard_sites * 7,
        eager_boolean_guard_snapshots, "BREAK_CONTINUATION_EAGER_BOOLEAN_GUARD_LOCALS [148, 165, 162, 159, 148, 165, 166]")

    char_relation_guard_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                            if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                                       for kind in ("CharInterval", "WrappedCharRelation", "OpaqueCharRelation"))
    char_relation_guard_snapshots = []
    for n in range(7):
        interval_count = 11 if n in (2, 3) else 13
        wrapped_count = 19 if n in (1, 2) else 17
        first, second = 2 * interval_count + 8, 2 * wrapped_count + 9
        reads = int(n != 6)
        opaque_count = 23 if n <= 2 else 29
        char_relation_guard_snapshots.extend([
            f"n: {n}\ncalls: 1\ncount: {interval_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\ncount: {wrapped_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "char-relation-guard-locals", "kotlin_continuation_char_relation_guard_locals", char_relation_guard_sites * 7,
        char_relation_guard_snapshots, "BREAK_CONTINUATION_CHAR_RELATION_GUARD_LOCALS [137, 142, 139, 148, 153, 154, 154]")

    char_conversion_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                            if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                                       for kind in ("CharConversionRange", "CharCodeGuard", "OpaqueCharCodeGuard"))
    char_conversion_snapshots = []
    for n in range(7):
        range_count = 11 if n <= 3 else 13
        code_count = 17 if 2 <= n <= 4 else 19
        first, second = 2 * range_count + 8, 2 * code_count + 9
        reads = int(n != 6)
        opaque_count = 23 if n <= 2 else 29
        char_conversion_snapshots.extend([
            f"n: {n}\ncalls: 1\ncount: {range_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\ncount: {code_count}\ndelta: 7",
            f"n: {n}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "char-conversion-locals", "kotlin_continuation_char_conversion_locals", char_conversion_sites * 7,
        char_conversion_snapshots, "BREAK_CONTINUATION_CHAR_CONVERSION_LOCALS [137, 138, 135, 148, 153, 158, 158]")

    floating_guard_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                            if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                                       for kind in ("FloatGuard", "DoubleGuard", "OpaqueFloatGuard"))
    floating_guard_snapshots = []
    for n, value in enumerate(("-inf", "-1.0", "0.0", "0.0", "1.0", "inf", "nan")):
        float_count = 11 if 1 <= n <= 4 else 13
        double_count = 17 if n in (2, 3, 5, 6) else 19
        first, second = 2 * float_count + 8, 2 * double_count + 9
        reads = int(n != 6)
        opaque_count = 23 if n <= 3 else 29
        floating_guard_snapshots.extend([
            f"n: {n}\nvalue: {value}\ncalls: 1\ncount: {float_count}\ndelta: 7",
            f"n: {n}\nvalue: {value}\ncalls: 2\nfirst: {first}\ncount: {double_count}\ndelta: 7",
            f"n: {n}\nvalue: {value}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "floating-guard-locals", "kotlin_continuation_floating_guard_locals", floating_guard_sites * 7,
        floating_guard_snapshots, "BREAK_CONTINUATION_FLOATING_GUARD_LOCALS [141, 138, 135, 136, 153, 154, 154]")

    floating_subject_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                            if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                                       for kind in ("FloatSubject", "DoubleSubject", "OpaqueDoubleLabel"))
    floating_subject_snapshots = []
    for n, value in enumerate(("-inf", "-1.0", "0.0", "0.0", "1.0", "inf", "nan")):
        float_count = 11 if 1 <= n <= 3 else 15 if n == 4 else 13
        double_count = 17 if n in (2, 3, 5) else 19
        first, second = 2 * float_count + 8, 2 * double_count + 9
        reads = int(n not in (2, 3))
        opaque_count = 23 if n in (2, 3, 5) else 29
        floating_subject_snapshots.extend([
            f"n: {n}\nvalue: {value}\ncalls: 1\ncount: {float_count}\ndelta: 7",
            f"n: {n}\nvalue: {value}\ncalls: 2\nfirst: {first}\ncount: {double_count}\ndelta: 7",
            f"n: {n}\nvalue: {value}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "floating-subject-locals", "kotlin_continuation_floating_subject_locals", floating_subject_sites * 7,
        floating_subject_snapshots, "BREAK_CONTINUATION_FLOATING_SUBJECT_LOCALS [153, 150, 134, 135, 161, 142, 159]")

    floating_arithmetic_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                            if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                                       for kind in ("FloatArithmetic", "DoubleArithmetic", "OpaqueDoubleArithmetic"))
    floating_arithmetic_snapshots = []
    for n, value in enumerate(("-inf", "-1.0", "0.0", "0.0", "1.0", "inf", "nan")):
        float_count = 11 if n in (0, 3, 5) else 13
        double_count = 17 if 1 <= n <= 3 else 19
        first, second = 2 * float_count + 8, 2 * double_count + 9
        reads = int(n != 6)
        opaque_count = 23 if n <= 3 else 29
        floating_arithmetic_snapshots.extend([
            f"n: {n}\nvalue: {value}\ncalls: 1\ncount: {float_count}\ndelta: 7",
            f"n: {n}\nvalue: {value}\ncalls: 2\nfirst: {first}\ncount: {double_count}\ndelta: 7",
            f"n: {n}\nvalue: {value}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "floating-arithmetic-locals", "kotlin_continuation_floating_arithmetic_locals", floating_arithmetic_sites * 7,
        floating_arithmetic_snapshots, "BREAK_CONTINUATION_FLOATING_ARITHMETIC_LOCALS [137, 138, 139, 136, 157, 154, 158]")

    floating_conversion_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                            if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                                       for kind in ("NarrowFloatingSubject", "MixedFloatingGuard", "OpaqueFloatingConversion"))
    floating_conversion_snapshots = []
    for n, value in enumerate(("-inf", "-1.0", "0.0", "0.0", "1.00000002", "inf", "nan")):
        float_count = 11 if 2 <= n <= 4 else 13
        double_count = 17 if 1 <= n <= 3 else 19
        first, second = 2 * float_count + 8, 2 * double_count + 9
        reads = int(n != 6)
        opaque_count = 23 if n in (2, 3) else 29
        floating_conversion_snapshots.extend([
            f"n: {n}\nvalue: {value}\ncalls: 1\ncount: {float_count}\ndelta: 7",
            f"n: {n}\nvalue: {value}\ncalls: 2\nfirst: {first}\ncount: {double_count}\ndelta: 7",
            f"n: {n}\nvalue: {value}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "floating-conversion-locals", "kotlin_continuation_floating_conversion_locals", floating_conversion_sites * 7,
        floating_conversion_snapshots, "BREAK_CONTINUATION_FLOATING_CONVERSION_LOCALS [153, 150, 135, 136, 153, 158, 158]")

    floating_integer_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                            if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                                       for kind in ("FloatingIntSubject", "FloatingLongSubject", "OpaqueFloatingInt"))
    floating_integer_snapshots = []
    for n, value in enumerate(("-inf", "-2147483649.0", "-1.75", "0.0", "1.75", "inf", "nan")):
        int_count = (11, 11, 13, 15, 13, 11, 15)[n]
        long_count = (17, 19, 21, 19, 21, 17, 19)[n]
        first, second = 2 * int_count + 8, 2 * long_count + 9
        reads = int(n != 6)
        opaque_count = 23 if n == 3 else 29
        floating_integer_snapshots.extend([
            f"n: {n}\nvalue: {value}\ncalls: 1\ncount: {int_count}\ndelta: 7",
            f"n: {n}\nvalue: {value}\ncalls: 2\nfirst: {first}\ncount: {long_count}\ndelta: 7",
            f"n: {n}\nvalue: {value}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "floating-integer-locals", "kotlin_continuation_floating_integer_locals", floating_integer_sites * 7,
        floating_integer_snapshots, "BREAK_CONTINUATION_FLOATING_INTEGER_LOCALS [145, 150, 159, 148, 161, 150, 162]")

    integer_floating_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                            if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                                       for kind in ("IntegerFloatSubject", "IntegerDoubleGuard", "OpaqueIntegerFloat"))
    integer_floating_snapshots = []
    for n, value in enumerate(("-9223372036854775808", "-9007199254740993", "-1", "0", "1", "9007199254740993", "9223372036854775807")):
        small = (-2147483648, -16777217, -1, 0, 1, 16777217, 2147483647)[n]
        int_count = (13, 11, 13, 15, 13, 11, 13)[n]
        long_count = 17 if n in (2, 5) else 19
        first, second = 2 * int_count + 8, 2 * long_count + 9
        reads = int(n != 6)
        opaque_count = 23 if n == 3 else 29
        integer_floating_snapshots.extend([
            f"n: {n}\nvalue: {value}\nsmall: {small}\ncalls: 1\ncount: {int_count}\ndelta: 7",
            f"n: {n}\nvalue: {value}\nsmall: {small}\ncalls: 2\nfirst: {first}\ncount: {long_count}\ndelta: 7",
            f"n: {n}\nvalue: {value}\nsmall: {small}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "integer-floating-locals", "kotlin_continuation_integer_floating_locals", integer_floating_sites * 7,
        integer_floating_snapshots, "BREAK_CONTINUATION_INTEGER_FLOATING_LOCALS [153, 150, 151, 148, 157, 150, 158]")

    narrow_integer_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                            if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                                       for kind in ("NarrowIntSubject", "NarrowLongSubject", "OpaqueNarrowInteger"))
    narrow_integer_snapshots = []
    for n, value in enumerate(("-9223372036854775808", "-32769", "-32768", "32767", "32768", "65535", "9223372036854775807")):
        small = (-2147483648, -129, -128, 127, 128, 65535, 2147483647)[n]
        int_count = (15, 11, 11, 11, 11, 13, 13)[n]
        long_count = 17 if n in (0, 5, 6) else 21
        first, second = 2 * int_count + 8, 2 * long_count + 9
        reads = int(n != 6)
        opaque_count = 23 if n == 0 else 29
        narrow_integer_snapshots.extend([
            f"n: {n}\nvalue: {value}\nsmall: {small}\ncalls: 1\ncount: {int_count}\ndelta: 7",
            f"n: {n}\nvalue: {value}\nsmall: {small}\ncalls: 2\nfirst: {first}\ncount: {long_count}\ndelta: 7",
            f"n: {n}\nvalue: {value}\nsmall: {small}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "narrow-integer-locals", "kotlin_continuation_narrow_integer_locals", narrow_integer_sites * 7,
        narrow_integer_snapshots, "BREAK_CONTINUATION_NARROW_INTEGER_LOCALS [141, 154, 155, 156, 157, 154, 154]")

    small_floating_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                            if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                                       for kind in ("SmallFloatSubject", "SmallDoubleGuard", "OpaqueSmallFloat"))
    small_floating_snapshots = []
    for n, value in enumerate(("-9223372036854775808", "-32769", "-32768", "32767", "32768", "65535", "9223372036854775807")):
        small = (-2147483648, -129, -128, 127, 128, 65535, 2147483647)[n]
        int_count = 11 if n in (0, 5, 6) else 13
        long_count = 17 if n in (0, 2, 4, 5, 6) else 19
        first, second = 2 * int_count + 8, 2 * long_count + 9
        reads = int(n != 6)
        opaque_count = 23 if n in (0, 2, 4) else 29
        small_floating_snapshots.extend([
            f"n: {n}\nvalue: {value}\nsmall: {small}\ncalls: 1\ncount: {int_count}\ndelta: 7",
            f"n: {n}\nvalue: {value}\nsmall: {small}\ncalls: 2\nfirst: {first}\ncount: {long_count}\ndelta: 7",
            f"n: {n}\nvalue: {value}\nsmall: {small}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "small-floating-locals", "kotlin_continuation_small_floating_locals", small_floating_sites * 7,
        small_floating_snapshots, "BREAK_CONTINUATION_SMALL_FLOATING_LOCALS [133, 154, 139, 156, 141, 150, 150]")

    masked_divisor_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                     if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                                 for kind in ("MaskedIntDivision", "MaskedLongRemainder",
                                              "OpaqueMaskedDivisor", "UnprovenMaskedDivisor"))
    masked_divisor_snapshots = []
    for n, bits in enumerate((-1, 0, 2, 3, -2, -3, 5)):
        prefix = f"n: {n}\nbits: {bits}\nvalue: {n * 11 + 1}"
        division_count = 11 if n in (0, 1, 2, 4) else 13
        remainder_count = 17 if n in (0, 1, 3, 4, 6) else 19
        opaque_count = 23 if n in (0, 1, 4) else 29
        unproven_count = 31 if n == 0 else 37
        first, second, third = 2 * division_count + 8, 2 * remainder_count + 9, 2 * opaque_count + 10
        reads = int(n != 6)
        masked_divisor_snapshots.extend([
            f"{prefix}\ncalls: 1\ncount: {division_count}\ndelta: 7",
            f"{prefix}\ncalls: 2\nfirst: {first}\ncount: {remainder_count}\ndelta: 7",
            f"{prefix}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
            f"{prefix}\ncalls: 3\nfirst: {first}\nsecond: {second}\nreads: {reads}\nthird: {third}\ncount: {unproven_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "masked-divisor-locals", "kotlin_continuation_masked_divisor_locals", masked_divisor_sites * 7,
        masked_divisor_snapshots, "BREAK_CONTINUATION_MASKED_DIVISOR_LOCALS [207, 220, 237, 238, 223, 244, 240]")

    guarded_divisor_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                       if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                                  for kind in ("GuardedIntDivision", "GuardedLongRemainder",
                                               "OpaqueGuardedDivisor", "UnprovenGuardedDivisor"))
    guarded_divisor_snapshots = []
    for n, bits in enumerate((-1, 0, 2, -2, 3)):
        prefix = f"n: {n}\nbits: {bits}\nvalue: {n * 4 + 17}"
        division_count = 11 if n < 4 else 13
        remainder_count = 17 if n in (2, 3) else 19
        opaque_count = 23 if n < 2 else 29
        unproven_count = 31 if n in (0, 4) else 37
        first, second, third = 2 * division_count + 8, 2 * remainder_count + 9, 2 * opaque_count + 10
        reads = int(n == 1)
        guarded_divisor_snapshots.extend([
            f"{prefix}\ncalls: 1\ncount: {division_count}\ndelta: 7",
            f"{prefix}\ncalls: 2\nfirst: {first}\ncount: {remainder_count}\ndelta: 7",
            f"{prefix}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
            f"{prefix}\ncalls: 3\nfirst: {first}\nsecond: {second}\nreads: {reads}\nthird: {third}\ncount: {unproven_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "guarded-divisor-locals", "kotlin_continuation_guarded_divisor_locals", guarded_divisor_sites * 5,
        guarded_divisor_snapshots, "BREAK_CONTINUATION_GUARDED_DIVISOR_LOCALS [210, 224, 232, 233, 230]")

    compound_divisor_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                        if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                                    for kind in ("CompoundIntDivision", "CompoundLongRemainder",
                                                 "OpaqueCompoundDivisor", "UnprovenCompoundDivisor"))
    compound_divisor_snapshots = []
    counts = ((11, 19, 23, 31), (13, 19, 23, 37), (13, 19, 23, 37), (11, 17, 29, 37), (13, 19, 29, 31), (11, 19, 29, 37))
    for n, (bits, reserve, branch) in enumerate(zip((-1, 0, 2, -2, 3, -2147483648), (2, 1, 0, 5, -1, 7), counts)):
        prefix = f"n: {n}\nbits: {bits}\nreserve: {reserve}\nvalue: {n * 2 + 25}\nenabled: {str(n != 4).lower()}"
        division_count, remainder_count, opaque_count, unproven_count = branch
        first, second, third = 2 * division_count + 8, 2 * remainder_count + 9, 2 * opaque_count + 10
        reads = int(n != 4)
        compound_divisor_snapshots.extend([
            f"{prefix}\ncalls: 1\ncount: {division_count}\ndelta: 7",
            f"{prefix}\ncalls: 2\nfirst: {first}\ncount: {remainder_count}\ndelta: 7",
            f"{prefix}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
            f"{prefix}\ncalls: 3\nfirst: {first}\nsecond: {second}\nreads: {reads}\nthird: {third}\ncount: {unproven_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "compound-divisor-locals", "kotlin_continuation_compound_divisor_locals", compound_divisor_sites * len(counts),
        compound_divisor_snapshots, "BREAK_CONTINUATION_COMPOUND_DIVISOR_LOCALS [211, 228, 229, 234, 230, 240]")

    shift_divisor_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                     if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                                 for kind in ("ShiftIntDivision", "ShiftLongRemainder",
                                              "OpaqueShiftDivisor", "UnprovenShiftDivisor"))
    shift_divisor_snapshots = []
    for n, bits in enumerate((-2147483648, -1, 0, 1, 2, 2147483647, -2)):
        prefix = f"n: {n}\nbits: {bits}\nvalue: {n * 11 + 1}"
        division_count = 11 if n in (0, 1, 2, 3, 6) else 13
        remainder_count = 17 if n in (0, 2, 3, 4) else 19
        opaque_count = 23 if n in (2, 3) else 29
        unproven_count = 31 if n in (2, 3, 4, 6) else 37
        first, second, third = 2 * division_count + 8, 2 * remainder_count + 9, 2 * opaque_count + 10
        reads = int(n != 6)
        shift_divisor_snapshots.extend([
            f"{prefix}\ncalls: 1\ncount: {division_count}\ndelta: 7",
            f"{prefix}\ncalls: 2\nfirst: {first}\ncount: {remainder_count}\ndelta: 7",
            f"{prefix}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
            f"{prefix}\ncalls: 3\nfirst: {first}\nsecond: {second}\nreads: {reads}\nthird: {third}\ncount: {unproven_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "shift-divisor-locals", "kotlin_continuation_shift_divisor_locals", shift_divisor_sites * 7,
        shift_divisor_snapshots, "BREAK_CONTINUATION_SHIFT_DIVISOR_LOCALS [231, 236, 209, 210, 227, 244, 228]")

    and_divisor_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                     if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                                 for kind in ("AndIntDivision", "AndLongRemainder",
                                              "OpaqueAndDivisor", "UnprovenAndDivisor"))
    and_divisor_snapshots = []
    for n, bits in enumerate((-2147483648, -1, 0, 1, 2, 2147483647, -2)):
        prefix = f"n: {n}\nbits: {bits}\nvalue: {n * 11 + 1}"
        division_count = 11 if n in (1, 5, 6) else 13
        remainder_count = 17 if n in (0, 6) else 19
        opaque_count = 23 if n in (0, 2, 3, 4) else 29
        unproven_count = 37
        first, second, third = 2 * division_count + 8, 2 * remainder_count + 9, 2 * opaque_count + 10
        reads = int(n != 6)
        and_divisor_snapshots.extend([
            f"{prefix}\ncalls: 1\ncount: {division_count}\ndelta: 7",
            f"{prefix}\ncalls: 2\nfirst: {first}\ncount: {remainder_count}\ndelta: 7",
            f"{prefix}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {opaque_count}\ndelta: 2",
            f"{prefix}\ncalls: 3\nfirst: {first}\nsecond: {second}\nreads: {reads}\nthird: {third}\ncount: {unproven_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "and-divisor-locals", "kotlin_continuation_and_divisor_locals", and_divisor_sites * 7,
        and_divisor_snapshots, "BREAK_CONTINUATION_AND_DIVISOR_LOCALS [223, 236, 229, 230, 231, 240, 236]")

    conditional_value_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                         if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                                     for kind in ("ConditionalIntRange", "ConditionalCharCase",
                                                  "OpaqueConditionalSelector", "OpaqueConditionalArm"))
    conditional_value_snapshots = []
    for n in range(7):
        prefix = f"n: {n}\nvalue: {n}"
        range_count = 11 if n in (2, 3, 5) else 13
        char_count = 17 if n in (2, 4) else 19
        selector_count = 23 if n == 2 else 29
        arm_count = 31 if n == 2 else 37
        first, second, third = 2 * range_count + 8, 2 * char_count + 9, 2 * selector_count + 10
        reads = int(n != 6)
        arm_reads = int(n % 2 == 0)
        conditional_value_snapshots.extend([
            f"{prefix}\ncalls: 1\ncount: {range_count}\ndelta: 7",
            f"{prefix}\ncalls: 2\nfirst: {first}\ncount: {char_count}\ndelta: 7",
            f"{prefix}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {selector_count}\ndelta: 2",
            f"{prefix}\ncalls: 3\nfirst: {first}\nsecond: {second}\nreads: {reads}\nthird: {third}\narmReads: {arm_reads}\ncount: {arm_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "conditional-value-locals", "kotlin_continuation_conditional_value_locals", conditional_value_sites * 7,
        conditional_value_snapshots, "BREAK_CONTINUATION_CONDITIONAL_VALUE_LOCALS [240, 240, 210, 238, 240, 240, 245]")

    short_circuit_value_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                         if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                                     for kind in ("ShortCircuitIntRange", "ShortCircuitCharCase",
                                                  "OpaqueShortCircuitSelector", "OpaqueShortCircuitArm"))
    short_circuit_value_snapshots = []
    for n in range(7):
        prefix = f"n: {n}\nvalue: {n}"
        range_count = 11 if n >= 2 else 13
        char_count = 17 if n in (2, 4) else 19
        selector_count = 23 if n == 2 else 29
        arm_count = 31 if n == 2 else 37
        first, second, third = 2 * range_count + 8, 2 * char_count + 9, 2 * selector_count + 10
        reads = int(n % 2 == 0)
        arm_reads = int(n % 2 == 0 or n == 3)
        short_circuit_value_snapshots.extend([
            f"{prefix}\ncalls: 1\ncount: {range_count}\ndelta: 7",
            f"{prefix}\ncalls: 2\nfirst: {first}\ncount: {char_count}\ndelta: 7",
            f"{prefix}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {selector_count}\ndelta: 2",
            f"{prefix}\ncalls: 3\nfirst: {first}\nsecond: {second}\nreads: {reads}\nthird: {third}\narmReads: {arm_reads}\ncount: {arm_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "short-circuit-value-locals", "kotlin_continuation_short_circuit_value_locals", short_circuit_value_sites * 7,
        short_circuit_value_snapshots, "BREAK_CONTINUATION_SHORT_CIRCUIT_VALUE_LOCALS [240, 239, 210, 238, 236, 239, 242]")

    subjectless_value_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                         if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                                     for kind in ("SubjectlessIntRange", "SubjectlessCharCase",
                                                  "OpaqueSubjectlessSelector", "OpaqueSubjectlessArm"))
    subjectless_value_snapshots = []
    for n in range(7):
        prefix = f"n: {n}\nvalue: {n}"
        range_count = 11 if n in (2, 3, 5) else 13
        char_count = 17 if n in (2, 3, 4, 5) else 19
        selector_count = 23 if n == 2 else 29
        arm_count = 31 if n in (2, 5) else 37
        first, second, third = 2 * range_count + 8, 2 * char_count + 9, 2 * selector_count + 10
        reads = int(n % 2 != 0)
        arm_reads = int(n in (3, 5))
        subjectless_value_snapshots.extend([
            f"{prefix}\ncalls: 1\ncount: {range_count}\ndelta: 7",
            f"{prefix}\ncalls: 2\nfirst: {first}\ncount: {char_count}\ndelta: 7",
            f"{prefix}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {selector_count}\ndelta: 2",
            f"{prefix}\ncalls: 3\nfirst: {first}\nsecond: {second}\nreads: {reads}\nthird: {third}\narmReads: {arm_reads}\ncount: {arm_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "subjectless-value-locals", "kotlin_continuation_subjectless_value_locals", subjectless_value_sites * 7,
        subjectless_value_snapshots, "BREAK_CONTINUATION_SUBJECTLESS_VALUE_LOCALS [238, 240, 208, 235, 238, 225, 244]")

    comparison_value_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                         if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                                     for kind in ("ComparisonIntRange", "ComparisonCharCase",
                                                  "OpaqueComparisonSelector", "OpaqueComparisonArm"))
    comparison_value_snapshots = []
    for n in range(7):
        prefix = f"n: {n}\nvalue: {n}"
        range_count = 11 if n in (3, 4, 5) else 13
        char_count = 17 if n in (4, 6) else 19
        selector_count = 23 if n in (2, 4) else 29
        arm_count = 31 if n == 5 else 37
        first, second, third = 2 * range_count + 8, 2 * char_count + 9, 2 * selector_count + 10
        reads = int(n != 6)
        arm_reads = int(n >= 3)
        comparison_value_snapshots.extend([
            f"{prefix}\ncalls: 1\ncount: {range_count}\ndelta: 7",
            f"{prefix}\ncalls: 2\nfirst: {first}\ncount: {char_count}\ndelta: 7",
            f"{prefix}\ncalls: 2\nfirst: {first}\nsecond: {second}\nreads: {reads}\ncount: {selector_count}\ndelta: 2",
            f"{prefix}\ncalls: 3\nfirst: {first}\nsecond: {second}\nreads: {reads}\nthird: {third}\narmReads: {arm_reads}\ncount: {arm_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "comparison-value-locals", "kotlin_continuation_comparison_value_locals", comparison_value_sites * 7,
        comparison_value_snapshots, "BREAK_CONTINUATION_COMPARISON_VALUE_LOCALS [239, 240, 229, 239, 224, 229, 241]")

    boolean_value_sites = tuple(next(i + 1 for i, line in enumerate(source)
                                      if line.strip() == f"continuation{kind}Scalar(count + calls + delta),")
                                for kind in ("BooleanValueRange", "BooleanValueCase", "OpaqueBooleanValue"))
    boolean_value_snapshots = []
    for n, (range_count, case_count, opaque_count, trace) in enumerate((
        (13, 19, 29, "LR"), (13, 19, 29, "R"), (13, 17, 23, "LR"), (11, 17, 29, "R"),
        (11, 19, 23, "LR"), (13, 19, 29, "R"), (13, 19, 29, "LR"),
    )):
        prefix = f"n: {n}\nvalue: {n}"
        first, second = 2 * range_count + 8, 2 * case_count + 9
        boolean_value_snapshots.extend([
            f"{prefix}\ncalls: 1\ncount: {range_count}\ndelta: 7",
            f"{prefix}\ncalls: 2\nfirst: {first}\ncount: {case_count}\ndelta: 7",
            f"{prefix}\ncalls: 2\nfirst: {first}\nsecond: {second}\ntrace: {trace}\ncount: {opaque_count}\ndelta: 2",
        ])
    verify_continuation_locals(
        "boolean-value-locals", "kotlin_continuation_boolean_value_locals", boolean_value_sites * 7,
        boolean_value_snapshots,
        'BREAK_CONTINUATION_BOOLEAN_VALUE_LOCALS ["149:LR", "149:R", "133:LR", "141:R", "133:LR", "149:R", "149:LR"]')

    # P5-127 — brace-less bodies and when-branch bodies are breakpoint sites (each wrapped as `kotlin.run { hook; … }`),
    # and the answers are the ones the unhooked code gives: an `else` body, a `when` branch value, a `while` body and a
    # `continue` all stop, with their locals, and kotlin_branches still answers big:4:33 / small:0:33 / negative.
    else_line = next(i + 1 for i, line in enumerate(source) if line.strip() == "acc -= 1")
    big_line = next(i + 1 for i, line in enumerate(source) if line.strip() == '"big"')
    step_line = next(i + 1 for i, line in enumerate(source) if line.strip() == "k++")
    continue_line = next(i + 1 for i, line in enumerate(source) if line.strip() == "continue")
    branch_log = LOGS / f"{log_name}-branches.log"
    branch_run = subprocess.run([str(ENGINE), "--headless", "-d", "-b",
                                 ",".join(f"res://scripts/break_store.kt:{n}" for n in (else_line, big_line, step_line, continue_line)),
                                 "--path", str(PROJECT), "res://scene/break_probe.tscn"], cwd=ROOT,
                                input="lv\nc\nc\nlv\nc\nlv\nc\nc\nc\nlv\n" + "c\n" * 20, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    branch_log.write_text(branch_run.stdout)
    branch_needed = [
        f"*Frame 0 - res://scripts/break_store.kt:{else_line} in function 'kotlin_branches'",
        f"*Frame 0 - res://scripts/break_store.kt:{big_line} in function 'kotlin_branches'",
        f"*Frame 0 - res://scripts/break_store.kt:{step_line} in function 'kotlin_branches'",
        "acc: 4\nkind: big\nk: 0",
        f"*Frame 0 - res://scripts/break_store.kt:{continue_line} in function 'kotlin_branches'",
        "acc: 4\nkind: big\nk: 23\ni: 2",
        'BREAK_BRANCHES ["big:4:33", "small:0:33", "negative"]',
        "BREAK_RESULT failures=0",
    ]
    branch_missing = [n for n in branch_needed if n not in branch_run.stdout]
    if branch_missing or branch_run.returncode != 0:
        raise RuntimeError(f"{log_name}: brace-less bodies exit {branch_run.returncode}, missing {branch_missing[:2]}; see {branch_log}")
    print(f"{log_name}: passed (breakpoint at break_store.kt:{outer}, step through :{add_line}/:{call_line} into kotlin_inner:{inner}; "
          f"body-line breakpoint :{call_line}, next over the call to :{return_line})")

    from parity.boolean_choice_debug import verify as verify_boolean_choice
    verify_boolean_choice(ROOT)


def verify_owner_debug(log_name="owner-debug"):
    """P5-301R — the debugger mounts the *selected frame's* owner, and a user accessor cannot throw out of a C callback.

    Four real headless runs on the official engine, each writing its own log before any assertion is raised, so one
    invocation captures the whole picture (red or green):
      * top-level: a method-entry breakpoint reads OwnerBoundaryStore's custom export getter through `mv`. The getter
        reads CollisionShape2D.shape, which needs an owner; the read must answer shape=owned, not the no-owner refusal
        the getter's own catch records when nothing is mounted.
      * nested: two instances form a Kotlin stack (outer kotlin_ping -> inner kotlin_read_now through a GDScript
        closure). `fr 1`/`mv` reads the outer frame, `fr 0` the inner, and `p label` evaluates on each; the shape lease
        taken at the inner stop must be charged to the inner instance, so the WeakRef dies when the inner is freed.
      * throw probe: siGet, siSet and the closure-channel reconcilePropertyLeases each run an accessor that throws
        uncaught; each must report by name and the process must survive (exit 0), the refused write leaving the field
        unchanged and the closure emission completing.
      * throw debug: `mv` reads a throwing getter; the debug read contains the throw and answers an error value.
    The criteria read members and values, not just the exit code. Before the fix the top-level/nested runs exit 0 with
    the wrong value (an assertion failure) and the throw runs crash (the defect itself); after it all four are green.
    """
    boundary = (SCRIPT_COPIES / "owner_boundary_store.kt").read_text().splitlines()
    read_now = next(i + 1 for i, line in enumerate(boundary) if "fun kotlin_read_now(" in line)
    ping = next(i + 1 for i, line in enumerate(boundary) if "emitSignal(::kotlin_ping" in line)
    throw_src = (SCRIPT_COPIES / "owner_throw_store.kt").read_text().splitlines()
    pause = next(i + 1 for i, line in enumerate(throw_src) if "fun kotlin_pause(" in line)
    failures = []

    def run(scene, commands, log, breakpoint=None):
        argv = [str(ENGINE), "--headless"]
        if breakpoint:
            argv += ["-d", "-b", breakpoint]
        argv += ["--path", str(PROJECT), scene]
        result = subprocess.run(argv, cwd=ROOT, input=commands, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        (LOGS / log).write_text(result.stdout)
        return result

    def need(result, log, needles, forbidden=()):
        missing = [n for n in needles if n not in result.stdout]
        present = [n for n in forbidden if n in result.stdout]
        if missing or present or result.returncode != 0:
            failures.append(f"{log}: exit {result.returncode}, missing {missing[:3]}, forbidden {present[:2]}")

    # 1. Top-level: the entry-stop member read must own its lease (no no-owner refusal in the getter's trace).
    top_log = f"{log_name}-top.log"
    top = run("res://scene/owner_review.tscn", "bt\nmv\nc\nc\n", top_log,
              f"res://scripts/owner_boundary_store.kt:{read_now}")
    need(top, top_log,
         [f"*Frame 0 - res://scripts/owner_boundary_store.kt:{read_now} in function 'kotlin_read_now'",
          "getter:shape=owned", "REVIEW_RETURN direct:shape=owned"],
         forbidden=["no script instance is running on this thread"])

    # 2. Nested: per-frame selection (labels + expression) and lease attribution (WeakRef dies with the inner).
    nested_log = f"{log_name}-nested.log"
    nested = run("res://scene/owner_review_nested.tscn",
                 "bt\nmv\nfr 1\nmv\np label\nfr 0\np label\nc\nc\n", nested_log,
                 f"res://scripts/owner_boundary_store.kt:{read_now}")
    need(nested, nested_log,
         [f"*Frame 0 - res://scripts/owner_boundary_store.kt:{read_now} in function 'kotlin_read_now'",
          f"Frame 1 - res://scripts/owner_boundary_store.kt:{ping} in function 'kotlin_ping'",
          "label: inner-instance", "label: outer-instance",
          "debug> inner-instance", "debug> outer-instance",
          "REVIEW_AFTER_INNER false", "REVIEW_AFTER_OUTER false"],
         forbidden=["no script instance is running on this thread"])

    # 3. Throw probe: the three native callbacks that run a throwing accessor each report by name and survive.
    throw_log = f"{log_name}-throw.log"
    throw = run("res://scene/owner_throw_probe.tscn", "", throw_log)
    need(throw, throw_log,
         ["Kotlin script OwnerThrowStore.badge.get failed: getter-boom",
          "Kotlin script OwnerThrowStore.trigger.set failed: setter-boom",
          "Kotlin script OwnerThrowStore.property-reconcile failed: getter-boom",
          "THROW_GET_IDLE", "THROW_SET_IDLE warm", "THROW_GET_ARMED", "THROW_SET_DONE warm",
          "THROW_CLOSURE_DONE", "THROW_STATE", "armed=true", "closureRuns=1"])

    # 4. Throw debug: the debugger's member read contains the throw and answers the exception type, exit 0.
    tdebug_log = f"{log_name}-throwdebug.log"
    tdebug = run("res://scene/owner_throw_debug.tscn", "bt\nmv\nc\nc\n", tdebug_log,
                 f"res://scripts/owner_throw_store.kt:{pause}")
    need(tdebug, tdebug_log,
         [f"*Frame 0 - res://scripts/owner_throw_store.kt:{pause} in function 'kotlin_pause'",
          "badge: <IllegalStateException>", "THROW_DEBUG_RETURN paused"])

    if failures:
        raise RuntimeError(f"{log_name}: " + "; ".join(failures))
    print(f"{log_name}: passed (top-level mv shape=owned; nested fr0/fr1 labels + expression, WeakRef dies with inner; "
          f"siGet/siSet/closure-reconcile throws reported by name at exit 0; debugger mv contains the throw)")


def verify_editor_opener():
    """P5-138 — external-editor opens in normal use never ask the system to open a `.kt`.

    A headless editor run *without* the test opener (the variable set empty) opens break_store.kt three times through
    `EditorInterface.edit_script`: twice with no command configured — each answered `via=notice`, the non-modal warning
    printed once for the file — and once with a command whose binary does not exist — `via=command-failed` with a
    warning naming the setting. No run may take the system path (`OS.shellOpen`, macOS's modal dialog), and nothing is
    launched: the only command is a path that does not exist.
    """
    env = os.environ.copy()
    env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "opener"
    env["GODOT_KOTLIN_TEST_OPENER"] = ""
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT), "--quit-after", "2000"],
                     "editor-opener", env=env, timeout=120)
    vias = re.findall(r"open_in_external_editor file=\S*break_store\.kt line=(\d+) col=\d+ result=\d+ via=(\S+)", output)
    # Restored editor tabs may also report the missing command during startup.
    unconfigured = len(re.findall(
        r"No external editor is configured for Kotlin scripts, so [^\r\n]*[/\\]break_store\.kt:\d+ was not opened\.", output))
    failed = output.count("The Kotlin external editor command could not be started: /nonexistent/godot-kotlin-editor")
    if "EDITOR_OPENER_DONE" not in output or vias != [("18", "notice"), ("19", "notice"), ("20", "command-failed")] \
            or unconfigured != 1 or failed != 1:
        raise RuntimeError(f"editor-opener: opens {vias}, unconfigured notices {unconfigured}, failed-command notices {failed}; "
                           f"see logs/development/editor-opener.log")
    print("verify-editor-opener: no command → one non-modal notice per file (two opens, one notice); a command that "
          "cannot start → a notice naming the setting; the system was never asked to open the .kt")


def verify_editor_debug_panel():
    """Matrix 5.1/5.7: the editor's own Debugger panel over a Kotlin stop, driven through its GUI.

    The editor plays `break_panel_probe.tscn` under its remote debugger; the probe plugin sets breakpoints on
    `kotlin_outer` and `kotlin_inner` through `EditorDebuggerSession.set_breakpoint` (the script editor gutter's call),
    reads the panel's "Stack Frames" rows and variables inspector at each stop, clicks the caller frame row and the
    Continue button with injected events, and the played scene must finish with both Kotlin calls answered.
    """
    layout = preserved_editor_layout().__enter__()
    env = os.environ.copy()
    env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
    env["GODOT_KOTLIN_SHOT_DIR"] = str(LOGS)
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "debugpanel"
    command = [str(ENGINE), "--editor", "--single-window", "--path", str(PROJECT), "--quit-after", "6000"]
    try:
        output = execute(command, "editor-debug-panel", env=env, timeout=240)
        needed = ["DEBUG_PANEL_RESULT failures=0", "BREAK_PANEL_ANSWER outer:panel:4:true", "BREAK_PANEL_RESULT failures=0"]
        missing = [n for n in needed if n not in output]
        if missing or re.search(r"EDITOR_PLACEHOLDER_FAIL|BREAK_PANEL_FAIL|Leaked instance", output):
            raise RuntimeError(f"editor-debug-panel: missing {missing[:2]}; see logs/development/editor-debug-panel.log")
        # Matrix 5.7 — the Errors page's double-click must reach the language's external-editor hook at the throwing
        # method's declaration line in break_store.kt.
        fail_line = next(i + 1 for i, line in enumerate((SCRIPT_COPIES / "break_store.kt").read_text().splitlines())
                         if "fun kotlin_fail(" in line)
        activated = output.split("DEBUG_PANEL_ERROR_ACTIVATED", 1)
        # The stops above already opened break_store.kt at their own lines, so the double-click's is the *last* open.
        opens = re.findall(r"open_in_external_editor file=\S*break_store\.kt line=(\d+)", activated[0] if len(activated) > 1 else "")
        # P5-138 — every open in an automated run is recorded by the test opener; none may reach the system or an editor.
        vias = re.findall(r"open_in_external_editor .* via=(\S+)", output)
        if not vias or any(v != "test-opener" for v in vias):
            raise RuntimeError(f"editor-debug-panel: an external-editor open did not go to the test opener: {vias}")
        if not opens or int(opens[-1]) != fail_line:
            raise RuntimeError(f"editor-debug-panel: the Errors page's double-click did not open break_store.kt:{fail_line} "
                               f"(opens were {opens}); see logs/development/editor-debug-panel.log")
        for shot in ("editor-debug-panel-stop1.png", "editor-debug-panel-step.png", "editor-debug-panel-caller.png",
                     "editor-debug-panel-errors.png"):
            path = LOGS / shot
            if not path.exists() or path.stat().st_size < 20000:
                raise RuntimeError(f"editor-debug-panel: no screenshot {shot}")
    finally:
        layout.__exit__(None, None, None)
    print("verify-editor-debug-panel: two Kotlin stops shown in the editor's Debugger panel, caller frame clicked, continued")


def verify_editor_breakpoint_gutter():
    """P5-341 — matrix 5.1's other door: a Kotlin breakpoint placed by *clicking* the built-in editor's gutter.

    `verify-editor-debug-panel` proves the call the gutter's click makes (`EditorDebuggerSession.set_breakpoint`); this
    opens `break_store.kt` in the editor's own CodeEdit and injects the mouse presses into its breakpoint band, at
    points taken from the engine's own geometry (`get_pos_at_line_column` minus `get_total_gutter_width`, the main
    gutter being one line-height wide). Each press runs the language-agnostic chain `TextEdit::_gui_input` →
    `gutter_clicked` → `CodeEdit::set_line_as_breakpoint` → `ScriptTextEditor::_breakpoint_toggled` →
    `EditorDebuggerNode::set_breakpoint`, which lists `Line %d` under the file in the Debugger panel's Breakpoints tree
    and replays its whole map to the session a played scene connects to. The gate reads the editor's mark list back
    through `get_breakpointed_lines`, the panel's tree, and — for the removals — the played scene's own
    `EngineDebugger.is_breakpoint` table, so one click has to move the mark in all three at once.

    Runs drawn, not headless: `get_pos_at_line_column` only has geometry for a laid-out editor, the same reason
    `verify-editor-debug-panel` needs a window.
    """
    layout = preserved_editor_layout().__enter__()
    env = os.environ.copy()
    env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
    env["GODOT_KOTLIN_SHOT_DIR"] = str(LOGS)
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "kgutterbreak"
    command = [str(ENGINE), "--editor", "--single-window", "--path", str(PROJECT), "--quit-after", "20000"]
    lines = (SCRIPT_COPIES / "break_store.kt").read_text().splitlines()
    outer = next(i + 1 for i, line in enumerate(lines) if "fun kotlin_outer(" in line)
    inner = next(i + 1 for i, line in enumerate(lines) if "fun kotlin_inner(" in line)
    both = f"['Line {outer}', 'Line {inner}']"
    try:
        output = execute(command, "editor-breakpoint-gutter", env=env, timeout=420)
        if re.search(r"EDITOR_PLACEHOLDER_FAIL|Leaked instance", output):
            raise RuntimeError("editor-breakpoint-gutter: the probe reported a failed assertion; "
                               "see logs/development/editor-breakpoint-gutter.log")
        setup = re.search(r"EDITOR_BREAKPOINT_GUTTER setup display=(\S+) gutter=(-?\d+) drawn=(\S+) height=(\d+) "
                          r"total=(\d+) rows=(\d+) outer=(\d+) inner=(\d+) comment=(\d+)", output)
        if setup is None:
            raise RuntimeError("editor-breakpoint-gutter: the phase never reached its setup line")
        display, gutter, drawn, height, rows, got_outer, got_inner, got_comment = (
            setup.group(1), int(setup.group(2)), setup.group(3), int(setup.group(4)),
            int(setup.group(6)), int(setup.group(7)), int(setup.group(8)), int(setup.group(9)))
        if display == "headless" or drawn != "true" or gutter < 0 or height <= 0:
            raise RuntimeError(f"editor-breakpoint-gutter: display={display}, breakpoint gutter {gutter} drawn={drawn} "
                               f"at {height}px — the click needs a drawn editor with a breakpoint band")
        if (got_outer, got_inner, got_comment) != (outer, inner, 1) or rows < inner:
            raise RuntimeError(f"editor-breakpoint-gutter: the probe's break_store.kt is not the deployed copy "
                               f"(outer={got_outer} inner={got_inner} comment={got_comment} rows={rows})")
        if "EDITOR_BREAKPOINT_GUTTER stale=[]" not in output:
            raise RuntimeError("editor-breakpoint-gutter: the Kotlin tab opened with marks already on it, so a click "
                               "cannot be attributed to the press that made it")
        # Six presses: mark both method rows, mark the header comment, unmark it, unmark kotlin_inner, unmark
        # kotlin_outer. Any other answer (a row that got away, a press that hit a neighbour) is a failure.
        clicks = re.findall(r"EDITOR_BREAKPOINT_GUTTER_CLICK row=(\d+) x=(-?\d+) y=(-?\d+) tries=(\d+) .*detail=(\S+)", output)
        wanted = [str(row) for row in (outer - 1, inner - 1, 0, 0, inner - 1, outer - 1)]
        if [c[0] for c in clicks] != wanted or any(c[4] != "ok" or int(c[1]) < 0 or int(c[3]) > 3 for c in clicks):
            raise RuntimeError(f"editor-breakpoint-gutter: the gutter presses were {clicks}, wanted one successful click "
                               f"each on rows {wanted}")
        if re.findall(r"EDITOR_BREAKPOINT_GUTTER_SET marks=(\[[^\]]*\]) panel=(\[[^\]]*\])", output) != [
                (f"[{outer - 1}, {inner - 1}]", both)]:
            raise RuntimeError("editor-breakpoint-gutter: the two clicks did not leave both the tab's marks and the "
                               "Debugger panel's Breakpoints tree on the Kotlin methods")
        comment = re.findall(r"EDITOR_BREAKPOINT_GUTTER_COMMENT marks=(\[[^\]]*\]) panel=(\[[^\]]*\])", output)
        if comment != [(f"[0, {outer - 1}, {inner - 1}]", f"['Line 1', 'Line {outer}', 'Line {inner}']")]:
            raise RuntimeError(f"editor-breakpoint-gutter: the comment row's click left {comment}")
        cleared = re.findall(r"EDITOR_BREAKPOINT_GUTTER_CLEAR marks=(\[[^\]]*\]) panel=(\[[^\]]*\])", output)
        if cleared != [(f"[{outer - 1}]", f"['Line {outer}']")]:
            raise RuntimeError(f"editor-breakpoint-gutter: unmarking left {cleared}")
        if "EDITOR_BREAKPOINT_GUTTER_CLEARED marks=[] panel=[]" not in output:
            raise RuntimeError("editor-breakpoint-gutter: the last click left a mark in the tab or the panel's tree")
        # What the three played runs did with those marks: two stops naming the Kotlin functions, the same two with an
        # unhittable mark on a comment line, and after the removal exactly one stop with the game itself reporting the
        # missing breakpoint (`BREAK_PANEL_FAIL`, expected only in that third run).
        stops = re.findall(r"EDITOR_BREAKPOINT_GUTTER_STOP play=(\d+) stop=(\d+) line=(\d+) function=(\S+) "
                           r"breaks=(\d+) .*detail=(\S+)", output)
        if stops != [("1", "1", str(outer), "kotlin_outer", "1", "ok"),
                     ("1", "2", str(inner), "kotlin_inner", "2", "ok"),
                     ("2", "1", str(outer), "kotlin_outer", "1", "ok"),
                     ("2", "2", str(inner), "kotlin_inner", "2", "ok"),
                     ("3", "1", str(outer), "kotlin_outer", "1", "ok")]:
            raise RuntimeError(f"editor-breakpoint-gutter: the panel's stops were {stops}")
        plays = re.findall(r"EDITOR_BREAKPOINT_GUTTER_PLAY index=(\d+) stops=(\d+) arrived=(\d) answer=(.*?) "
                           r"failures=(\S+) detail=(\S+)", output)
        if [(p[0], p[1], p[2], p[4], p[5]) for p in plays] != [("1", "2", "1", "0", "finished"),
                                                              ("2", "2", "1", "0", "finished"),
                                                              ("3", "1", "0", "1", "finished")]:
            raise RuntimeError(f"editor-breakpoint-gutter: the played runs were {plays}")
        if any("outer:panel:4:true" not in p[3] for p in plays):
            raise RuntimeError(f"editor-breakpoint-gutter: a run did not answer through the clicked breakpoints: {plays}")
        if output.count("BREAK_PANEL_FAIL the editor's breakpoints never arrived") != 1:
            raise RuntimeError("editor-breakpoint-gutter: the game's own breakpoint table disagrees with the panel's "
                               "tree about which lines are stopped on")
        # P5-138 — with the built-in editor forced for this phase, no open may reach the system; if the Kotlin plugin
        # still hands one out, it has to be recorded by the test opener.
        vias = re.findall(r"open_in_external_editor .* via=(\S+)", output)
        if any(v != "test-opener" for v in vias):
            raise RuntimeError(f"editor-breakpoint-gutter: an external-editor open did not go to the test opener: {vias}")
        shot = LOGS / "editor-breakpoint-gutter.png"
        if not shot.exists() or shot.stat().st_size < 20000:
            raise RuntimeError("editor-breakpoint-gutter: no screenshot of the marked-up editor")
    finally:
        layout.__exit__(None, None, None)
    print(f"verify-editor-breakpoint-gutter: {len(clicks)} gutter clicks set and cleared breakpoints on "
          f"break_store.kt:{outer} and :{inner} in the tab, the Debugger panel and the played game together "
          f"({len(vias)} external-editor opens, all through the test opener)")


def verify_scene_uids():
    """P5-88 — every committed scene names its own UID in its header.

    A `.tscn` without `uid="uid://…"` gets a random UID from each checkout's editor scan, and the exported `.scn`
    embeds it, so two clones of one commit export different PCKs (measured: the clean-copy reproduction's Debug PCK
    hashed e173fe30… against the repository's 54733074… — 69 converted scenes, same sizes, ~20 bytes each). With the UID
    in the file the export is the same wherever the checkout lives. A scene without one, or two scenes sharing one, is
    refused; the guard proves itself on a temporary scene first.
    """
    def problems(paths):
        seen, bad = {}, []
        for path in paths:
            header = next((line for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("[gd_scene")), "")
            match = re.search(r'uid="(uid://[a-z0-9]+)"', header)
            if not match:
                bad.append(f"{path.relative_to(ROOT)}: no uid in its [gd_scene] header")
            elif match.group(1) in seen:
                bad.append(f"{path.relative_to(ROOT)}: uid {match.group(1)} is also {seen[match.group(1)]}")
            else:
                seen[match.group(1)] = path.relative_to(ROOT)
            # P5-89 — Godot 4.8 also packs a per-node `unique_id`; a node line without one gets a random id at import
            # (measured after P5-88: the clean copy's `node_ids` still differed by 4 bytes per scene).
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.startswith("[node ") and not re.search(r"unique_id=[1-9]\d*", line):
                    bad.append(f"{path.relative_to(ROOT)}: node line without unique_id: {line[:60]}")
                    break
        return bad
    probe = ROOT / "test-project/scene/tmp_uid_guard.tscn"
    probe.write_text('[gd_scene format=3 uid="uid://tmpuidguard"]\n\n[node name="TmpUidGuard" type="Node"]\n')
    try:
        if not any("node line without unique_id" in item for item in problems([probe])):
            raise RuntimeError("verify-scene-uids: the guard accepted a node without a unique_id")
        probe.write_text('[gd_scene format=3]\n\n[node name="TmpUidGuard" type="Node" unique_id=7]\n')
        if not any("no uid in its [gd_scene] header" in item for item in problems([probe])):
            raise RuntimeError("verify-scene-uids: the guard accepted a scene without a uid")
    finally:
        probe.unlink()
    tracked = subprocess.run(["git", "ls-files", "*.tscn"], cwd=ROOT, text=True, capture_output=True).stdout.split()
    scenes = [ROOT / name for name in tracked if (ROOT / name).exists()]
    bad = problems(scenes)
    if bad:
        raise RuntimeError("verify-scene-uids: " + "; ".join(bad[:5]))
    print(f"verify-scene-uids: {len(scenes)} committed scenes carry their own uid and a unique_id on every node "
          "(guard refused a uid-less scene and an id-less node)")


POST_EVENT_CHECK = """import CoreGraphics
print("post_event_access=\\(CGPreflightPostEventAccess()) screen_capture_access=\\(CGPreflightScreenCaptureAccess())")
"""


def _isolated_editor_copy(label: str, *, startup_scene: str | None = None) -> tuple[Path, Path]:
    """A renamed APFS clone of the project in a fresh temporary directory (the caller removes it), export cache cleared."""
    work = Path(tempfile.mkdtemp(prefix=f"godot-kotlin-{label}-"))
    copy = work / "project"
    subprocess.run(["cp", "-cR", str(PROJECT), str(copy)], check=True)
    settings = copy / "project.godot"
    config = settings.read_text().replace('config/name="godot-kotlin-phase1"', f'config/name="godot-kotlin-{label}-probe"')
    if startup_scene is not None:
        # Restoring an unrelated scene tab would detach the fixture during the probe.
        (copy / ".godot/editor/editor_layout.cfg").unlink(missing_ok=True)
        config = re.sub(r'^run/main_scene=.*$', f'run/main_scene="{startup_scene}"', config, count=1, flags=re.M)
    settings.write_text(config)
    shutil.rmtree(copy / ".godot" / "exported", ignore_errors=True)
    return work, copy


def _addon(copy: Path, name: str, script: str, description: str) -> None:
    addon = copy / "addons" / name
    addon.mkdir(parents=True)
    (addon / "plugin.cfg").write_text(f'[plugin]\n\nname="{name}"\ndescription="{description}"\nauthor="godot-kotlin"\n'
                                      f'version="1.0"\nscript="../../scripts/{script}"\n')


def _run_isolated_editor(copy: Path, mode: str, log_name: str, env: dict, result_tag: str, quit_after: str | None = "4000",
                         expected: tuple[str, ...] = (), expected_patterns: tuple[str, ...] = ()) -> str:
    env = dict(env, GODOT_KOTLIN_EDITOR_PROBE=mode)
    env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
    watchdog = ["--quit-after", quit_after] if quit_after is not None else []
    editor = subprocess.run([str(ENGINE), "--headless", "--editor", "--path", str(copy), *watchdog],
                            env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900)
    (LOGS / log_name).write_text(editor.stdout + f"\n[exit {editor.returncode}]\n")
    unexpected = [l for l in editor.stdout.splitlines()
                  if re.search(r"(?:SCRIPT )?ERROR:|EDITOR_PLACEHOLDER_FAIL|Leaked instance|were leaked", l) and l.strip() not in expected
                  and not any(re.search(p, l) for p in expected_patterns)]
    if editor.returncode != 0 or f"{result_tag} failures=0" not in editor.stdout or unexpected:
        raise RuntimeError(f"{mode}: editor exit {editor.returncode}, unexpected {unexpected[:2]}; see {log_name}")
    return editor.stdout


def verify_editor_headless_breakpoints():
    """The programmatic native CodeEdit mark path, remote stops and cleanup, using the deployed Native library."""
    if not DEPLOYED.exists():
        raise RuntimeError("verify-editor-headless-breakpoints needs an existing debug deployment; run dev.py build")
    work, copy = _isolated_editor_copy("headless-breakpoints")
    try:
        settings = copy / "project.godot"
        original = settings.read_text()
        token = '"res://addons/kotlin-editor-probe/plugin.cfg")'
        if original.count(token) != 1:
            raise RuntimeError("headless breakpoint fixture could not identify the acceptance addon list")
        config = original.replace(token, '"res://addons/kotlin-editor-probe/plugin.cfg", '
                                  '"res://addons/headless-breakpoint-probe/plugin.cfg")')
        settings.write_text(config + '\n[editor]\n\nrun/main_run_args="--headless"\n')
        before = (copy / "scripts/break_store.kt").read_bytes()
        output = _run_isolated_editor(copy, "headless-native-breakpoints", "editor-headless-breakpoints.log",
                                      dict(os.environ), "HEADLESS_BREAKPOINT_RESULT", quit_after=None)
        if (copy / "scripts/break_store.kt").read_bytes() != before:
            raise RuntimeError("CodeEdit breakpoint operations changed the Kotlin source")
        if len(re.findall(r"^HEADLESS_BREAKPOINT_PLAY index=", output, re.M)) != 3:
            raise RuntimeError("headless native breakpoint fixture did not complete its three game sessions")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print("verify-editor-headless-breakpoints: passed (CodeEdit mark API, panel/remote tables, 2/1/0 stops, cleanup)")


def verify_editor_gizmo():
    """P5-177: the Kotlin EditorNode3DGizmoPlugin through the standard addon entry, in the real (headless) editor.

    An isolated APFS clone gets an addon naming KotlinGizmoHost and a one-node 3D scene; probe mode `kgizmo` opens it
    and runs two rounds of enable → engine-requested gizmo and redraws → disable → no Kotlin callback (see probe.gd).
    """
    build()
    work, copy = _isolated_editor_copy("gizmo", startup_scene="res://gizmo/gizmo_scene.tscn")
    try:
        _addon(copy, "kotlin_gizmo_plugin", "kotlin_gizmo_host.kt", "P5-177")
        (copy / "gizmo").mkdir()
        (copy / "gizmo" / "gizmo_scene.tscn").write_text('[gd_scene format=3]\n\n[node name="GizmoRoot" type="Node3D"]\n')
        log_file = work / "gizmo.log"
        out = _run_isolated_editor(copy, "kgizmo", "editor-gizmo.log", dict(os.environ, GODOT_KOTLIN_PIPELINE_LOG=str(log_file)),
                                   "EDITOR_GIZMO_RESULT")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print("verify-editor-gizmo: " + re.search(r"EDITOR_GIZMO_LEDGER.*", out).group(0)[:160])
    print("verify-editor-gizmo: the engine asked the Kotlin gizmo plugin, made its gizmo for the target only, redrew it on "
          "each transform change and selection, and after disable ran no Kotlin callback and kept no Kotlin gizmo, twice")


def verify_editor_translation():
    """P5-181: the Kotlin EditorTranslationParserPlugin through the standard addon entry, in the real (headless) editor.

    An isolated APFS clone gets an addon naming KotlinTranslationHost, `res://i18n/strings.ktr`, a GDScript source with
    `tr("from-gdscript")` and both as the template sources; probe mode `ktranslation` generates templates through the
    Localization tab (parser on, off, on, on beside two GDScript twins, an empty source, a source the parser drops) and
    calls `_customize_strings` directly with refused arguments (see probe.gd). With the parser off the engine itself refuses the `.ktr`
    source — the one engine error line accepted, once.
    """
    build()
    work, copy = _isolated_editor_copy("translation")
    refused = "ERROR: Cannot parse file 'res://i18n/strings.ktr': unrecognized file extension. Skipping."
    try:
        _addon(copy, "kotlin_translation_plugin", "kotlin_translation_host.kt", "P5-181")
        (copy / "i18n").mkdir()
        (copy / "i18n" / "strings.ktr").write_text("placeholder|||\n")
        (copy / "i18n" / "source.gd").write_text('extends Node\n\nfunc _ready() -> void:\n\tprint(tr("from-gdscript"))\n')
        settings = copy / "project.godot"
        settings.write_text(settings.read_text() + '\n[internationalization]\n\n'
                            'locale/translations_pot_files=PackedStringArray("res://i18n/strings.ktr", "res://i18n/source.gd")\n')
        log_file = work / "translation.log"
        out = _run_isolated_editor(copy, "ktranslation", "editor-translation.log", dict(os.environ, GODOT_KOTLIN_PIPELINE_LOG=str(log_file)),
                                   "EDITOR_TRANSLATION_RESULT", expected=(refused,),
                                   # P5-187: the four direct calls the probe makes with refused arguments, reported by the engine.
                                   expected_patterns=(r"^SCRIPT ERROR: Invalid type in function '_customize_strings \(via call\)'",))
    finally:
        templates = {p.name: p.read_text() for p in sorted((copy / "i18n").glob("template_*.pot"))}
        (LOGS / "editor-translation-templates.txt").write_text("".join(f"=== {n}\n{t}\n" for n, t in templates.items()))
        shutil.rmtree(work, ignore_errors=True)
    semantics = re.search(r"EDITOR_TRANSLATION_SEMANTICS .*", out).group(0)
    (LOGS / "customize-strings-semantics.txt").write_text(
        "EditorTranslationParserPlugin._customize_strings on the locked 4.8-beta3 (c51ff06e)\n"
        "signature (extension_api.json): _customize_strings(strings: typedarray::PackedStringArray) -> typedarray::PackedStringArray, const\n"
        "declaration: editor/translations/editor_translation_parser.h:45 GDVIRTUAL1RC(TypedArray<PackedStringArray>, _customize_strings, TypedArray<PackedStringArray>)\n"
        "call: editor_translation_parser.cpp:93-108 — new_strings built from the parsed list, GDVIRTUAL_CALL(_customize_strings, new_strings, new_strings),\n"
        "      then each returned element converted back to Vector<String>; called once per generation for every custom parser\n"
        "      (EditorTranslationParser::customize_strings, :180-183; template_generator.cpp:77)\n"
        "measured with the GDScript twins in a real Localization generation:\n" + semantics + "\n")
    if [l.strip() for l in out.splitlines()].count(refused) != 1:
        raise RuntimeError("verify-editor-translation: expected the engine to refuse the .ktr source exactly once (the disabled run)")
    print("verify-editor-translation: " + re.search(r"EDITOR_TRANSLATION_LEDGER.*", out).group(0)[:160])
    print(f"verify-editor-translation: {len(templates)} templates generated through the Localization tab; the Kotlin parser's "
          "entries (context, plural, comment) are in the enabled ones, absent and uncalled while disabled; "
          "_customize_strings edits them through the typed Array[PackedStringArray] (empty in, empty out, four bad inputs refused)")


def verify_editor_import_presets():
    """P5-183: the Kotlin import plugin's two presets applied through the editor's Import dock, file by file.

    An isolated APFS clone gets the pipeline addon (KotlinPipelineHost) and two `.kimp` sources; probe mode `kpresets`
    applies preset Shout to one file, reimports both together, then Shout to the other and Plain back to the first,
    reading each imported resource and each file's own `.import` after every step (see probe.gd).
    """
    build()
    work, copy = _isolated_editor_copy("presets")
    try:
        _addon(copy, "kotlin_pipeline_plugin", "kotlin_pipeline_host.kt", "P5-183")
        (copy / "pipeline").mkdir()
        (copy / "pipeline" / "a.kimp").write_text("alpha")
        (copy / "pipeline" / "b.kimp").write_text("beta")
        log_file = work / "presets.log"
        out = _run_isolated_editor(copy, "kpresets", "editor-import-presets.log", dict(os.environ, GODOT_KOTLIN_PIPELINE_LOG=str(log_file)),
                                   "EDITOR_PRESETS_RESULT", quit_after=None)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print("verify-editor-import-presets: " + re.search(r"EDITOR_PRESETS_LEDGER.*", out).group(0)[:160])
    print("verify-editor-import-presets: the Import dock listed the Kotlin presets, asked Kotlin for the chosen preset's options "
          "and reimported only the selected file with them; each .import kept its own options through a joint reimport")


def verify_editor_scene_importer():
    """P5-188/P5-193: a Kotlin EditorSceneFormatImporter through the standard addon entry, by real scene imports.

    An isolated APFS clone gets an addon naming KotlinSceneImporterHost, `res://scenes3d/sample.kscn` (Kotlin's
    extension) and `res://scenes3d/twin.kscn2` (a GDScript twin's). Probe mode `kscene` (see probe.gd): two rounds of
    real import, .import edit and reimport, read through the SceneImportOptions copy; in round 1 a bad shape refused
    whole — the engine then reports the virtual as not overridden (printed once per process) and writes no scene for
    that import (both lines accepted here) — and repaired; silent once disabled; direct calls with refused shapes.
    """
    build()
    work, copy = _isolated_editor_copy("scene")
    refused = "ERROR: Required virtual method EditorSceneFormatImporter::_import_scene must be overridden before calling."
    no_product = 'ERROR: Condition "f.is_null()" is true. Continuing.'
    try:
        _addon(copy, "kotlin_scene_plugin", "kotlin_scene_importer_host.kt", "P5-188")
        (copy / "scenes3d").mkdir()
        (copy / "scenes3d" / "sample.kscn").write_text("Initial\n")
        (copy / "scenes3d" / "twin.kscn2").write_text("Initial\n")
        log_file = work / "scene.log"
        out = _run_isolated_editor(copy, "kscene", "editor-scene-importer.log", dict(os.environ, GODOT_KOTLIN_PIPELINE_LOG=str(log_file)),
                                   "EDITOR_SCENE_RESULT", quit_after=None, expected=(refused, no_product),
                                   # the direct calls the probe makes with refused shapes, reported by GDScript
                                   expected_patterns=(r"^SCRIPT ERROR: Invalid type in function '_import_scene \(via call\)'",))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    twin = re.search(r"EDITOR_SCENE_TWIN .*", out)
    if twin:
        (LOGS / "scene-import-options-semantics.txt").write_text(
            "EditorSceneFormatImporter._import_scene(path, flags, options) on the locked 4.8-beta3 (c51ff06e)\n"
            "signature (extension_api.json): _import_scene(path: String, flags: int, options: Dictionary) -> Object\n"
            "call: editor/import/3d/resource_importer_scene.cpp:72-80 — options_dict is a NEW Dictionary filled per call\n"
            "      from the importer's HashMap<StringName, Variant> p_options (options_dict[key] = value: Variant copies, so a\n"
            "      nested Dictionary value is the same Dictionary the engine's map holds); GDVIRTUAL_CALL(_import_scene, ...);\n"
            "      the returned Object is cast to Node. Called from ResourceImporterScene::import (:3339), main thread.\n"
            "measured with the GDScript twin in real scans and a reimport after a .import edit:\n"
            "  - value types present: bool, int, float, String, Nil (nodes/root_script) and one nested Dictionary (_subresources,\n"
            "    empty for a fresh file); 28 keys on the first import, 30 after (fbx/importer, gltf/texture_map_mode added)\n"
            "  - a write to the top-level Dictionary is gone at the next call and never reaches the .import file (fresh copy)\n"
            "  - a write into the nested _subresources Dictionary is seen by the next call AND saved into the .import file:\n"
            "    the nested value is shared with the engine's own option map — a callback that writes there edits the import\n"
            "  - an option edited in the .import file reaches the next call (nodes/root_name -> ChangedRoot)\n"
            "  - lifetime: options_dict is a local of import_scene (:73); a holder past the call keeps a Dictionary\n"
            "    reference alive, and for the nested value that reference is to the engine's live map\n"
            + twin.group(0) + "\n")
    lines = [l.strip() for l in out.splitlines()]
    # One refused import (round 1's bad shape): the engine's not-overridden report, printed once per process.
    if lines.count(refused) != 1:
        raise RuntimeError(f"verify-editor-scene-importer: expected the engine's not-overridden report once, saw {lines.count(refused)}")
    print("verify-editor-scene-importer: " + re.search(r"EDITOR_SCENE_LEDGER.*", out).group(0)[:160])
    print("verify-editor-scene-importer: the engine imported the .kscn through Kotlin twice, Kotlin read the options copy "
          "(scalars, Nil and the nested _subresources) and the .import edits changed the scene; a bad shape was refused "
          "whole and repaired; silent once disabled; refused shapes refused directly")


CONVERT_SAMPLE = (
    '[gd_scene load_steps=2 format=3]\n\n[sub_resource type="BoxShape3D" id="box"]\nsize = Vector3(2, 1, 1)\n\n'
    '[node name="ConvertRoot" type="Node3D"]\n\n[node name="Shape" type="CollisionShape3D" parent="."]\nshape = SubResource("box")\n')


def verify_editor_converter():
    """P5-189: the Kotlin EditorResourceConversionPlugin through the standard addon entry, by the Inspector's own menu.

    An isolated APFS clone gets an addon naming KotlinConverterHost and a scene with a CollisionShape3D holding a
    BoxShape3D; probe mode `kconvert` opens the Inspector's resource picker menu for `shape` and chooses
    "Convert to SphereShape3D", twice, then reopens the menu with the plugin disabled (see probe.gd).
    """
    build()
    work, copy = _isolated_editor_copy("converter", startup_scene="res://convert/convert_scene.tscn")
    try:
        _addon(copy, "kotlin_converter_plugin", "kotlin_converter_host.kt", "P5-189")
        (copy / "convert").mkdir()
        (copy / "convert" / "convert_scene.tscn").write_text(CONVERT_SAMPLE)
        log_file = work / "convert.log"
        out = _run_isolated_editor(copy, "kconvert", "editor-converter.log", dict(os.environ, GODOT_KOTLIN_PIPELINE_LOG=str(log_file)),
                                   "EDITOR_CONVERT_RESULT")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print("verify-editor-converter: " + re.search(r"EDITOR_CONVERT_LEDGER.*", out).group(0)[:160])
    print("verify-editor-converter: the Inspector's resource menu asked Kotlin, offered Convert to SphereShape3D and assigned "
          "Kotlin's sphere to the property, twice; no conversion item and no Kotlin call once disabled")


ESCN_SAMPLE = '[gd_scene format=3]\n\n[node name="EscnRoot" type="Node3D"]\n\n[node name="ChildA" type="Node3D" parent="."]\n'


def verify_editor_post_import():
    """P5-197: the Kotlin EditorScenePostImportPlugin through the standard addon entry, on real .escn imports.

    An isolated APFS clone gets an addon naming KotlinPostImportHost and `res://escn/sample.escn`, imported by the
    engine's own .escn scene importer; probe mode `kpostimport` runs two rounds of enable → reimport → option edit →
    reimport → disable → reimport, reading the saved scene each time (see probe.gd).
    """
    build()
    work, copy = _isolated_editor_copy("postimport")
    try:
        _addon(copy, "kotlin_post_import_plugin", "kotlin_post_import_host.kt", "P5-197")
        (copy / "escn").mkdir()
        (copy / "escn" / "sample.escn").write_text(ESCN_SAMPLE)
        log_file = work / "postimport.log"
        out = _run_isolated_editor(copy, "kpostimport", "editor-post-import.log", dict(os.environ, GODOT_KOTLIN_PIPELINE_LOG=str(log_file)),
                                   "EDITOR_POST_RESULT")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print("verify-editor-post-import: " + re.search(r"EDITOR_POST_LEDGER.*", out).group(0)[:160])
    print("verify-editor-post-import: the engine's .escn import ran Kotlin's options, pre/internal/post processing; the saved "
          "scene carried Kotlin_<marker> and followed an option edit, twice; plain again and no Kotlin call once disabled")


def verify_editor_post_import_script():
    """P5-198: a Kotlin EditorScenePostImport named by a scene's import option `import_script/path` (no addon).

    An isolated APFS clone gets `res://escn/sample.escn`; probe mode `kpostscript` names the Kotlin script in the
    .import and reimports, clears it and reimports, twice, then names a Kotlin script of another base (see probe.gd).
    The engine reports that refusal in its load-error dialog (EditorNode::add_io_error), which the probe reads.
    """
    build()
    work, copy = _isolated_editor_copy("postscript")
    try:
        (copy / "escn").mkdir()
        (copy / "escn" / "sample.escn").write_text(ESCN_SAMPLE)
        log_file = work / "postscript.log"
        out = _run_isolated_editor(copy, "kpostscript", "editor-post-import-script.log", dict(os.environ, GODOT_KOTLIN_PIPELINE_LOG=str(log_file)),
                                   "EDITOR_POSTSCRIPT_RESULT")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print("verify-editor-post-import-script: " + re.search(r"EDITOR_POSTSCRIPT_LEDGER.*", out).group(0)[:160])
    print("verify-editor-post-import-script: the import option ran the Kotlin post-import script (Script_sample in the saved "
          "scene, source path seen), twice; cleared, plain and silent; a Kotlin script of another base refused by the engine")


def verify_editor_context_menu():
    """P5-201: the Kotlin EditorContextMenuPlugin (FileSystem slot) through the standard addon entry and the dock's menu.

    An isolated APFS clone gets an addon naming KotlinContextMenuHost, `res://ctx/a.txt` and `res://ctx/notes.md`; probe
    mode `kcontext` opens the FileSystem dock's menu through its right-click signal and checks the file each Kotlin
    action writes, twice, then repeats with the plugin disabled. The direct negative controls exercise rejection
    before either the modern listing method or the action's Kotlin body runs.
    """
    build()
    work, copy = _isolated_editor_copy("context")
    try:
        _addon(copy, "kotlin_context_menu_plugin", "kotlin_context_menu_host.kt", "P5-201")
        (copy / "ctx").mkdir()
        (copy / "ctx" / "a.txt").write_text("a text file\n")
        (copy / "ctx" / "notes.md").write_text("# not a text file for the plugin\n")
        log_file = work / "context.log"
        malformed_dictionary = r"\(Dictionary(?:\[StringName, Nil\])?\) does not have the same element type"
        out = _run_isolated_editor(
            copy, "kcontext", "editor-context-menu.log", dict(os.environ, GODOT_KOTLIN_PIPELINE_LOG=str(log_file)),
            "EDITOR_CONTEXT_RESULT", expected_patterns=(
                r"^SCRIPT ERROR: Invalid type in function '_get_menu_options \(via call\)' in base "
                r"'EditorContextMenuPlugin \(kotlin_context_menu\.kt\)'\. The dictionary of argument 2 " + malformed_dictionary,
                r"^SCRIPT ERROR: Invalid type in function '<CallableCustom> \(Callable\)'\. The dictionary of argument 1 "
                + malformed_dictionary,
                r"^SCRIPT ERROR: Invalid call to function '<CallableCustom> \(Callable\)'\. Expected 1 argument\(s\)\.$",
            ),
        )
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print("verify-editor-context-menu: " + re.search(r"EDITOR_CONTEXT_LEDGER.*", out).group(0)[:160])
    print("verify-editor-context-menu: both FileSystem menu callbacks and actions ran twice; malformed context refused, "
          "no callbacks after disable, held action invalid and plugin freed")


def verify_editor_syntax_highlighting():
    """Run the Kotlin and GDScript highlighters through actual script tabs and the editor's own menu."""
    build()
    work, copy = _isolated_editor_copy("syntax-highlighting")
    try:
        _addon(copy, "kotlin_syntax_highlighter_plugin", "kotlin_syntax_highlighter_host.kt", "Syntax highlighting probe")
        inputs = copy / "highlight"
        inputs.mkdir()
        for phase in ("on", "off"):
            for round_number in range(2):
                (inputs / f"{phase}_{round_number}.gd").write_text("extends Node # orange\n# blank colors\n")
        (inputs / "twin.gd").write_text(
            '@tool\nextends EditorSyntaxHighlighter\n'
            'func _get_name() -> String:\n\treturn "GDScript Probe Colors"\n'
            'func _get_line_syntax_highlighting(line: int) -> Dictionary:\n'
            '\treturn {0: {"color": Color(1.0, 0.5, 0.0)}, 4: {"color": Color.BLUE}} if line == 0 else {}\n')
        (inputs / "native_twin.gd").write_text(
            '@tool\nextends GDScriptSyntaxHighlighter\n'
            'func _get_line_syntax_highlighting(_line: int) -> Dictionary:\n\treturn {0: {"color": Color.VIOLET}}\n')
        env = dict(os.environ, GODOT_KOTLIN_PIPELINE_LOG=str(work / "highlight.log"))
        out = _run_isolated_editor(copy, "khighlight", "editor-syntax-highlighting.log", env, "EDITOR_SYNTAX_RESULT")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print("verify-editor-syntax-highlighting: " + re.search(r"EDITOR_SYNTAX_LEDGER.*", out).group(0)[:160])
    print("verify-editor-syntax-highlighting: actual script tab selected Kotlin colors, cache invalidated, "
          "invalid output refused, two registrations and clones cleaned up")


def verify_editor_script():
    """P5-202: a Kotlin EditorScript (@GlobalClass) run from the editor's Command Palette.

    An isolated APFS clone gets `res://es/es_scene.tscn`; probe mode `kscript` opens the palette through the editor
    menu's item, finds and confirms the Kotlin entry, and reads the edited scene, twice, then once after closing that
    scene (see probe.gd).
    """
    build()
    work, copy = _isolated_editor_copy("editorscript", startup_scene="res://es/es_scene.tscn")
    try:
        (copy / "es").mkdir()
        (copy / "es" / "es_scene.tscn").write_text('[gd_scene format=3]\n\n[node name="EsRoot" type="Node3D"]\n')
        log_file = work / "editorscript.log"
        # The headless display server places the palette's popup at (0, 24) and says so once per opening.
        out = _run_isolated_editor(copy, "kscript", "editor-script.log", dict(os.environ, GODOT_KOTLIN_PIPELINE_LOG=str(log_file)),
                                   "EDITOR_SCRIPT_RESULT", expected=("ERROR: Window 0 spawned at invalid position: (0, 24).",))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print("verify-editor-script: " + re.search(r"EDITOR_SCRIPT_LEDGER.*", out).group(0)[:160])
    print("verify-editor-script: the Command Palette listed the Kotlin EditorScript and running it changed the edited scene, "
          "twice (one instance per run, freed); after closing the scene it acted on the one the editor edits")


DEBUGGER_GAME = """extends Node
# P5-178 — the played game of verify-editor-debugger: sends a message the Kotlin plugin does not capture, one it does,
# and the observer's marker; answers Kotlin's pong; never outlives a stuck editor.
var elapsed := 0.0

func _ready() -> void:
	EngineDebugger.register_message_capture("kotlin", _on_kotlin)
	EngineDebugger.send_message("other:noise", [1])
	EngineDebugger.send_message("kotlin:ping", [41, "from-game"])
	EngineDebugger.send_message("obs:ready", [])
	print("DEBUG_GAME ready active=", EngineDebugger.is_active())

func _on_kotlin(message: String, data: Array) -> bool:
	print("DEBUG_GAME got ", message, " ", data)
	if message.ends_with("pong"):
		EngineDebugger.send_message("kotlin:got_pong", [data[0]])
	return true

func _process(delta: float) -> void:
	elapsed += delta
	if elapsed > 45.0:
		get_tree().quit()
"""


def _game_processes(marker: str) -> list[str]:
    ps = subprocess.run(["ps", "-axo", "pid=,command="], text=True, stdout=subprocess.PIPE).stdout
    return [l.strip() for l in ps.splitlines() if marker in l and "ps -axo" not in l]


def verify_editor_debugger():
    """P5-178: the Kotlin EditorDebuggerPlugin through the standard addon entry, against real played games.

    An isolated APFS clone gets an addon naming KotlinDebuggerHost, a game scene that talks to the editor through
    EngineDebugger, and `--headless` as its run argument; probe mode `kdebugger` plays it three times from the headless
    editor (Kotlin plugin on, off, on again) over the editor's own local debugger connection (see probe.gd). No game
    process may outlive the editor.
    """
    build()
    work, copy = _isolated_editor_copy("debugger")
    try:
        _addon(copy, "kotlin_debugger_plugin", "kotlin_debugger_host.kt", "P5-178")
        (copy / "debugger").mkdir()
        (copy / "debugger" / "game.gd").write_text(DEBUGGER_GAME)
        (copy / "debugger" / "game.tscn").write_text('[gd_scene format=3]\n\n[ext_resource type="Script" path="res://debugger/game.gd" id="1"]\n\n'
                                                     '[node name="DebuggerGame" type="Node"]\nscript = ExtResource("1")\n')
        settings = copy / "project.godot"
        settings.write_text(settings.read_text() + '\n[editor]\n\nrun/main_run_args="--headless"\n')
        log_file = work / "debugger.log"
        out = _run_isolated_editor(copy, "kdebugger", "editor-debugger.log", dict(os.environ, GODOT_KOTLIN_PIPELINE_LOG=str(log_file)),
                                   "EDITOR_DEBUGGER_RESULT", quit_after="20000")
        left = _game_processes(str(copy))
    finally:
        for line in _game_processes(str(work)):
            subprocess.run(["kill", line.split()[0]])
        shutil.rmtree(work, ignore_errors=True)
    if left:
        raise RuntimeError(f"verify-editor-debugger: game processes outlived the editor: {left}")
    print("verify-editor-debugger: " + re.search(r"EDITOR_DEBUGGER_LEDGER.*", out).group(0)[:160])
    print("verify-editor-debugger: three played games over the editor's local debugger; the Kotlin plugin got its session, "
          "started/stopped, the kotlin: messages with their data and answered the game; silent while disabled; no game process left")


def verify_editor_pipeline():
    """P5-174/P5-175: the Kotlin EditorImportPlugin and EditorExportPlugin through the standard addon entry.

    In an isolated APFS clone of the project (renamed; removed afterwards) an addon names KotlinPipelineHost, which
    registers a Kotlin import plugin for `.kimp` files and a Kotlin export plugin. The editor phase (probe mode
    `kpipeline`) imports, reimports and stops importing as above. The export phase runs real `--export-debug` /
    `--export-release` exports of the macOS presets with the plugin enabled in project.godot — the Kotlin export plugin
    adds `res://kotlin_export_marker.txt` and skips `res://pipeline/skip_me.txt` — and one more Debug export with the
    plugin disabled. Each package's .pck is searched for both paths; the plugins' callbacks are read from their log.
    """
    build()
    build(release=True)
    work = Path(tempfile.mkdtemp(prefix="godot-kotlin-pipeline-"))
    copy = work / "project"
    subprocess.run(["cp", "-cR", str(PROJECT), str(copy)], check=True)
    settings = copy / "project.godot"
    settings.write_text(settings.read_text().replace('config/name="godot-kotlin-phase1"', 'config/name="godot-kotlin-pipeline-probe"'))
    shutil.rmtree(copy / ".godot" / "exported", ignore_errors=True)
    addon = copy / "addons" / "kotlin_pipeline_plugin"
    addon.mkdir(parents=True)
    (addon / "plugin.cfg").write_text('[plugin]\n\nname="Kotlin pipeline plugin"\ndescription="P5-174/175"\nauthor="godot-kotlin"\n'
                                      'version="1.0"\nscript="../../scripts/kotlin_pipeline_host.kt"\n')
    data = copy / "pipeline"
    data.mkdir()
    (data / "sample.kimp").write_text("initial")
    (data / "skip_me.txt").write_text("skipped by the Kotlin export plugin")
    (data / "keep_me.txt").write_text("kept")
    presets = copy / "export_presets.cfg"
    presets.write_text(re.sub(r'include_filter="[^"]*"', 'include_filter="scripts/*.kt,pipeline/*.txt"', presets.read_text()))
    log_file = work / "pipeline.log"
    env = os.environ.copy()
    env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
    env["GODOT_KOTLIN_PIPELINE_LOG"] = str(log_file)
    evidence = {}
    try:
        env["GODOT_KOTLIN_EDITOR_PROBE"] = "kpipeline"
        editor = subprocess.run([str(ENGINE), "--headless", "--editor", "--path", str(copy)],
                                env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
        (LOGS / "editor-pipeline.log").write_text(editor.stdout + f"\n[exit {editor.returncode}]\n")
        unexpected = [l for l in editor.stdout.splitlines() if re.search(r"(?:SCRIPT )?ERROR:|EDITOR_PLACEHOLDER_FAIL|Leaked instance|were leaked", l)]
        if editor.returncode != 0 or "EDITOR_PIPELINE_RESULT failures=0" not in editor.stdout or unexpected:
            raise RuntimeError(f"verify-editor-pipeline: editor phase exit {editor.returncode}, unexpected {unexpected[:2]}; see editor-pipeline.log")
        evidence["editor_rounds"] = re.search(r"EDITOR_PIPELINE_ROUNDS=.*", editor.stdout).group(0)
        env.pop("GODOT_KOTLIN_EDITOR_PROBE", None)
        enabled_line = 'enabled=PackedStringArray("res://addons/godot-kotlin/plugin.cfg", "res://addons/kotlin-editor-probe/plugin.cfg")'
        with_plugin = 'enabled=PackedStringArray("res://addons/godot-kotlin/plugin.cfg", "res://addons/kotlin-editor-probe/plugin.cfg", "res://addons/kotlin_pipeline_plugin/plugin.cfg")'
        text = settings.read_text()
        text = re.sub(r"enabled=PackedStringArray\([^)]*\)", enabled_line, text)
        runs = []
        for label, flag, preset, plugin_on in (("debug", "--export-debug", "macOS Debug", True), ("release", "--export-release", "macOS Release", True),
                                               ("debug-disabled", "--export-debug", "macOS Debug", False)):
            settings.write_text(text.replace(enabled_line, with_plugin) if plugin_on else text)
            out = work / f"out-{label}" / "Pipeline.app"
            out.parent.mkdir()
            mark = log_file.read_text().count("\n") if log_file.exists() else 0
            run = subprocess.run([str(ENGINE), "--headless", "--path", str(copy), flag, preset, str(out)], env=env, text=True,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900)
            (LOGS / f"editor-pipeline-export-{label}.log").write_text(run.stdout + f"\n[exit {run.returncode}]\n")
            lines = (log_file.read_text().splitlines() if log_file.exists() else [])[mark:]
            pcks = list(out.rglob("*.pck"))
            blob = pcks[0].read_bytes() if pcks else b""
            runs.append({"label": label, "exit": run.returncode, "plugin_enabled": plugin_on, "callbacks": lines,
                         "pck": pcks[0].name if pcks else None, "pck_bytes": len(blob),
                         "has_marker": b"kotlin_export_marker.txt" in blob, "has_skipped": b"pipeline/skip_me.txt" in blob,
                         "has_kept": b"pipeline/keep_me.txt" in blob})
        evidence["exports"] = runs
    finally:
        shutil.rmtree(work, ignore_errors=True)
    (LOGS / "editor-pipeline.json").write_text(json.dumps(evidence, indent=2) + "\n")
    problems = []
    for r in evidence["exports"]:
        expect_debug = "debug" in r["label"].split("-")[0]
        if r["exit"] != 0 or not r["pck"] or not r["has_kept"]:
            problems.append(f"{r['label']}: exit {r['exit']} pck {r['pck']} kept {r['has_kept']}")
        elif r["plugin_enabled"]:
            want = [f"export:begin debug={'true' if expect_debug else 'false'}", "export:skip res://pipeline/skip_me.txt", "export:end offered=true"]
            if [l for l in r["callbacks"] if l.startswith("export:")] != want or not r["has_marker"] or r["has_skipped"]:
                problems.append(f"{r['label']}: callbacks {r['callbacks']} marker {r['has_marker']} skipped-file-present {r['has_skipped']}")
        elif [l for l in r["callbacks"] if l.startswith("export:")] or r["has_marker"] or not r["has_skipped"]:
            problems.append(f"{r['label']}: with the plugin disabled {r['callbacks']} marker {r['has_marker']} skipped-file-present {r['has_skipped']}")
    if problems:
        raise RuntimeError("verify-editor-pipeline: " + "; ".join(problems))
    print("verify-editor-pipeline: Kotlin import plugin imported, reimported (source and option) and stopped on disable, twice; "
          "Kotlin export plugin added its file and skipped one in real Debug and Release exports, silent when disabled")


def verify_editor_plugin():
    """P5-169: a Kotlin EditorPlugin enabled and disabled through the engine's normal addon path.

    In an isolated APFS clone of the project (renamed, so its `user://` and editor caches are its own; removed
    afterwards), an addon `res://addons/kotlin_probe_plugin/plugin.cfg` names the Kotlin `@Tool` script
    `res://scripts/kotlin_plugin_probe.kt` (relative, as plugin.cfg's `script` field is resolved against the addon
    folder). The editor probe enables it with `EditorInterface.set_plugin_enabled`, checks its callbacks, its toolbar
    button and the script-instance / handout / owned-reference ledgers, disables it, and does it all twice. The copy
    is a separate project because enabling a plugin writes `editor_plugins/enabled` into project.godot.
    """
    build()
    work = Path(tempfile.mkdtemp(prefix="godot-kotlin-plugin-"))
    copy = work / "project"
    subprocess.run(["cp", "-cR", str(PROJECT), str(copy)], check=True)
    settings = copy / "project.godot"
    settings.write_text(settings.read_text().replace('config/name="godot-kotlin-phase1"', 'config/name="godot-kotlin-plugin-probe"'))
    shutil.rmtree(copy / ".godot" / "exported", ignore_errors=True)
    addon = copy / "addons" / "kotlin_probe_plugin"
    addon.mkdir(parents=True)
    (addon / "plugin.cfg").write_text('[plugin]\n\nname="Kotlin probe plugin"\ndescription="P5-169"\nauthor="godot-kotlin"\n'
                                      'version="1.0"\nscript="../../scripts/kotlin_plugin_probe.kt"\n')
    # P5-171 / P5-172 — a main-screen plugin, and a plugin that registers a Kotlin EditorInspectorPlugin.
    for name, script in (("kotlin_main_plugin", "kotlin_main_screen_probe.kt"), ("kotlin_inspector_plugin", "kotlin_inspector_host.kt")):
        folder = copy / "addons" / name
        folder.mkdir(parents=True)
        (folder / "plugin.cfg").write_text(f'[plugin]\n\nname="{name}"\ndescription="P5-171/172"\nauthor="godot-kotlin"\n'
                                           f'version="1.0"\nscript="../../scripts/{script}"\n')
    # The negative: an addon naming a Kotlin script that is not an EditorPlugin (player.kt derives from Node2D); the
    # engine refuses it ("Base type is not 'EditorPlugin'") and it stays disabled.
    wrong = copy / "addons" / "kotlin_wrong_plugin"
    wrong.mkdir(parents=True)
    (wrong / "plugin.cfg").write_text('[plugin]\n\nname="Kotlin wrong plugin"\ndescription="P5-169 negative"\nauthor="godot-kotlin"\n'
                                      'version="1.0"\nscript="../../scripts/player.kt"\n')
    env = os.environ.copy()
    env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "kplugin"
    log = LOGS / "editor-plugin.log"
    try:
        result = subprocess.run([str(ENGINE), "--headless", "--editor", "--path", str(copy), "--quit-after", "2000"],
                                env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
        code, output = result.returncode, result.stdout
    finally:
        shutil.rmtree(work, ignore_errors=True)
    log.write_text(output + f"\n[exit {code}]\n")
    # P5-171 — the engine's legacy main-screen path leaks one EditorDock per enable/disable round (the GDScript twin in
    # logs/development/p5-171-engine-twin.log prints the same three lines with the same counts): exactly these are
    # attributed to the engine; any other error, and any other count, still fails the run.
    engine_leaks = {'WARNING: 2 RIDs of type "CanvasItem" were leaked.',
                    "WARNING: 6 ObjectDB instances were leaked at exit (run with `--verbose` for details).",
                    "ERROR: 1 RID allocations of type 'PN13RendererDummy14TextureStorage12DummyTextureE' were leaked at exit."}
    unexpected = [l for l in output.splitlines() if l.strip() not in engine_leaks and
                  re.search(r"(?:SCRIPT )?ERROR:|EDITOR_PLACEHOLDER_FAIL|Leaked instance|were leaked", l)]
    if code != 0 or "EDITOR_PLUGIN_RESULT failures=0" not in output or unexpected:
        raise RuntimeError(f"verify-editor-plugin: exit {code}; see {log}")
    print("verify-editor-plugin: a Kotlin EditorPlugin enabled, called back, disabled and re-enabled through plugin.cfg; "
          f"ledgers balanced, isolated copy removed (exit {code})")


def verify_native_menu():
    """P5-158 (matrix 1.2/1.3): the six generated Callable reads that need a real macOS display server.

    Never headless: the locked editor binary runs `scene/native_menu_probe.tscn` in a small real window, in an
    isolated copy of the project (an APFS clone under a temporary directory, renamed so its `user://` and editor
    caches are its own). The probe drives DisplayServer's global menu (the dock menu root) and NativeMenu through their
    public setters only — no macOS permission is involved, the real pointer passes through the window, and the app the
    user had in front is given focus back. The process exit code is the probe's own verdict.
    """
    build()
    work = Path(tempfile.mkdtemp(prefix="godot-kotlin-menu-"))
    copy = work / "project"
    subprocess.run(["cp", "-cR", str(PROJECT), str(copy)], check=True)
    settings = copy / "project.godot"
    settings.write_text(settings.read_text().replace('config/name="godot-kotlin-phase1"', 'config/name="godot-kotlin-native-menu-probe"'))
    log = LOGS / "native-menu.log"
    front = subprocess.run(["lsappinfo", "front"], text=True, capture_output=True).stdout.strip()
    front_bundle = re.search(r'"([^"]+)"', subprocess.run(["lsappinfo", "info", "-only", "bundlepath", front],
                                                         text=True, capture_output=True).stdout or "")
    started = time.monotonic()
    try:
        result = subprocess.run([str(ENGINE), "--path", str(copy), "--resolution", "320x180", "--position", "40,40",
                                 "res://scene/native_menu_probe.tscn"], text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=120)
        code, output = result.returncode, result.stdout
    except subprocess.TimeoutExpired as expired:
        code, output = None, (expired.stdout or b"").decode() if isinstance(expired.stdout, bytes) else (expired.stdout or "")
    finally:
        if front_bundle:
            subprocess.run(["open", "-a", front_bundle.group(1)], capture_output=True)
        shutil.rmtree(work, ignore_errors=True)
    seconds = round(time.monotonic() - started, 2)
    log.write_text(output + f"\n[exit {code}]\n")
    cases = re.findall(r"^MENU_CASE (\w+) .*$", output, re.M)
    if code != 0 or "MENU_RESULT failures=0" not in output or "MENU_FAIL" in output or "MENU_DISPLAY name=macOS" not in output \
            or sorted(cases) != sorted(["ds_item", "ds_key", "nm_item", "nm_key", "nm_open", "nm_close"]):
        raise RuntimeError(f"verify-native-menu: exit {code}, cases {cases}; see {log}")
    evidence = {"exit": code, "seconds": seconds, "display": re.search(r"MENU_DISPLAY .*", output).group(0),
                "cases": re.findall(r"^MENU_CASE .*$", output, re.M), "ledger": re.search(r"MENU_LEDGER .*", output).group(0),
                "focus_returned_to": front_bundle.group(1) if front_bundle else None, "isolated_copy_removed": not work.exists()}
    (LOGS / "native-menu.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print(f"verify-native-menu: six Callable reads in a real macOS window (exit {code}, {seconds}s); "
          f"empty/held/replaced/expired/released each passed, held Callables balanced")


def verify_macos_app():
    """P5-110 (matrix 7.1): each exported .app launched the way a double-click launches it, in a real window.

    `open -g -n -W` goes through LaunchServices exactly as Finder does, but in the background (`-g`), so the user's
    frontmost window keeps focus, and `-W` waits for the product to quit on its own verdict. The product runs
    `mouse_probe`: a real macOS DisplayServer window, Kotlin controls clicked and dragged through
    `Input.parse_input_event` (the entry DisplayServerMacOS feeds OS mouse events into), its own frame saved. Whether
    this host may post *OS* pointer events is measured and recorded, never forced: without the permission no cursor
    is moved. Each run is bounded and any leftover process of that app is terminated.
    """
    probe_dir = Path(tempfile.mkdtemp(prefix="godot-kotlin-perm-"))
    (probe_dir / "check.swift").write_text(POST_EVENT_CHECK)
    permission = subprocess.run(["swift", str(probe_dir / "check.swift")], text=True, capture_output=True).stdout.strip()
    shutil.rmtree(probe_dir, ignore_errors=True)
    print(f"verify-macos-app: host {permission}")
    evidence = {"host_permissions": permission, "runs": {}}
    user_dir = project_user_dir()
    for variant, record_name in (("debug", "macos-export.json"), ("release", "macos-release-export.json")):
        record = json.loads((LOGS / record_name).read_text())
        app = ROOT / record["app"]
        if not app.exists():
            raise RuntimeError(f"verify-macos-app: no exported {variant} app at {app}; run dev.py export-macos first")
        for stale in ("probe-result.json", "mouse_probe_frame.png"):
            (user_dir / stale).unlink(missing_ok=True)
        log = LOGS / f"macos-app-{variant}.log"
        log.unlink(missing_ok=True)
        command = ["open", "-g", "-n", "-W", "--stdout", str(log), "--stderr", str(log), str(app), "--args", "--", "--probe=mouse_probe"]
        # Godot activates its own window at startup whatever `-g` asked, so the app the user had in front is noted and
        # given focus back as soon as the product has quit.
        front = subprocess.run(["lsappinfo", "front"], text=True, capture_output=True).stdout.strip()
        front_bundle = re.search(r'"([^"]+)"', subprocess.run(["lsappinfo", "info", "-only", "bundlepath", front],
                                                             text=True, capture_output=True).stdout or "")
        started = time.monotonic()
        try:
            launched = subprocess.run(command, timeout=120)
            code = launched.returncode
        except subprocess.TimeoutExpired:
            code = None
        finally:
            subprocess.run(["pkill", "-f", str(app / "Contents/MacOS")], capture_output=True)
            if front_bundle and not front_bundle.group(1).endswith("KotlinPreview.app"):
                subprocess.run(["open", "-a", front_bundle.group(1)], capture_output=True)
        seconds = round(time.monotonic() - started, 2)
        output = log.read_text() if log.exists() else ""
        result_path = user_dir / "probe-result.json"
        frame = user_dir / "mouse_probe_frame.png"
        result = json.loads(result_path.read_text()) if result_path.exists() else None
        if code != 0 or "PROBE_REQUEST channel=argv scene=mouse_probe" not in output or "MOUSE_RESULT failures=0" not in output \
                or "PROBE_CLEANUP scene=mouse_probe failures=0" not in output or re.search(r"MOUSE_FAIL|Leaked instance", output):
            raise RuntimeError(f"verify-macos-app: the {variant} app run did not pass (open exit {code}); see {log}")
        if result is None or result.get("failures") != 0 or result.get("platform") != "macOS" or not result.get("callables_balanced"):
            raise RuntimeError(f"verify-macos-app: the {variant} app wrote {result}")
        if not frame.exists() or frame.stat().st_size < 1000:
            raise RuntimeError(f"verify-macos-app: the {variant} app saved no frame")
        shot = LOGS / f"macos-app-{variant}-frame.png"
        shutil.copyfile(frame, shot)
        window = re.search(r"MOUSE_WINDOW .*", output).group(0)
        evidence["runs"][variant] = {"open_exit": code, "seconds": seconds, "window": window,
                                     "click": re.search(r"MOUSE_CLICK .*", output).group(0),
                                     "drag": re.search(r"MOUSE_DRAG .*", output).group(0),
                                     "frame": shot.name, "frame_bytes": shot.stat().st_size,
                                     "focus_returned_to": front_bundle.group(1) if front_bundle else None}
        print(f"verify-macos-app: {variant} app launched by LaunchServices, {window}, Kotlin click and drag passed, frame saved ({seconds}s)")
    # Matrix 5.4/5.1 (P5-126) — line evidence from inside the exported products. The Debug template carries the local
    # debugger: under `-d -b res://scripts/break_store.kt:<line>` the packed product (no `.kt` text in it) stops on
    # that body line, shows the members, steps to the next line with the body local, and evaluates an expression —
    # the compiled-in hooks, not the source, answer. The Release template has no debugger: the same command line runs
    # straight through.
    source = (SCRIPT_COPIES / "break_store.kt").read_text().splitlines()
    call_line = next(i + 1 for i, line in enumerate(source) if "val inner = hook.callWith(times)" in line)
    return_line = next(i + 1 for i, line in enumerate(source) if 'return "outer:' in line)
    for variant, record_name in (("debug", "macos-export.json"), ("release", "macos-release-export.json")):
        app = ROOT / json.loads((LOGS / record_name).read_text())["app"]
        binary = next((app / "Contents/MacOS").iterdir())
        env = os.environ.copy()
        env.update({"GODOT_KOTLIN_PROBE": "break_probe", "GODOT_KOTLIN_ACCEPTANCE_EXIT": "1"})
        run = subprocess.run([str(binary), "--headless", "-d", "-b", f"res://scripts/break_store.kt:{call_line}"],
                             input="bt\nmv\nn\nbt\nlv\np times * 2 + hits\nc\nc\nc\nc\n", text=True, env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        log = LOGS / f"macos-app-{variant}-break.log"
        log.write_text(run.stdout + f"\nEXIT={run.returncode}\n")
        if variant == "debug":
            needed = [f"*Frame 0 - res://scripts/break_store.kt:{call_line} in function 'kotlin_outer'",
                      "label: under-debugger\nhits: 3",
                      f"*Frame 0 - res://scripts/break_store.kt:{return_line} in function 'kotlin_outer'",
                      "inner: true", "debug> 12\n", "BREAK_RESULT failures=0"]
        else:
            # Measured: the release template refuses `-d` at startup (main.cpp:1869) and exits 1 before any scene.
            needed = ["use the `target=template_debug` SCons option"]
        missing = [n for n in needed if n not in run.stdout]
        if variant == "release" and ("Debugger Break" in run.stdout or run.returncode == 0):
            missing.append("the release product accepted -d")
        if missing or (variant == "debug" and run.returncode != 0):
            raise RuntimeError(f"verify-macos-app: the {variant} product's breakpoint run exit {run.returncode}, missing {missing[:2]}; see {log}")
        evidence["runs"][variant]["breakpoint"] = (f"stopped at break_store.kt:{call_line}, next to :{return_line}, inner and an expression read"
                                                   if variant == "debug" else "the release template refuses -d at startup (exit 1): it has no debugger")
        print(f"verify-macos-app: {variant} product under -d -b break_store.kt:{call_line}: {evidence['runs'][variant]['breakpoint']}")
    (LOGS / "macos-app.json").write_text(json.dumps(evidence, indent=2) + "\n")


def verify_native_only():
    """Kotlin/Native only: the JVM-regression gate, its three negative cases, and the products' linkage.

    `./gradlew verifyNativeOnly` runs before every compilation (build.gradle.kts). Here it is run once on the real
    tree, then once per regression it must refuse — each injected into a real input and restored byte for byte:
    (1a) a JVM-only annotation in hand-written Kotlin, (1b) the API generator emitting one again into generated
    output, (2) a JVM compilation target, (3) a JVM runtime dependency. Finally the built Debug and Release
    libraries are read with `otool -L`: neither may link anything of a JVM (libjvm, libjli, JavaVM, JavaNativeFoundation).
    """
    gradle = [str(BINDING / "gradlew"), "-p", str(BINDING), "--offline", "--console=plain", "verifyNativeOnly"]
    evidence = {}

    def run(label):
        result = subprocess.run(gradle, cwd=ROOT, env=java_env(), text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT)
        (LOGS / f"native-only-{label}.log").write_text(result.stdout + f"\nEXIT={result.returncode}\n")
        return result

    clean = run("clean")
    if clean.returncode != 0 or "verifyNativeOnly:" not in clean.stdout:
        raise RuntimeError("verify-native-only: the real tree does not pass; see logs/development/native-only-clean.log")
    evidence["clean"] = re.search(r"verifyNativeOnly: .*", clean.stdout).group(0)

    probe = BINDING / "src/scripts/kotlin/tmp_jvm_probe.kt"
    native_probe = BINDING / "src/nativeMain/kotlin/tmp_jvm_probe.kt"
    api_script = BINDING / "godot-api.gradle.kts"
    build_script = BINDING / "build.gradle.kts"
    api_text = api_script.read_text()
    build_text = build_script.read_text()
    cases = [
        ("annotation-handwritten", lambda: probe.write_text(
            "package test.project\n\n@JvmInline\nvalue class TmpJvmProbe(val value: Long)\n"),
         lambda: probe.unlink(), "tmp_jvm_probe.kt:3: JVM-only annotation `@JvmInline`"),
        # P5-91: the same annotations and APIs by other spellings — a use-site target, an annotation array, star imports.
        ("annotation-use-site", lambda: probe.write_text(
            'package test.project\n\nclass TmpJvmProbe {\n    @get:JvmName("probeValue")\n    val value: Long = 1\n}\n'),
         lambda: probe.unlink(), "tmp_jvm_probe.kt:4: JVM-only annotation `@get:JvmName`"),
        ("annotation-file-target", lambda: native_probe.write_text(
            '@file:JvmName("TmpProbe")\npackage godot.binding\n\nclass TmpJvmProbe\n'),
         lambda: native_probe.unlink(), "nativeMain/kotlin/tmp_jvm_probe.kt:1: JVM-only annotation `@file:JvmName`"),
        ("annotation-array", lambda: native_probe.write_text(
            'package godot.binding\n\nclass TmpJvmProbe {\n    @get:[JvmName("x") JvmSynthetic] val value: Long = 1\n}\n'),
         lambda: native_probe.unlink(), "JVM-only annotation `JvmName` in `@get:[JvmName(\"x\") JvmSynthetic]`"),
        ("star-import-kotlin-jvm", lambda: probe.write_text(
            "package test.project\n\nimport kotlin.jvm.*\n\nclass TmpJvmProbe\n"),
         lambda: probe.unlink(), "tmp_jvm_probe.kt:3: JVM-only API `kotlin.jvm.*`"),
        ("star-import-java", lambda: probe.write_text(
            "package test.project\n\nimport java.util.*\n\nclass TmpJvmProbe\n"),
         lambda: probe.unlink(), "tmp_jvm_probe.kt:3: JVM-only API `java.util.*`"),
        ("annotation-generated", lambda: api_script.write_text(api_text.replace(
            'append(indent).append("value class ")', 'append(indent).append("@kotlin.jvm.JvmInline\\n")\n    append(indent).append("value class ")', 1)),
         lambda: api_script.write_text(api_text), "generated/godotApi/"),
        ("jvm-target", lambda: build_script.write_text(build_text + "\nkotlin { jvm() }\n"),
         lambda: build_script.write_text(build_text), "JVM compilation target `jvm`"),
        ("jvm-dependency", lambda: build_script.write_text(build_text +
            '\nkotlin { sourceSets { nativeMain { dependencies { implementation("org.jetbrains.kotlinx:kotlinx-coroutines-core-jvm:1.9.0") } } } }\n'),
         lambda: build_script.write_text(build_text), "JVM runtime dependency `org.jetbrains.kotlinx:kotlinx-coroutines-core-jvm`"),
    ]
    for label, inject, restore, needle in cases:
        inject()
        try:
            result = run(label)
        finally:
            restore()
        if result.returncode == 0 or needle not in result.stdout:
            raise RuntimeError(f"verify-native-only: the {label} regression was not refused with `{needle}`; "
                               f"see logs/development/native-only-{label}.log")
        evidence[label] = next(line.strip() for line in result.stdout.splitlines() if needle in line)
        print(f"native-only-{label}: refused — {evidence[label]}")
    if api_script.read_text() != api_text or build_script.read_text() != build_text or probe.exists() or native_probe.exists():
        raise RuntimeError("verify-native-only: a negative case did not restore its input")
    after = run("restored")
    if after.returncode != 0:
        raise RuntimeError("verify-native-only: the restored tree does not pass; see logs/development/native-only-restored.log")

    linked = {}
    for label, library in (("debug", DEPLOYED), ("release", RELEASE_DEPLOYED)):
        if not library.exists():
            continue
        otool = subprocess.run(["otool", "-L", str(library)], text=True, capture_output=True).stdout
        jvm = [line.strip() for line in otool.splitlines() if re.search(r"libjvm|libjli|JavaVM|JavaNativeFoundation", line)]
        if jvm:
            raise RuntimeError(f"verify-native-only: the {label} library links a JVM: {jvm}")
        linked[label] = [line.strip().split(" ")[0] for line in otool.splitlines()[1:]]
    if "debug" not in linked:
        raise RuntimeError("verify-native-only: no deployed debug library to inspect; run dev.py build first")
    evidence["linked"] = linked
    (LOGS / "native-only.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print("verify-native-only: clean tree passes; JVM annotation (hand-written, use-site, file target, array, generated), "
          "kotlin.jvm/java star imports, JVM target and JVM "
          "dependency each refused; products link no JVM (" + ", ".join(f"{k}: {len(v)} libraries" for k, v in linked.items()) + ")")


def verify_editor_hot_reload():
    """P5-16: an open editor reloads a rebuilt Kotlin library in place.

    The editor opens `scene/hot_reload.tscn` — a `@Tool` node (a real instance) and a non-tool Kotlin node (an editor
    placeholder) — and leaves an unsaved edit on each. A focus-in with nothing rebuilt must not reload. Then
    `tool_store.kt` gains a method and an export and is rebuilt with the editor-open deploy (`build-staged`: the
    deployed path becomes a symlink to a new real file, which is what makes dyld map new code), and the probe sends
    the focus-in the OS sends when the window comes back: EditorNode runs `GDExtensionManager::reload_extensions()`.
    The same tool node must then run the new method with its edited export carried over and the new export present,
    the placeholder must keep its unsaved edit, and a new instance must be on the new code. The source is restored and
    rebuilt afterwards, so the project is left as it was found.
    """
    source = BINDING / "src/scripts/kotlin/tool_store.kt"
    original = source.read_text()
    anchor = "    fun kotlin_processed(): Long = processed\n"
    if anchor not in original or "kotlin_hot" in original:
        raise RuntimeError("verify-editor-hot-reload expects the untouched tool_store.kt")
    ready, go = LOGS / "editor-hot-ready.txt", LOGS / "editor-hot-go.txt"
    for marker in (ready, go):
        marker.unlink(missing_ok=True)
    build(staged=True)
    env = os.environ.copy()
    env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "hotreload"
    env["GODOT_KOTLIN_HOT_DIR"] = str(LOGS)
    log_path = LOGS / "editor-hot-reload.log"
    editor = None
    layout = preserved_editor_layout().__enter__()
    try:
        with open(log_path, "w") as log:
            reset_editor_session()
            editor = subprocess.Popen([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT),
                                       "res://scene/hot_reload.tscn"], cwd=ROOT, env=with_test_opener(env), stdout=log,
                                      stderr=subprocess.STDOUT, text=True)
            deadline = time.time() + 180
            while not ready.exists() and editor.poll() is None and time.time() < deadline:
                time.sleep(0.2)
            if not ready.exists():
                raise RuntimeError("editor-hot-reload: the editor never reached the rebuild point; see " + str(log_path))
            image_before = DEPLOYED.resolve()
            source.write_text(original.replace(anchor, anchor + "\n    // P5-16 acceptance: added while the editor is open.\n"
                                               "    @Export var hot_level: Long = 3\n\n"
                                               '    fun kotlin_hot(): String = "hot-v2"\n'))
            build(staged=True)
            if DEPLOYED.resolve() == image_before:
                raise RuntimeError("editor-hot-reload: the staged deploy did not publish a new real file")
            go.write_text("go\n")
            try:
                code = editor.wait(timeout=180)
            except subprocess.TimeoutExpired:
                editor.kill()
                raise RuntimeError("editor-hot-reload: the editor did not finish; see " + str(log_path))
    finally:
        if editor is not None and editor.poll() is None:
            editor.kill()
        layout.__exit__(None, None, None)
        source.write_text(original)
        for marker in (ready, go):
            marker.unlink(missing_ok=True)
        build(staged=True)
    output = log_path.read_text()
    for needed in ("EDITOR_HOT_RESULT failures=0", "hot reload: parked 1 script instance(s)",
                   "hot reload: restored 1 script instance(s)"):
        if needed not in output:
            raise RuntimeError(f"editor-hot-reload: missing {needed!r}; see {log_path}")
    if code != 0 or re.search(r"(?:SCRIPT )?ERROR:|Leaked instance|leaked at exit|EDITOR_PLACEHOLDER_FAIL", output):
        raise RuntimeError(f"editor-hot-reload: exit {code}, or an engine error / probe failure; see {log_path}")
    exit_ledger = re.findall(r"script counters: .*?instance_create=(\d+) .*?instance_free=(\d+) .*?instances_alive=(\d+)", output)
    if not exit_ledger or exit_ledger[-1][2] != "0" or exit_ledger[-1][0] != exit_ledger[-1][1]:
        raise RuntimeError(f"editor-hot-reload: the new library's exit ledger is {exit_ledger[-1] if exit_ledger else None}")
    print("editor-hot-reload: passed (tool instance on the rebuilt code with its edit, placeholder edit kept, "
          "unchanged focus-in did not reload)")


def verify_editor_source_workflow():
    env = editor_environment({key: value for key, value in java_env().items()
                              if not key.startswith("GODOT_KOTLIN_COMPLETION_")})
    # Let compiler workers run without a competing unbounded editor frame loop.
    command = [str(ENGINE), "--headless", "--editor", "--path", str(PROJECT), "--max-fps", "60"]
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "ksourceworkflow"
    output = execute(command,
                     # The complete reference matrix took 173 seconds with its per-query limits intact.
                     "editor-source-workflow", env=env, timeout=240)
    marker = (
        "KOTLIN_SOURCE_WORKFLOW completion=true trailing=true bare_lambda=true "
        "generic_lambda=true hover=true hover_cleared=true wrong_body_refused=true disk_unchanged=true"
    )
    if marker not in output or "KOTLIN_SOURCE_WORKFLOW_RESULT failures=0" not in output:
        raise RuntimeError("Default Kotlin source workflow failed; see logs/development/editor-source-workflow.log")
    print("editor-source-workflow: passed")

    env["GODOT_KOTLIN_EDITOR_PROBE"] = "kconstructorreference"
    output = execute(command,
                     "editor-constructor-reference", env=env, timeout=180)
    marker = ("KOTLIN_CONSTRUCTOR_REFERENCE primary=true overloaded_secondary=true "
              "typed_completion=true hover=true hover_cleared=true ambiguous_refused=true")
    if marker not in output or "KOTLIN_CONSTRUCTOR_REFERENCE_RESULT failures=0" not in output:
        raise RuntimeError("Kotlin constructor reference workflow failed; see logs/development/editor-constructor-reference.log")
    print("editor-constructor-reference: passed")


TILE_RUNTIME_PROBE_RESULT = (
    "TILE_RUNTIME mounted=true accepted=true collisions=true unchanged=true cleanup_notice=true "
    "declined=true restored=true removed=true"
)


def verify_tile_runtime():
    name = "tile-runtime"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/tile-runtime/probe.gd")], name, timeout=45)
    if ("TILE_RUNTIME_RESULT failures=0" not in output or TILE_RUNTIME_PROBE_RESULT not in output
            or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Tile runtime collision update failed; see logs/development/{name}.log")
    print("Tile runtime collision update: called, declined, restored and cleaned")


AUDIO_PLAYLIST_METADATA_PROBE_RESULT = (
    "AUDIO_PLAYLIST_METADATA mounted=true retained=true combined=6.5 detached=2.5 emptied=0.0 "
    "derived=true zero_beats=true zero_bpm=true detached_trace=true slots_cleared=true released=true"
)


WAV_IMPORT_SHARED_RESULT = (
    "WAV_IMPORT_SHARED converted=true file=true trim=true codecs=true refused=true text=true binary=true "
    "detached=true released=true cleaned=true"
)


def verify_wav_import():
    name = "wav-import"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/wav-import/probe.gd")], name, timeout=60)
    if (WAV_IMPORT_SHARED_RESULT not in output or "WAV_IMPORT_RESULT failures=0" not in output
            or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Typed WAV import failed; see logs/development/{name}.log")
    print("WAV import: buffer and file, PCM conversion, compression, retention and cleanup passed")


def verify_audio_playlist_metadata():
    name = "audio-playlist-metadata"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/audio-playlist-metadata/probe.gd")], name, timeout=45)
    if ("AUDIO_PLAYLIST_METADATA_RESULT failures=0" not in output or AUDIO_PLAYLIST_METADATA_PROBE_RESULT not in output
            or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Audio playlist metadata failed; see logs/development/{name}.log")
    print("Audio playlist metadata: beat-derived duration, fallback, detachment and release passed")


FONT_METRICS_TEXT_SERVER_PROBE_RESULT = (
    "FONT_METRICS_TEXT_SERVER mounted=true registered=true handles=true metrics=true typed=true detached=true "
    "generic_unchanged=true refused=true removed=true cleared=true closed=true reopened=true cleaned_handles=true "
    "unregistered=true released=true"
)


FONT_CACHE_INFO_SHARED_RESULT = (
    "FONT_CACHE_INFO_SHARED exact=true detached=true foreign=true removed=true cleared=true closed=true reopened=true"
)
FONT_CACHE_INFO_KOTLIN_RESULT = "FONT_CACHE_INFO_KOTLIN rejected=true maximum=true restored=true"


FONT_GLYPH_CONTOURS_SHARED_RESULT = (
    "FONT_GLYPH_CONTOURS_SHARED exact=true triangulated=true detached=true curves=true absent=true"
)
FONT_GLYPH_CONTOURS_KOTLIN_RESULT = "FONT_GLYPH_CONTOURS_KOTLIN rejected=true maximum=true restored=true"


MESH_BLEND_SHAPES_SHARED_RESULT = (
    "MESH_BLEND_SHAPES_SHARED exact=true detached=true imported=true surface=true empty=true released=true"
)


def verify_mesh_blend_shapes():
    name = "mesh-blend-shapes"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/mesh-blend-shapes/probe.gd")], name, timeout=45)
    if (MESH_BLEND_SHAPES_SHARED_RESULT not in output or "MESH_BLEND_SHAPES_RESULT failures=0" not in output
            or "MESH_BLEND_SHAPES_KOTLIN refused=true restored=true" not in output
            or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Mesh blend shape workflow failed; see logs/development/{name}.log")
    print("Mesh blend shapes: typed targets, importer, SurfaceTool and release passed")


FONT_GLYPH_CATALOG_SHARED_RESULT = "FONT_GLYPH_CATALOG_SHARED exact=true detached=true refused=true reset=true"

FONT_SUPPORT_OVERRIDES_SHARED_RESULT = (
    "FONT_SUPPORT_OVERRIDES_SHARED values=true detached=true foreign=true removed=true closed=true reopened=true"
)


FONT_VARIATION_AXES_SHARED_RESULT = "FONT_VARIATION_AXES_SHARED exact=true detached=true foreign=true closed=true reopened=true"
FONT_VARIATION_AXES_KOTLIN_RESULT = "FONT_VARIATION_AXES_KOTLIN refused=true maximum=true restored=true"


def verify_font_metrics_text_server():
    name = "font-metrics-text-server"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/font-metrics-text-server/probe.gd")], name, timeout=45)
    if ("FONT_METRICS_TEXT_SERVER_RESULT failures=0" not in output or FONT_METRICS_TEXT_SERVER_PROBE_RESULT not in output
            or FONT_CACHE_INFO_SHARED_RESULT not in output or FONT_CACHE_INFO_KOTLIN_RESULT not in output
            or FONT_GLYPH_CATALOG_SHARED_RESULT not in output or FONT_SUPPORT_OVERRIDES_SHARED_RESULT not in output
            or FONT_VARIATION_AXES_SHARED_RESULT not in output or FONT_VARIATION_AXES_KOTLIN_RESULT not in output
            or FONT_GLYPH_CONTOURS_SHARED_RESULT not in output or FONT_GLYPH_CONTOURS_KOTLIN_RESULT not in output
            or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Font metrics TextServer failed; see logs/development/{name}.log")
    print("Font metrics TextServer: borrowed RID, scalar metrics, typed pairs and cache records, and cleanup passed")


LOCALE_TEXT_SERVER_PROBE_RESULT = (
    "LOCALE_TEXT_SERVER mounted=true registered=true primary_preserved=true direction=true number=true case_mapping=true "
    "passthrough=true packed=true detached=true unmatched=true reattached=true unregistered=true signals=true released=true"
)


TEXT_SERVER_SHAPING_SHARED_RESULT = "TEXT_SERVER_SHAPING_SHARED exact=true detached=true refused=true released=true"


def verify_locale_text_server():
    name = "locale-text-server"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/locale-text-server/probe.gd")], name, timeout=45)
    failures = ("LOCALE_TEXT_SERVER_RESULT failures=0" not in output or LOCALE_TEXT_SERVER_PROBE_RESULT not in output
                or TEXT_SERVER_SHAPING_SHARED_RESULT not in output
                or "TEXT_SERVER_SHAPING_KOTLIN invalid_intervals_refused=true" not in output
                or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output))
    if failures:
        raise RuntimeError(f"Locale TextServer failed; see logs/development/{name}.log")
    print("Locale TextServer: registration, public conversion, packed ranges and release passed")


CAMERA_FEED_PROBE_RESULT = (
    "CAMERA_FEED monitoring_off=true registered=true formats=true detached=true malformed=true oversize=true "
    "applied=true activation_refused=true activated=true active_refused=true deactivated=true recovery=true "
    "removed=true released=true"
)


def verify_camera_feed():
    name = "synthetic-camera-feed"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/camera-feed/probe.gd")], name, timeout=45)
    failures = ("CAMERA_FEED_RESULT failures=0" not in output or CAMERA_FEED_PROBE_RESULT not in output
                or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output))
    if failures:
        raise RuntimeError(f"Synthetic CameraFeed failed; see logs/development/{name}.log")
    print("Synthetic CameraFeed: descriptor records, format and activation refusal, registration and release passed")


OUTLINE_ROWS_SHARED_RESULT = "OUTLINE_ROWS_SHARED exact=true detached=true consumed=true binary=true text=true"
PACKED_VECTOR3_MAP_SHARED_RESULT = ("PACKED_VECTOR3_MAP_SHARED exact=true detached=true consumed=true baked=true "
                                    "refused=true cleared=true binary=true text=true")

PACKED_COLOR_MAP_SHARED_RESULT = ("PACKED_COLOR_MAP_SHARED exact=true detached=true consumed=true sampled=true "
                                  "refused=true binary=true text=true")


PROJECTED_OBSTRUCTIONS_SHARED_RESULT = (
    "PROJECTED_OBSTRUCTIONS_SHARED exact=true detached=true centers=true radius=true refused=true "
    "binary=true text=true cleared=true released=true"
)


NAVIGATION_PATH_SNAPSHOTS_TRACE = [
    "NAVIGATION_PATH_SNAPSHOTS_DIMENSION 2d linked=true partial=true omitted=true refused=true empty=true",
    "NAVIGATION_PATH_SNAPSHOTS_DIMENSION 3d linked=true partial=true omitted=true refused=true empty=true",
    "NAVIGATION_PATH_SNAPSHOTS_SHARED 2d=true 3d=true detached=true",
    "NAVIGATION_PATH_SNAPSHOTS_RESULT failures=0",
]


PROJECTED_OBSTRUCTIONS_3D_SHARED_RESULT = (
    "PROJECTED_OBSTRUCTIONS_3D_SHARED exact=true detached=true holes=true height=true inflation=true "
    "refused=true binary=true text=true cleared=true released=true"
)


RPC_PAYLOAD_SHARED_RESULT = (
    "RPC_PAYLOAD_SHARED installed=true direct=true node=true deliveries=true copied=true refused=true "
    "restored=true no_target=true released=true"
)


PHYSICS_SHAPE_SNAPSHOTS_SHARED_RESULT = (
    "PHYSICS_SHAPE_SNAPSHOTS_SHARED exact_2d=true exact_3d=true alive=true capacity=true invalid=true "
    "excluded=true retained=true stale=true released=true"
)


def verify_physics_shape_snapshots():
    name = "physics-shape-snapshots"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/physics-shape-snapshots/probe.gd")], name, timeout=60)
    if (PHYSICS_SHAPE_SNAPSHOTS_SHARED_RESULT not in output or "PHYSICS_SHAPE_SNAPSHOTS_RESULT failures=0" not in output
            or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Physics shape snapshots failed; see logs/development/{name}.log")
    print("Physics shape snapshots: 2D and 3D overlaps, capacity, reuse and detached identities passed")


PHYSICS_RAY_SNAPSHOTS_SHARED_RESULT = (
    "PHYSICS_RAY_SNAPSHOTS_SHARED exact_2d=true exact_3d=true alive=true invalid=true "
    "reused=true missed=true preserved=true stale=true released=true"
)


def verify_physics_ray_snapshots():
    name = "physics-ray-snapshots"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/physics-ray-snapshots/probe.gd")], name, timeout=60)
    if (PHYSICS_RAY_SNAPSHOTS_SHARED_RESULT not in output or "PHYSICS_RAY_SNAPSHOTS_RESULT failures=0" not in output
            or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Physics ray snapshots failed; see logs/development/{name}.log")
    print("Physics ray snapshots: 2D and 3D ray hits, buffer reuse and detached geometry passed")


PHYSICS_MOTION_SNAPSHOTS_SHARED_RESULT = (
    "PHYSICS_MOTION_SNAPSHOTS_SHARED exact_2d=true exact_3d=true invalid_shape=true invalid_motion=true "
    "untouched=true cleared=true retained=true released=true"
)


def verify_physics_motion_snapshots():
    name = "physics-motion-snapshots"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/physics-motion-snapshots/probe.gd")], name, timeout=60)
    if (PHYSICS_MOTION_SNAPSHOTS_SHARED_RESULT not in output or "PHYSICS_MOTION_SNAPSHOTS_RESULT failures=0" not in output
            or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Physics motion snapshots failed; see logs/development/{name}.log")
    print("Physics motion snapshots: 2D and 3D motion bounds, clear paths and buffer release passed")


PHYSICS_CONTACT_SNAPSHOTS_SHARED_RESULT = (
    "PHYSICS_CONTACT_SNAPSHOTS_SHARED point_2d=true point_3d=true pairs_2d=true pairs_3d=true "
    "rest_2d=true rest_3d=true alive=true invalid=true untouched=true missed=true stale=true retained=true released=true"
)


def verify_physics_contact_snapshots():
    name = "physics-contact-snapshots"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/physics-contact-snapshots/probe.gd")], name, timeout=60)
    if (PHYSICS_CONTACT_SNAPSHOTS_SHARED_RESULT not in output or "PHYSICS_CONTACT_SNAPSHOTS_RESULT failures=0" not in output
            or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Physics contact snapshots failed; see logs/development/{name}.log")
    print("Physics contact snapshots: 2D and 3D points, contact pairs, rest geometry and release passed")


PHYSICS_BODY_MOTION_SNAPSHOTS_SHARED_RESULT = (
    "PHYSICS_BODY_MOTION_SNAPSHOTS_SHARED exact_2d=true exact_3d=true multiple=true alive=true unmoved=true "
    "detached=true invalid=true untouched=true capacity=true cleared=true stale=true retained=true released=true"
)


def verify_physics_body_motion_snapshots():
    name = "physics-body-motion-snapshots"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/physics-body-motion-snapshots/probe.gd")], name, timeout=60)
    if (PHYSICS_BODY_MOTION_SNAPSHOTS_SHARED_RESULT not in output or "PHYSICS_BODY_MOTION_SNAPSHOTS_RESULT failures=0" not in output
            or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Physics motion snapshots failed; see logs/development/{name}.log")
    print("Physics body motion snapshots: travel, collision identities, multiple contacts and clear paths passed")


def verify_rpc_payload():
    name = "rpc-payload"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/rpc-payload/probe.gd")], name, timeout=60)
    if (RPC_PAYLOAD_SHARED_RESULT not in output or "RPC_PAYLOAD_RESULT failures=0" not in output
            or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"RPC payload workflow failed; see logs/development/{name}.log")
    print("RPC payload: direct API, node routing, detached packed data, refusal and release passed")


def verify_projected_obstructions():
    name = "projected-obstructions"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/projected-obstructions/probe.gd")], name, timeout=60)
    if (PROJECTED_OBSTRUCTIONS_SHARED_RESULT not in output or "PROJECTED_OBSTRUCTIONS_RESULT failures=0" not in output
            or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Navigation projected obstructions failed; see logs/development/{name}.log")
    print("Projected obstructions: typed records, actual carve bake, persistence and release passed")


def verify_projected_obstructions_3d():
    name = "projected-obstructions-3d"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/projected-obstructions-3d/probe.gd")], name, timeout=60)
    if (PROJECTED_OBSTRUCTIONS_3D_SHARED_RESULT not in output or "PROJECTED_OBSTRUCTIONS_3D_RESULT failures=0" not in output
            or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"3D navigation projected obstructions failed; see logs/development/{name}.log")
    print("3D projected obstructions: actual height and carve bake, persistence and release passed")


def navigation_path_snapshots_passed(output):
    trace = [line for line in output.splitlines() if line.startswith("NAVIGATION_PATH_SNAPSHOTS_")]
    return (trace == NAVIGATION_PATH_SNAPSHOTS_TRACE and not engine_diagnostic_lines(output)
            and not re.search(r"Leaked instance|leaked at exit", output))


NODE_CHILD_OPTIONS_SHARED_RESULT = (
    "NODE_CHILD_OPTIONS_SHARED readback=true regular=true all=true readable=true resolved=true freed=true"
)


def verify_node_child_options():
    name = "node-child-options"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/node-child-options/probe.gd")], name, timeout=60)
    if (NODE_CHILD_OPTIONS_SHARED_RESULT not in output or "NODE_CHILD_OPTIONS_RESULT failures=0" not in output
            or "NODE_CHILD_OPTIONS_NATIVE invalid_mode_refused=true" not in output
            or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Node child options failed; see logs/development/{name}.log")
    print("Node child options: internal placement, names, typed lookup and parent release passed")


def verify_navigation_path_snapshots():
    name = "navigation-path-snapshots"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/navigation-path-snapshots/probe.gd")], name, timeout=60)
    if not navigation_path_snapshots_passed(output):
        raise RuntimeError(f"Navigation path snapshots failed; see logs/development/{name}.log")
    print("Navigation path snapshots: 2D/3D links, metadata columns, refusal and detached results passed")


NAMED_2D_PATHS_SHARED_RESULT = (
    "NAMED_2D_PATHS_SHARED defaults=true metadata=true exact=true detached=true consumed=true baked=true "
    "selection_refused=true cleared=true binary=true text=true released=true"
)


def verify_grouped_geometry():
    name = "grouped-geometry"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/grouped-geometry/probe.gd")], name, timeout=60)
    if ("GROUPED_GEOMETRY_KOTLIN invalid_state_preserved=true" not in output
            or "GROUPED_GEOMETRY_RESULT failures=0" not in output or engine_diagnostic_lines(output)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Grouped geometry failed; see logs/development/{name}.log")
    print("Grouped geometry: typed outlines and tangents, Curve2D and ImporterMesh baking, and resource reload passed")


def verify_grouped_animation_samples():
    name = "grouped-animation-samples"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/grouped-animation-samples/probe.gd")], name, timeout=60)
    if ("GROUPED_ANIMATION_SAMPLES_KOTLIN invalid_state_preserved=true" not in output
            or "GROUPED_ANIMATION_SAMPLES_RESULT failures=0" not in output or engine_diagnostic_lines(output)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Grouped animation samples failed; see logs/development/{name}.log")
    print("Grouped animation samples: typed rows, interpolation, refusal and precision-preserving resource reload passed")


def verify_grouped_integer_rows():
    name = "grouped-integer-rows"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/grouped-integer-rows/probe.gd")], name, timeout=60)
    if ("GROUPED_INTEGER_ROWS_KOTLIN invalid_state_preserved=true" not in output
            or "GROUPED_INTEGER_ROWS_RESULT failures=0" not in output or engine_diagnostic_lines(output)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Grouped integer rows failed; see logs/development/{name}.log")
    print("Grouped integer rows: typed rows, AStar2D, ArrayMesh, refusal and resource reload passed")


def verify_grouped_binary_chunks():
    name = "grouped-binary-chunks"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/grouped-binary-chunks/probe.gd")], name, timeout=60)
    if ("GROUPED_BINARY_CHUNKS_KOTLIN invalid_state_preserved=true" not in output
            or "GROUPED_BINARY_CHUNKS_RESULT failures=0" not in output or engine_diagnostic_lines(output)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Grouped binary chunks failed; see logs/development/{name}.log")
    print("Grouped binary chunks: typed buffers, GLTFState, refusal and resource reload passed")


def verify_grouped_translation_rows():
    name = "grouped-translation-rows"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/grouped-translation-rows/probe.gd")], name, timeout=60)
    if ("GROUPED_TRANSLATION_ROWS_KOTLIN limits=true refused=true output_refused=true reverted=true cleared=true" not in output
            or "GROUPED_TRANSLATION_ROWS_RESULT failures=0" not in output or engine_diagnostic_lines(output)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Grouped translation rows failed; see logs/development/{name}.log")
    print("Grouped translation rows: typed locale rows, context, refusal and resource reload passed")


def verify_grouped_palettes():
    name = "grouped-palettes"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/grouped-palettes/probe.gd")], name, timeout=60)
    if ("GROUPED_PALETTES_KOTLIN invalid_state_preserved=true" not in output
            or "GROUPED_PALETTES_RESULT failures=0" not in output or engine_diagnostic_lines(output)):
        raise RuntimeError(f"Grouped palettes failed; see logs/development/{name}.log")
    print("Grouped palettes: HDR colors, Gradient, refusal, resource reload and cleanup passed")


def verify_grouped_3d_paths():
    name = "grouped-3d-paths"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/grouped-paths-3d/probe.gd")], name, timeout=60)
    if ("GROUPED_3D_PATHS_RESULT failures=0" not in output or engine_diagnostic_lines(output)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Grouped 3D paths failed; see logs/development/{name}.log")
    print("Grouped 3D paths: typed segments, Curve3D, refusal, resource reload and cleanup passed")


def verify_named_2d_paths():
    name = "named-2d-paths"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/named-paths-2d/probe.gd")], name, timeout=60)
    required = (NAMED_2D_PATHS_SHARED_RESULT,
                "NAMED_2D_PATHS_KOTLIN limits=true refused=true overflow_refused=true reverted=true cleared=true",
                "NAMED_2D_PATHS_RESULT failures=0")
    diagnostics = engine_diagnostic_lines(output)
    if (any(marker not in output for marker in required) or len(diagnostics) != 8
            or any("Cannot convert argument 1 from Dictionary to Dictionary" not in line for line in diagnostics)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Named 2D path dictionary failed; see logs/development/{name}.log")
    env = editor_environment()
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "knamed2dpaths"
    name = "editor-named-2d-paths"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT),
                      "--max-fps", "60", "--quit-after", "2400"], name, env=env, timeout=95)
    if ("EDITOR_NAMED_2D_PATHS metadata=true edited=true undo_redo=true cleaned=true" not in output
            or "EDITOR_NAMED_2D_PATHS_RESULT failures=0" not in output or engine_diagnostic_lines(output)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Named 2D path Inspector failed; see logs/development/{name}.log")
    print("Named 2D paths: typed dictionary, Curve2D baking, refusal, persistence and Inspector passed")


NAMED_MESH_INDICES_SHARED_RESULT = (
    "NAMED_MESH_INDICES_SHARED defaults=true metadata=true exact=true detached=true consumed=true topology=true "
    "selection_refused=true signed=true binary=true text=true released=true"
)


def verify_named_mesh_indices():
    name = "named-mesh-indices"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/named-mesh-indices/probe.gd")], name, timeout=60)
    required = (NAMED_MESH_INDICES_SHARED_RESULT,
                "NAMED_MESH_INDICES_KOTLIN limits=true refused=true oversized_return_refused=true reverted=true cleared=true",
                "NAMED_MESH_INDICES_RESULT failures=0")
    diagnostics = engine_diagnostic_lines(output)
    if (any(marker not in output for marker in required) or len(diagnostics) != 7
            or any("Cannot convert argument 1 from Dictionary to Dictionary" not in line for line in diagnostics)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Named mesh index dictionary failed; see logs/development/{name}.log")
    env = editor_environment()
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "knamedmeshindices"
    name = "editor-named-mesh-indices"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT),
                      "--max-fps", "60", "--quit-after", "2400"], name, env=env, timeout=95)
    if ("EDITOR_NAMED_MESH_INDICES metadata=true edited=true undo_redo=true cleaned=true" not in output
            or "EDITOR_NAMED_MESH_INDICES_RESULT failures=0" not in output or engine_diagnostic_lines(output)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Named mesh index Inspector failed; see logs/development/{name}.log")
    print("Named mesh indices: typed dictionary, ArrayMesh topology, refusal, persistence and Inspector passed")


NAMED_TRANSLATION_ROWS_SHARED_RESULT = (
    "NAMED_TRANSLATION_ROWS_SHARED defaults=true metadata=true exact=true detached=true localized=true contextual=true "
    "refused_selection=true removed=true binary=true text=true released=true"
)


def verify_named_translation_rows():
    name = "named-translation-rows"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/named-translation-rows/probe.gd")], name, timeout=60)
    required = (NAMED_TRANSLATION_ROWS_SHARED_RESULT,
                "NAMED_TRANSLATION_ROWS_KOTLIN limits=true refused=true output_refused=true reverted=true cleared=true",
                "NAMED_TRANSLATION_ROWS_RESULT failures=0")
    diagnostics = engine_diagnostic_lines(output)
    if (any(marker not in output for marker in required) or len(diagnostics) != 9
            or any("Cannot convert argument 1 from Dictionary to Dictionary" not in line for line in diagnostics)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Named translation row dictionary failed; see logs/development/{name}.log")
    env = editor_environment()
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "knamedtranslationrows"
    name = "editor-named-translation-rows"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT),
                      "--max-fps", "60", "--quit-after", "2400"], name, env=env, timeout=95)
    if ("EDITOR_NAMED_TRANSLATION_ROWS metadata=true edited=true undo_redo=true cleaned=true" not in output
            or "EDITOR_NAMED_TRANSLATION_ROWS_RESULT failures=0" not in output or engine_diagnostic_lines(output)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Named translation row Inspector failed; see logs/development/{name}.log")
    print("Named mesh indices: typed dictionary, contextual localization, refusal, persistence and Inspector passed")


NAMED_ANIMATION_SAMPLES_SHARED_RESULT = (
    "NAMED_ANIMATION_SAMPLES_SHARED defaults=true metadata=true exact=true detached=true track=true sampled=true "
    "refused_selection=true binary=true text=true precision=true released=true"
)


def verify_named_animation_samples():
    name = "named-animation-samples"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/named-animation-samples/probe.gd")], name, timeout=60)
    required = (NAMED_ANIMATION_SAMPLES_SHARED_RESULT,
                "NAMED_ANIMATION_SAMPLES_KOTLIN limits=true refused=true output_refused=true reverted=true cleared=true",
                "NAMED_ANIMATION_SAMPLES_RESULT failures=0")
    diagnostics = engine_diagnostic_lines(output)
    if (any(marker not in output for marker in required) or len(diagnostics) != 12
            or any("Cannot convert argument 1 from Dictionary to Dictionary" not in line for line in diagnostics)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Named animation sample dictionary failed; see logs/development/{name}.log")
    env = editor_environment()
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "knamedanimationsamples"
    name = "editor-named-animation-samples"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT),
                      "--max-fps", "60", "--quit-after", "2400"], name, env=env, timeout=95)
    if ("EDITOR_NAMED_ANIMATION_VALUES metadata=true edited=true undo_redo=true cleaned=true" not in output
            or "EDITOR_NAMED_ANIMATION_TIMES metadata=true edited=true undo_redo=true cleaned=true" not in output
            or "EDITOR_NAMED_ANIMATION_SAMPLES_RESULT failures=0" not in output or engine_diagnostic_lines(output)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Named animation sample Inspector failed; see logs/development/{name}.log")
    print("Named animation samples: typed dictionary, Animation track, refusal, persistence and Inspector passed")


NAMED_ASTAR_ROUTES_SHARED_RESULT = (
    "NAMED_ASTAR_ROUTES_SHARED defaults=true metadata=true exact=true detached=true connected=true path=true "
    "selection_refused=true signed=true binary=true text=true released=true"
)


def verify_named_astar_routes():
    name = "named-astar-routes"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/named-astar-routes/probe.gd")], name, timeout=60)
    required = (NAMED_ASTAR_ROUTES_SHARED_RESULT,
                "NAMED_ASTAR_ROUTES_KOTLIN limits=true refused=true oversized_return_refused=true reverted=true cleared=true",
                "NAMED_ASTAR_ROUTES_RESULT failures=0")
    diagnostics = engine_diagnostic_lines(output)
    if (any(marker not in output for marker in required) or len(diagnostics) != 7
            or any("Cannot convert argument 1 from Dictionary to Dictionary" not in line for line in diagnostics)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Named AStar route dictionary failed; see logs/development/{name}.log")
    env = editor_environment()
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "knamedastarroutes"
    name = "editor-named-astar-routes"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT),
                      "--max-fps", "60", "--quit-after", "2400"], name, env=env, timeout=95)
    if ("EDITOR_NAMED_ASTAR_ROUTES metadata=true edited=true undo_redo=true cleaned=true" not in output
            or "EDITOR_NAMED_ASTAR_ROUTES_RESULT failures=0" not in output or engine_diagnostic_lines(output)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Named AStar route Inspector failed; see logs/development/{name}.log")
    print("Named AStar routes: typed dictionary, AStar2D directed path, refusal, persistence and Inspector passed")


NAMED_MESH_TANGENTS_SHARED_RESULT = (
    "NAMED_MESH_TANGENTS_SHARED defaults=true metadata=true exact=true detached=true imported=true baked=true "
    "selection_refused=true binary=true text=true released=true"
)


def verify_named_mesh_tangents():
    name = "named-mesh-tangents"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/named-mesh-tangents/probe.gd")], name, timeout=60)
    required = (NAMED_MESH_TANGENTS_SHARED_RESULT,
                "NAMED_MESH_TANGENTS_KOTLIN limits=true refused=true overflow_refused=true reverted=true cleared=true",
                "NAMED_MESH_TANGENTS_RESULT failures=0")
    diagnostics = engine_diagnostic_lines(output)
    if (any(marker not in output for marker in required) or len(diagnostics) != 8
            or any("Cannot convert argument 1 from Dictionary to Dictionary" not in line for line in diagnostics)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Named mesh tangent dictionary failed; see logs/development/{name}.log")
    env = editor_environment()
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "knamedmeshtangents"
    name = "editor-named-mesh-tangents"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT),
                      "--max-fps", "60", "--quit-after", "2400"], name, env=env, timeout=95)
    if ("EDITOR_NAMED_MESH_TANGENTS metadata=true edited=true undo_redo=true cleaned=true" not in output
            or "EDITOR_NAMED_MESH_TANGENTS_RESULT failures=0" not in output or engine_diagnostic_lines(output)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Named mesh tangent Inspector failed; see logs/development/{name}.log")
    print("Named mesh tangents: typed dictionary, ImporterMesh tangent bake, refusal, persistence and Inspector passed")


VISUAL_SHADER_CODE_SHARED_RESULT = "VISUAL_SHADER_CODE_SHARED ports=true generated=true removed=true released=true"


def verify_visual_shader_code():
    name = "visual-shader-code"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/visual-shader-code/probe.gd")], name, timeout=60)
    required = (VISUAL_SHADER_CODE_SHARED_RESULT,
                "VISUAL_SHADER_CODE_KOTLIN typed=true refused=true unchanged=true ordinary=true",
                "VISUAL_SHADER_CODE_RESULT failures=0")
    diagnostics = engine_diagnostic_lines(output)
    if (any(marker not in output for marker in required) or len(diagnostics) != 5
            or any("::_get_code" not in line or "Cannot convert argument" not in line for line in diagnostics)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Visual shader code callback failed; see logs/development/{name}.log")
    print("Visual shader code: typed port names, engine source generation, refusal and cleanup passed")


ANIMATION_TRACK_VALUES_TRACE = [
    "ANIMATION_TRACK_VALUES_SHARED read=true preserved=true released=true owner_drop=true",
    "ANIMATION_TRACK_VALUES_RESULT failures=0",
]
ANIMATION_TRACK_VALUES_REFUSAL = "ANIMATION_TRACK_VALUES_KOTLIN refused=true"


def animation_track_values_passed(output, shared=False):
    trace = [line for line in output.splitlines() if line.startswith("ANIMATION_TRACK_VALUES_")]
    expected = ANIMATION_TRACK_VALUES_TRACE if shared else [ANIMATION_TRACK_VALUES_REFUSAL, *ANIMATION_TRACK_VALUES_TRACE]
    counters = [line for line in output.splitlines() if line.startswith("[godot-kotlin] script counters:")]
    if not shared and len(counters) != 1:
        return False
    return (trace == expected and all("owned_live=0" in line for line in counters) and not export_log_errors(output)
            and not re.search(r"Leaked instance|leaked at exit", output))


def verify_animation_track_values():
    name = "animation-track-values"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/animation-track-values/probe.gd")], name, timeout=60)
    if not animation_track_values_passed(output):
        raise RuntimeError(f"Animation owned track reads failed; see logs/development/{name}.log")
    print("Animation track values: discrete resources, packed snapshots, invalid input and owner cleanup passed")


CALLABLE_RESULT_VALUE_TRACE = [
    "CALLABLE_RESULT_VALUE_SHARED read=true survived=true invoked=true released=true owner_drop=true",
    "CALLABLE_RESULT_VALUE_RESULT failures=0",
]
CALLABLE_RESULT_VALUE_REFUSAL = "CALLABLE_RESULT_VALUE_KOTLIN expired_refused=true"


def callable_result_value_passed(output, shared=False):
    trace = [line for line in output.splitlines() if line.startswith("CALLABLE_RESULT_VALUE_")]
    expected = CALLABLE_RESULT_VALUE_TRACE if shared else [CALLABLE_RESULT_VALUE_REFUSAL, *CALLABLE_RESULT_VALUE_TRACE]
    counters = [line for line in output.splitlines() if line.startswith("[godot-kotlin] script counters:")]
    if not shared and len(counters) != 1:
        return False
    drained = all(all(counter in line for counter in ("cb_borrow_live=0", "cb_held_live=0", "owned_live=0"))
                  for line in counters)
    return (trace == expected and drained and not export_log_errors(output)
            and not re.search(r"Leaked instance|leaked at exit", output))


def verify_callable_result_value():
    name = "callable-result"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/callable-result/probe.gd")], name, timeout=60)
    if not callable_result_value_passed(output):
        raise RuntimeError(f"Callable result ownership failed; see logs/development/{name}.log")
    print("Callable results: copied Variant returns, reference ownership and expired callable refusal passed")


OWNED_METADATA_TRACE = [
    "OWNED_METADATA_SHARED retained=true survived=true invoked=true released=true owner_drop=true",
    "OWNED_METADATA_RESULT failures=0",
]
OWNED_METADATA_REFUSAL = "OWNED_METADATA_KOTLIN ownerless_refused=true"


def owned_metadata_passed(output, shared=False):
    trace = [line for line in output.splitlines() if line.startswith("OWNED_METADATA_")]
    expected = OWNED_METADATA_TRACE if shared else [OWNED_METADATA_REFUSAL, *OWNED_METADATA_TRACE]
    counters = [line for line in output.splitlines() if line.startswith("[godot-kotlin] script counters:")]
    if not shared and len(counters) != 1:
        return False
    drained = all(all(counter in line for counter in ("cb_borrow_live=0", "cb_held_live=0", "owned_live=0"))
                  for line in counters)
    return (trace == expected and drained and not export_log_errors(output)
            and not re.search(r"Leaked instance|leaked at exit", output))


def verify_owned_metadata():
    name = "owned-metadata"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/owned-metadata/probe.gd")], name, timeout=60)
    if not owned_metadata_passed(output):
        raise RuntimeError(f"Owner-aware metadata failed; see logs/development/{name}.log")
    print("Object metadata: resource and callback owner retention, ownerless refusal and cleanup passed")


STREAM_PACKET_VARIANTS_TRACE = [
    "STREAM_PACKET_VARIANTS_SHARED seeded=true copied=true exact=true stream=true packet=true cleanup=true",
    "STREAM_PACKET_VARIANTS_RESULT failures=0",
]


def stream_packet_variants_passed(output):
    trace = [line for line in output.splitlines() if line.startswith("STREAM_PACKET_VARIANTS_")]
    return (trace == STREAM_PACKET_VARIANTS_TRACE and not export_log_errors(output)
            and not re.search(r"Leaked instance|leaked at exit", output))


def verify_stream_packet_variants():
    name = "stream-packet-variants"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/stream-packet-variants/probe.gd")], name, timeout=60)
    if not stream_packet_variants_passed(output):
        raise RuntimeError(f"Peer Variant round trip failed; see logs/development/{name}.log")
    print("Peer Variants: independent raw streams and packet frames round-trip byte-identically")


FILE_INTEGRAL_KEYS_TRACE = [
    "FILE_INTEGRAL_KEYS_SHARED copied=true scalars=true geometry=true tags=true math=true identical=true cleanup=true",
    "FILE_INTEGRAL_KEYS_RESULT failures=0",
]


def file_integral_keys_passed(output):
    trace = [line for line in output.splitlines() if line.startswith("FILE_INTEGRAL_KEYS_")]
    return (trace == FILE_INTEGRAL_KEYS_TRACE and not export_log_errors(output)
            and not re.search(r"Leaked instance|leaked at exit", output))


def verify_file_integral_keys():
    name = "file-integral-keys"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/file-integral-keys/probe.gd")], name, timeout=60)
    refusal = "FILE_MATH_KEYS_KOTLIN refused=true preserved=true cleaned=true"
    if not file_integral_keys_passed(output) or output.splitlines().count(refusal) != 1:
        raise RuntimeError(f"FileAccess Boolean and math keys failed; see logs/development/{name}.log")
    print("FileAccess dictionaries: Boolean and math keys preserve values and type tags, rejecting collisions atomically")


FILE_NAME_PATH_KEYS_TRACE = [
    "FILE_NAME_PATH_KEYS_SHARED copied=true kinds=true typed=true engine_rules=true compound=true identical=true cleanup=true",
    "FILE_NAME_PATH_KEYS_RESULT failures=0",
]
FILE_NAME_PATH_KEYS_REFUSAL = "FILE_NAME_PATH_KEYS_KOTLIN refused=true kept=true bounded_reads=true cleaned=true"


def file_name_path_keys_passed(output, shared=False):
    trace = [line for line in output.splitlines() if line.startswith("FILE_NAME_PATH_KEYS_")]
    expected = FILE_NAME_PATH_KEYS_TRACE if shared else [FILE_NAME_PATH_KEYS_REFUSAL, *FILE_NAME_PATH_KEYS_TRACE]
    return (trace == expected and not export_log_errors(output)
            and not re.search(r"Leaked instance|leaked at exit", output))


def verify_file_name_path_keys():
    name = "file-name-path-keys"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/file-name-path-keys/probe.gd")], name, timeout=60)
    if not file_name_path_keys_passed(output):
        raise RuntimeError(f"FileAccess name and path dictionary keys failed; see logs/development/{name}.log")
    print("FileAccess dictionaries: name/path identity, type tags, engine collisions and atomic refusal passed")


FILE_DICTIONARY_TYPES_TRACE = [
    "FILE_DICTIONARY_TYPES_SHARED copied=true typed=true empty=true nested=true partial=true identical=true cleanup=true",
    "FILE_DICTIONARY_TYPES_RESULT failures=0",
]


def file_dictionary_types_passed(output):
    trace = [line for line in output.splitlines() if line.startswith("FILE_DICTIONARY_TYPES_")]
    return (trace == FILE_DICTIONARY_TYPES_TRACE and not export_log_errors(output)
            and not re.search(r"Leaked instance|leaked at exit", output))


def verify_file_dictionary_types():
    name = "file-dictionary-types"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/file-dictionary-types/probe.gd")], name, timeout=60)
    if not file_dictionary_types_passed(output):
        raise RuntimeError(f"FileAccess typed dictionary round trip failed; see logs/development/{name}.log")
    print("FileAccess dictionaries: builtin scalar type tags survive nested and empty payloads")


FILE_DICTIONARY_KEYS_TRACE = [
    "FILE_DICTIONARY_KEYS_SHARED copied=true width=true disjoint=true nested=true nil=true float=true arrays=true dictionaries=true containers=true mixed=true identical=true cleanup=true",
    "FILE_DICTIONARY_KEYS_RESULT failures=0",
]
FILE_DICTIONARY_KEYS_REFUSAL = (
    "FILE_DICTIONARY_KEYS_KOTLIN write_refused=true stable=true read_refused=true cleaned=true"
)


def file_dictionary_keys_passed(output, shared=False):
    trace = [line for line in output.splitlines() if line.startswith("FILE_DICTIONARY_KEYS_")]
    expected = FILE_DICTIONARY_KEYS_TRACE if shared else [FILE_DICTIONARY_KEYS_REFUSAL, *FILE_DICTIONARY_KEYS_TRACE]
    return (trace == expected and not export_log_errors(output)
            and not re.search(r"Leaked instance|leaked at exit", output))


def verify_file_dictionary_keys():
    name = "file-dictionary-keys"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/file-dictionary-keys/probe.gd")], name, timeout=60)
    if not file_dictionary_keys_passed(output):
        raise RuntimeError(f"FileAccess integer and float dictionary keys failed; see logs/development/{name}.log")
    print("FileAccess dictionaries: integer and float keys, byte-identical copies and atomic refusal passed")


PACKED_FILE_VARIANTS_TRACE = [
    "PACKED_FILE_VARIANTS_SHARED kinds=true values=true nested=true ordinary=true keyed=true identical=true snapshot=true cleanup=true",
    "PACKED_FILE_VARIANTS_RESULT failures=0",
]


def packed_file_variants_passed(output):
    trace = [line for line in output.splitlines() if line.startswith("PACKED_FILE_VARIANTS_")]
    return (trace == PACKED_FILE_VARIANTS_TRACE and not export_log_errors(output)
            and not re.search(r"Leaked instance|leaked at exit", output))


def verify_packed_file_variants():
    name = "packed-file-variants"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/packed-file-variants/probe.gd")], name, timeout=60)
    refusal = "PACKED_FILE_KEYS_KOTLIN refused=true preserved=true cleaned=true"
    if not packed_file_variants_passed(output) or output.splitlines().count(refusal) != 1:
        raise RuntimeError(f"Packed FileAccess Variant round trip failed; see logs/development/{name}.log")
    print("FileAccess Variants: packed keys, values and nested/empty payloads round-trip byte-identically")


VISUAL_SHADER_HOOKS_TRACE = [
    "VISUAL_SHADER_HOOKS_SHARED options=true default=true selected=true persisted=true removed=true released=true",
    "VISUAL_SHADER_HOOKS_RESULT failures=0",
]


def visual_shader_hooks_passed(output):
    trace = [line for line in output.splitlines() if line.startswith("VISUAL_SHADER_HOOKS_")]
    return (trace == VISUAL_SHADER_HOOKS_TRACE and not export_log_errors(output)
            and not re.search(r"Leaked instance|leaked at exit", output))


def verify_visual_shader_hooks():
    name = "visual-shader-hooks"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/visual-shader-hooks/probe.gd")], name, timeout=60)
    if not visual_shader_hooks_passed(output):
        raise RuntimeError(f"VisualShader option and code hooks failed; see logs/development/{name}.log")
    print("VisualShader hooks: dropdown, global and fragment source, persistence and cleanup passed")


def verify_outline_rows():
    name = "outline-rows"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/outline-rows/probe.gd")], name, timeout=60)
    required = (OUTLINE_ROWS_SHARED_RESULT, PACKED_VECTOR3_MAP_SHARED_RESULT, PACKED_COLOR_MAP_SHARED_RESULT,
                "PACKED_COLOR_MAP_KOTLIN limits=true refused=true overflow_refused=true defaults=true cleared=true",
                "PACKED_VECTOR3_MAP_KOTLIN limits=true refused=true overflow_refused=true defaults=true cleared=true",
                "OUTLINE_ROWS_KOTLIN defaults=true property_detached=true refused=true bounds=true rejected_return=true cleared=true target_freed=true",
                "OUTLINE_ROWS_RESULT failures=0")
    diagnostics = engine_diagnostic_lines(output)
    if (any(marker not in output for marker in required) or len(diagnostics) != 18
            or sum("Cannot convert argument 1 from Array to Array" in line for line in diagnostics) != 5
            or sum("Cannot convert argument 1 from Dictionary to Dictionary" in line for line in diagnostics) != 13
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"packed Vector2 outline boundary failed; see logs/development/{name}.log")
    env = editor_environment()
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "koutlinearrayrows"
    name = "editor-outline-rows"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT),
                      "--max-fps", "60", "--quit-after", "2400"], name, env=env, timeout=95)
    marker = "EDITOR_OUTLINE_ROWS metadata=true edited=true undo_redo=true cleaned=true"
    named_marker = "EDITOR_PACKED_VECTOR3_MAP metadata=true edited=true undo_redo=true cleaned=true"
    palette_marker = "EDITOR_PACKED_COLOR_MAP metadata=true edited=true undo_redo=true cleaned=true"
    if (any(expected not in output for expected in (marker, named_marker, palette_marker, "EDITOR_OUTLINE_ROWS_RESULT failures=0"))
            or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"packed Vector2 outline Inspector failed; see logs/development/{name}.log")
    print("Navigation outlines: typed packed vector rows, atomic refusal, storage, engine consumption and Inspector passed")


PACKED_BYTE_ROWS_SHARED_RESULT = "PACKED_BYTE_ROWS_SHARED exact=true detached=true consumed=true binary=true text=true"
PACKED_BYTE_MAP_SHARED_RESULT = ("PACKED_BYTE_MAP_SHARED exact=true detached=true consumed=true refused_selection=true "
                                 "binary=true text=true")


def verify_packed_byte_rows():
    name = "packed-byte-rows"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/packed-byte-rows/probe.gd")], name, timeout=60)
    required = (PACKED_BYTE_ROWS_SHARED_RESULT, PACKED_BYTE_MAP_SHARED_RESULT,
                "PACKED_BYTE_MAP_KOTLIN defaults=true refused=true bounded=true rejected_return=true cleared=true",
                "PACKED_BYTE_ROWS_KOTLIN defaults=true property_detached=true refused=true bounds=true rejected_return=true cleared=true target_freed=true",
                "PACKED_BYTE_ROWS_RESULT failures=0")
    diagnostics = engine_diagnostic_lines(output)
    if (any(marker not in output for marker in required) or len(diagnostics) != 11
            or sum("Cannot convert argument 1 from Array to Array" in line for line in diagnostics) != 5
            or sum("Cannot convert argument 1 from Dictionary to Dictionary" in line for line in diagnostics) != 6
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"packed GLTF buffer boundary failed, see logs/development/{name}.log")
    env = editor_environment()
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "kpackedbyterows"
    name = "editor-packed-byte-rows"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT),
                      "--max-fps", "60", "--quit-after", "2400"], name, env=env, timeout=95)
    marker = "EDITOR_PACKED_BYTE_ROWS metadata=true edited=true undo_redo=true cleaned=true"
    map_marker = "EDITOR_PACKED_BYTE_MAP metadata=true edited=true undo_redo=true cleaned=true"
    if (marker not in output or map_marker not in output or "EDITOR_PACKED_BYTE_ROWS_RESULT failures=0" not in output
            or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"packed GLTF buffer Inspector failed, see logs/development/{name}.log")
    print("GLTF buffers: typed packed bytes, atomic refusal, storage, engine consumption and Inspector passed")


ULONG_ROWS_SHARED_RESULT = "ULONG_ROWS_SHARED exact=true detached=true unsigned=true text=true binary=true"


def verify_ulong_rows():
    name = "ulong-rows"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/ulong-rows/probe.gd")], name, timeout=60)
    expected = "ULONG_ROWS_KOTLIN exact=true defaults=true persisted=true refused=true refused_return=true cleared=true"
    diagnostics = engine_diagnostic_lines(output)
    conversions = ("Cannot convert argument 1 from Array to Array", "Cannot convert argument 1 from Dictionary to Dictionary")
    if (expected not in output or ULONG_ROWS_SHARED_RESULT not in output or "ULONG_ROWS_RESULT failures=0" not in output
            or len(diagnostics) != 14 or any(not any(phrase in line for phrase in conversions) for line in diagnostics)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Unsigned row boundary failed; see logs/development/{name}.log")
    env = editor_environment()
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "kulongrows"
    name = "editor-ulong-rows"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT),
                      "--max-fps", "60", "--quit-after", "2400"], name, env=env, timeout=95)
    expected = "EDITOR_ULONG_ROWS mounted=true exact=true refused=true undo_redo=true cleared=true persisted=true cleaned=true"
    if (expected not in output or "EDITOR_ULONG_ROWS_RESULT failures=0" not in output
            or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Unsigned row Inspector failed; see logs/development/{name}.log")
    print("ULong rows: signed wire bits, unsigned Inspector editing, atomic refusal and storage passed")


NULLABLE_ULONG_ROWS_SHARED = (
    "NULLABLE_ULONG_ROWS_SHARED defaults=true exact=true detached=true text=true binary=true released=true"
)
NULLABLE_ULONG_ROWS_RESULT = "NULLABLE_ULONG_ROWS_RESULT failures=0"


def verify_nullable_ulong_rows():
    name = "nullable-ulong-rows"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/nullable-ulong-rows/probe.gd")], name, timeout=60)
    expected = ["NULLABLE_ULONG_ROWS_KOTLIN refused=true cleared=true",
                NULLABLE_ULONG_ROWS_SHARED, NULLABLE_ULONG_ROWS_RESULT]
    trace = [line for line in output.splitlines() if line.startswith("NULLABLE_ULONG_ROWS_")]
    diagnostics = engine_diagnostic_lines(output)
    conversions = ("Cannot convert argument 1 from Array to Array", "Cannot convert argument 1 from Dictionary to Dictionary")
    if (trace != expected or len(diagnostics) != 15 or any(not any(text in line for text in conversions) for line in diagnostics)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Nullable unsigned rows failed; see logs/development/{name}.log")

    env = editor_environment()
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "knullableulongrows"
    name = "editor-nullable-ulong-rows"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT),
                      "--max-fps", "60", "--quit-after", "2400"], name, env=env, timeout=95)
    expected = ["EDITOR_NULLABLE_ULONG_ROWS mounted=true exact=true refused=true undo_redo=true persisted=true cleaned=true",
                "EDITOR_NULLABLE_ULONG_ROWS_RESULT failures=0"]
    trace = [line for line in output.splitlines() if line.startswith("EDITOR_NULLABLE_ULONG_ROWS")]
    if trace != expected or export_log_errors(output):
        raise RuntimeError(f"Nullable unsigned row Inspector failed; see logs/development/{name}.log")
    print("Nullable ULong rows: unsigned bits and NIL, atomic refusal, and exact Inspector round trip passed")


ULONG_KEY_ROWS_SHARED_RESULT = ("ULONG_KEY_ROWS_SHARED defaults=true exact=true detached=true lookup=true "
                                "unsigned=true text=true binary=true")


def verify_ulong_key_rows():
    name = "ulong-key-rows"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/ulong-key-rows/probe.gd")], name, timeout=60)
    expected = [ULONG_KEY_ROWS_SHARED_RESULT, "ULONG_KEY_ROWS_KOTLIN defaults=true snapshot=true refused=true cleared=true",
                "ULONG_KEY_ROWS_RELEASE owner=true", "ULONG_KEY_ROWS_RESULT failures=0"]
    trace = [line for line in output.splitlines() if line.startswith("ULONG_KEY_ROWS_")]
    diagnostics = engine_diagnostic_lines(output)
    if (trace != expected or len(diagnostics) != 12
            or any("Cannot convert argument 1 from Dictionary to Dictionary" not in line for line in diagnostics)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Unsigned key row boundary failed; see logs/development/{name}.log")

    env = editor_environment()
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "kulongkeyrows"
    name = "editor-ulong-key-rows"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT),
                      "--max-fps", "60", "--quit-after", "2400"], name, env=env, timeout=95)
    expected = ["EDITOR_ULONG_KEY_ROWS metadata=true edited=true refused=true undo_redo=true cleaned=true",
                "EDITOR_ULONG_KEY_ROWS_RESULT failures=0"]
    trace = [line for line in output.splitlines() if line.startswith("EDITOR_ULONG_KEY_ROWS")]
    if (trace != expected or engine_diagnostic_lines(output)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Unsigned key row Inspector failed; see logs/development/{name}.log")
    print("ULong-key rows: exact unsigned identity, atomic refusal, storage and Inspector editing passed")


INT32_ROWS_SHARED_RESULT = "INT32_ROWS_SHARED exact=true detached=true binary=true text=true unsigned=true"


def verify_int32_rows():
    name = "int32-rows"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/int32-rows/probe.gd")], name, timeout=60)
    expected = "INT32_ROWS_KOTLIN nullable=true defaults=true refused=true bound=true refused_return=true cleared=true"
    refusals = engine_diagnostic_lines(output)
    if (expected not in output or INT32_ROWS_SHARED_RESULT not in output or "INT32_ROWS_RESULT failures=0" not in output
            or "NARROW_INTEGER_ROWS shapes=10 expected=10" not in output
            or "FLAT_INTEGER_KEYS shapes=14 expected=14" not in output
            or "FLAT_INTEGER_PAIRS shapes=105 expected=105" not in output
            or sum("Cannot convert argument 1 from Array to Array" in line for line in refusals) != 58
            or sum("Cannot convert argument 1 from Dictionary to Dictionary" in line for line in refusals) != 86
            or len(refusals) != 144
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Int32 row boundary failed; see logs/development/{name}.log")

    env = editor_environment()
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "kint32arrayrows"
    name = "editor-int32-rows"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT),
                      "--max-fps", "60", "--quit-after", "2400"], name, env=env, timeout=95)
    marker = "EDITOR_INT32_ROWS exact=true refused=true undo_redo=true cleared=true cleaned=true"
    if (marker not in output or "EDITOR_INT32_ROWS_RESULT failures=0" not in output
            or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Int32 row Inspector failed; see logs/development/{name}.log")
    print("Int32 rows: exact limits, atomic refusal, storage, Inspector and cleanup passed")


UNSIGNED_BOOLEAN_ROWS_SHARED_RESULT = (
    "UNSIGNED_BOOLEAN_ROWS_SHARED defaults=true exact=true detached=true lookup=true binary=true text=true"
)


def verify_unsigned_boolean_rows():
    name = "unsigned-boolean-rows"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/unsigned-boolean-rows/probe.gd")], name, timeout=60)
    trace = [line for line in output.splitlines() if line.startswith("UNSIGNED_BOOLEAN_ROWS_")]
    expected = [UNSIGNED_BOOLEAN_ROWS_SHARED_RESULT,
                "UNSIGNED_BOOLEAN_ROWS_KOTLIN nullable=true refused=true cleared=true storage_detached=true",
                "UNSIGNED_BOOLEAN_ROWS_RESULT failures=0"]
    diagnostics = engine_diagnostic_lines(output)
    if (trace != expected
            or len(diagnostics) != 11
            or any("Cannot convert argument 1 from Dictionary to Dictionary" not in line for line in diagnostics)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Unsigned Boolean row boundary failed; see logs/development/{name}.log")

    env = editor_environment()
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "kunsignedbooleanrows"
    name = "editor-unsigned-boolean-rows"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT),
                      "--max-fps", "60", "--quit-after", "2400"], name, env=env, timeout=95)
    trace = [line for line in output.splitlines() if line.startswith("EDITOR_UNSIGNED_BOOLEAN_ROWS")]
    expected = ["EDITOR_UNSIGNED_BOOLEAN_ROWS exact=true refused=true undo_redo=true cleared=true cleaned=true",
                "EDITOR_UNSIGNED_BOOLEAN_ROWS_RESULT failures=0"]
    if (trace != expected or engine_diagnostic_lines(output)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Unsigned Boolean row Inspector failed; see logs/development/{name}.log")
    print("Unsigned Boolean rows: exact keys, strict cells, storage, Inspector and cleanup passed")


UNSIGNED_STRING_ROWS_SHARED_RESULT = (
    "UNSIGNED_STRING_ROWS_SHARED defaults=true exact=true detached=true lookup=true binary=true text=true"
)


def verify_unsigned_string_rows():
    name = "unsigned-string-rows"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/unsigned-string-rows/probe.gd")], name, timeout=60)
    trace = [line for line in output.splitlines() if line.startswith("UNSIGNED_STRING_ROWS_")]
    expected = [UNSIGNED_STRING_ROWS_SHARED_RESULT,
                "UNSIGNED_STRING_ROWS_KOTLIN nullable=true refused=true cleared=true storage_detached=true",
                "UNSIGNED_STRING_ROWS_RESULT failures=0"]
    diagnostics = engine_diagnostic_lines(output)
    if (trace != expected
            or len(diagnostics) != 13
            or any("Cannot convert argument 1 from Dictionary to Dictionary" not in line for line in diagnostics)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Unsigned String row boundary failed; see logs/development/{name}.log")

    env = editor_environment()
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "kunsignedstringrows"
    name = "editor-unsigned-string-rows"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT),
                      "--max-fps", "60", "--quit-after", "2400"], name, env=env, timeout=95)
    trace = [line for line in output.splitlines() if line.startswith("EDITOR_UNSIGNED_STRING_ROWS")]
    expected = ["EDITOR_UNSIGNED_STRING_ROWS exact=true refused=true undo_redo=true cleared=true cleaned=true",
                "EDITOR_UNSIGNED_STRING_ROWS_RESULT failures=0"]
    if (trace != expected or engine_diagnostic_lines(output)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Unsigned String row Inspector failed; see logs/development/{name}.log")
    print("Unsigned String rows: exact keys, strict cells, storage, Inspector and cleanup passed")


UNSIGNED_INTEGRAL_ROWS = ("signed", "bounded")
UNSIGNED_NARROW_ROWS = ("byteRows", "uByteRows", "shortRows", "uShortRows")
UNSIGNED_ENUM_ROWS = ("errorRows", "modifierRows")
KEYED_ULONG_ROWS = ("signedRows", "boundedRows", "errorRows", "modifierRows")
KEYED_ULONG_ROWS_SHARED_RESULT = [
    f"KEYED_ULONG_ROWS_SHARED kind={kind} defaults=true exact=true detached=true lookup=true binary=true text=true"
    for kind in KEYED_ULONG_ROWS
]
UNSIGNED_INTEGRAL_ROWS_SHARED_RESULT = [
    f"UNSIGNED_INTEGRAL_ROWS_SHARED kind={kind} defaults=true exact=true detached=true lookup=true binary=true text=true"
    for kind in UNSIGNED_INTEGRAL_ROWS
]
UNSIGNED_NARROW_ROWS_SHARED_RESULT = [
    f"UNSIGNED_NARROW_ROWS_SHARED kind={kind} defaults=true exact=true detached=true lookup=true binary=true text=true"
    for kind in UNSIGNED_NARROW_ROWS
]

UNSIGNED_ENUM_ROWS_SHARED_RESULT = [
    f"UNSIGNED_ENUM_ROWS_SHARED kind={kind} defaults=true exact=true detached=true lookup=true binary=true text=true"
    for kind in UNSIGNED_ENUM_ROWS
]


def verify_integral_row_contract(name, marker, editor_probe, fields, expected_shared, diagnostics_count):
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity" / name / "probe.gd")], name, timeout=60)
    trace = [line for line in output.splitlines() if line.startswith(marker + "_")]
    expected = []
    for field, shared in zip(fields, expected_shared, strict=True):
        expected.extend((shared, f"{marker}_KOTLIN kind={field} nullable=true refused=true cleared=true storage_detached=true"))
    expected.append(f"{marker}_RESULT failures=0")
    diagnostics = engine_diagnostic_lines(output)
    if (trace != expected or len(diagnostics) != diagnostics_count
            or any("Cannot convert argument 1 from Dictionary to Dictionary" not in line for line in diagnostics)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Integral row boundary failed; see logs/development/{name}.log")

    env = editor_environment()
    env["GODOT_KOTLIN_EDITOR_PROBE"] = editor_probe
    name = f"editor-{name}"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT),
                      "--max-fps", "60", "--quit-after", "2400"], name, env=env, timeout=95)
    trace = [line for line in output.splitlines() if line.startswith("EDITOR_" + marker)]
    expected = [f"EDITOR_{marker} exact=true refused=true undo_redo=true cleared=true cleaned=true",
                f"EDITOR_{marker}_RESULT failures=0"]
    if (trace != expected or engine_diagnostic_lines(output)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Integral row Inspector failed; see logs/development/{name}.log")
    print(f"{marker}: exact keys, cell limits, storage, Inspector and cleanup passed")


def verify_unsigned_row_bounds(kind, fields, expected_shared, diagnostics_count):
    verify_integral_row_contract(f"unsigned-{kind}-rows", f"UNSIGNED_{kind.upper()}_ROWS", f"kunsigned{kind}rows",
                                 fields, expected_shared, diagnostics_count)


def verify_keyed_ulong_rows():
    verify_integral_row_contract("keyed-ulong-rows", "KEYED_ULONG_ROWS", "kkeyedulongrows",
                                 KEYED_ULONG_ROWS, KEYED_ULONG_ROWS_SHARED_RESULT, 52)


def verify_unsigned_integral_rows():
    verify_unsigned_row_bounds("integral", UNSIGNED_INTEGRAL_ROWS, UNSIGNED_INTEGRAL_ROWS_SHARED_RESULT, 26)


def verify_unsigned_narrow_rows():
    verify_unsigned_row_bounds("narrow", UNSIGNED_NARROW_ROWS, UNSIGNED_NARROW_ROWS_SHARED_RESULT, 60)


def verify_unsigned_enum_rows():
    verify_unsigned_row_bounds("enum", UNSIGNED_ENUM_ROWS, UNSIGNED_ENUM_ROWS_SHARED_RESULT, 22)


FLOAT32_ROWS_SHARED_RESULT = "FLOAT32_ROWS_SHARED exact=true typed=true detached=true binary=true text=true rounded=true unsigned=true"


def verify_float32_rows():
    name = "float32-rows"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/float32-rows/probe.gd")], name, timeout=60)
    diagnostics = engine_diagnostic_lines(output)
    expected = ("FLOAT32_ROWS_KOTLIN nullable=true refused=true defaults=true binary=true refused_return=true "
                "cleared=true")
    conversions = ("Cannot convert argument 1 from Array to Array", "Cannot convert argument 1 from Dictionary to Dictionary")
    if (expected not in output or FLOAT32_ROWS_SHARED_RESULT not in output or "FLOAT32_ROWS_RESULT failures=0" not in output
            or len(diagnostics) != 65 or any(not any(phrase in line for phrase in conversions) for line in diagnostics)
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Float32 row boundary failed; see logs/development/{name}.log")

    env = editor_environment()
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "kfloat32rows"
    name = "editor-float32-rows"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT),
                      "--max-fps", "60", "--quit-after", "2400"], name, env=env, timeout=95)
    marker = "EDITOR_FLOAT32_ROWS precise=true signed_zero=true refused=true undo_redo=true cleared=true cleaned=true"
    if (marker not in output or "EDITOR_FLOAT32_ROWS_RESULT failures=0" not in output
            or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Float32 row Inspector failed; see logs/development/{name}.log")
    print("Float32 rows: rounding, finite refusal, storage, Inspector and cleanup passed")


def verify_double_row_arrays():
    name = "double-row-arrays"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/double-rows/probe.gd")], name, timeout=60)
    marker = ("DOUBLE_ROWS exact=true refused=true refused_return=true defaults=true detached=true "
              "persisted=true binary_persisted=true cleared=true cleaned=true")
    diagnostics = engine_diagnostic_lines(output)
    if (marker not in output or len(diagnostics) != 15
            or any("Cannot convert argument 1 from Array to Array" not in line for line in diagnostics)):
        raise RuntimeError(f"Double row array boundary failed; see logs/development/{name}.log")
    env = editor_environment()
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "kdoublearrayrows"
    name = "editor-double-row-arrays"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT),
                      "--max-fps", "60", "--quit-after", "2400"], name, env=env, timeout=95)
    marker = "EDITOR_DOUBLE_ROW_ARRAYS precise=true refused=true signed_zero=true undo_redo=true cleared=true cleaned=true"
    if (marker not in output or "EDITOR_DOUBLE_ROW_ARRAYS_RESULT failures=0" not in output
            or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Double row arrays Inspector failed; see logs/development/{name}.log")
    print("Double row arrays: finite exact cells, atomic refusal, storage, Inspector and cleanup passed")


def verify_double_row_maps():
    name = "double-row-maps"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/double-row-maps/probe.gd")], name, timeout=60)
    marker = ("DOUBLE_ROW_MAPS exact=true rejected=true refused_return=true defaults=true detached=true "
              "persisted=true cleared=true cleaned=true")
    diagnostics = engine_diagnostic_lines(output)
    if (marker not in output or len(diagnostics) != 55
            or any("Cannot convert argument 1 from Dictionary to Dictionary" not in line for line in diagnostics)):
        raise RuntimeError(f"Double row map boundary failed; see logs/development/{name}.log")

    env = editor_environment()
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "kdoublerows"
    name = "editor-double-row-maps"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT),
                      "--max-fps", "60", "--quit-after", "2400"], name, env=env, timeout=95)
    marker = "EDITOR_DOUBLE_ROW_MAPS precision=true refused=true undo_redo=true cleared=true cleaned=true"
    if (marker not in output or "EDITOR_DOUBLE_ROW_MAPS_RESULT failures=0" not in output
            or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"Double row map Inspector failed; see logs/development/{name}.log")
    print("Double row maps: finite exact cells, atomic refusal, storage/revert and Inspector passed")


def verify_narrow_row_keys(mode):
    refusal_count = {"int8": 20, "uint8": 24, "int16": 20, "uint16": 24, "int32": 12, "uint32": 20}[mode]
    marker = mode.upper() + "_ROW_KEYS"
    runtime = f"{mode}-row-keys"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/int32-row-keys/probe.gd"), "--", mode], runtime, timeout=60)
    expected = (f"{marker} exact=true detached=true refused=true reverted=true persisted=true "
                "cleared=true cleaned=true")
    errors = engine_diagnostic_lines(output)
    if (expected not in output or len(errors) != refusal_count
            or any(not re.search(r"Cannot convert argument 1 from (Dictionary|Nil) to Dictionary", line)
                   for line in errors)):
        raise RuntimeError(f"{mode} row key runtime failed; see logs/development/{runtime}.log")

    env = editor_environment()
    env["GODOT_KOTLIN_EDITOR_PROBE"] = f"k{mode}rowkeys"
    editor = f"editor-{mode}-row-keys"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT), "--max-fps", "60",
                      "--quit-after", "2400"], editor, env=env, timeout=95)
    expected = f"EDITOR_{marker} exact=true refused=true undo_redo=true cleared=true cleaned=true"
    if (expected not in output or f"EDITOR_{marker}_RESULT failures=0" not in output
            or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"{mode} row key Inspector failed; see logs/development/{editor}.log")
    print(f"{mode} row keys: exact width, atomic refusal, storage/revert, Inspector undo/redo and cleanup passed")


def verify_integer_row_maps(mode):
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/int32-row-maps/probe.gd"), "--", mode],
                     f"{mode}-row-maps", timeout=60)
    expected = (f"{mode.upper()}_ROWS exact=true detached=true bounds=true refused=true persisted=true "
                "cleared=true cleaned=true")
    diagnostics = engine_diagnostic_lines(output)
    if (expected not in output or len(diagnostics) != 24
            or any("Cannot convert argument 1 from Dictionary to Dictionary" not in line for line in diagnostics)):
        raise RuntimeError(f"{mode} row maps failed; see logs/development/{mode}-row-maps.log")
    print(f"{mode} row maps: exact cells and keys, typed storage, atomic overflow rejection and release passed")


def verify_narrow_row_map_inspector(bits):
    env = editor_environment()
    env["GODOT_KOTLIN_EDITOR_PROBE"] = f"knarrow{bits}rows"
    log = f"editor-int{bits}-row-maps"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT), "--max-fps", "60",
                      "--quit-after", "2400"], log, env=env, timeout=95)
    fields = "exact=true refused=true undo_redo=true cleared=true cleaned=true"
    markers = [f"EDITOR_INT{bits}_ROWS ", f"EDITOR_UINT{bits}_ROWS ", f"EDITOR_{bits}BIT_ROWS_RESULT "]
    expected = [marker + fields for marker in markers[:2]] + [markers[2] + "failures=0"]
    trace = [line for line in output.splitlines() if any(line.startswith(marker) for marker in markers)]
    if trace != expected or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output):
        raise RuntimeError(f"{bits}-bit row Inspector failed; see logs/development/{log}.log")
    print(f"{bits}-bit row Inspector: exact editing, rejection, undo, clear and teardown passed")


ASTAR3D_WORKFLOW = ("ASTAR3D_WORKFLOW stock=true custom=true callbacks=true filtered=true refused=true "
                   "partial=true restored=true detached=true reattached=true cleared=true")


def verify_astar3d():
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/astar3d/probe.gd")], "astar3d-pathfinding", timeout=60)
    expected = [ASTAR3D_WORKFLOW, "ASTAR3D_RELEASE immediate=true", "ASTAR3D_RESULT failures=0"]
    trace = [line for line in output.splitlines() if line.startswith("ASTAR3D_")]
    if trace != expected or engine_diagnostic_lines(output):
        raise RuntimeError("AStar3D pathfinding failed; see logs/development/astar3d-pathfinding.log")
    print("AStar3D: authored costs, filtering, partial paths, detach and reattach passed")


ASTAR2D_WORKFLOW = ("ASTAR2D_WORKFLOW stock=true graph_weighted=true filtered=true filter_restored=true "
                   "grid_weighted=true callbacks=true refused=true restored=true detached=true reattached=true cleared=true")


def verify_astar2d_routes():
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/astar2d-routes/probe.gd")], "astar2d-routes", timeout=60)
    expected = [ASTAR2D_WORKFLOW, "ASTAR2D_RELEASE graph=true grid=true", "ASTAR2D_RESULT failures=0"]
    trace = [line for line in output.splitlines() if line.startswith("ASTAR2D_")]
    if trace != expected or engine_diagnostic_lines(output):
        raise RuntimeError("2D AStar routing failed; see logs/development/astar2d-routes.log")
    print("AStar2D and AStarGrid2D: authored costs, graph filtering, detach and reattach passed")


def verify_export_preset_options():
    from parity import export_preset_options

    name = "editor-export-preset-options"
    with tempfile.TemporaryDirectory(prefix="godot-export-preset-options-") as directory:
        workspace = Path(directory)
        export_preset_options.prepare(workspace, PROJECT)
        output = execute(export_preset_options.command(ENGINE, workspace), name, timeout=60)
    if (not export_preset_options.trace_passed(export_preset_options.trace(output))
            or engine_diagnostic_lines(output)):
        raise RuntimeError(f"Custom export preset options failed; see logs/development/{name}.log")
    print("Custom export preset: defaults, visibility, validation, saved option and PCK passed")


def verify_nested_int64_map_inspector():
    env = editor_environment()
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "knestedint64inspector"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT)],
                     "editor-nested-int64-map", env=env, timeout=95)
    expected = ("EDITOR_NESTED_INT64_MAP defaults=true storage=true mounted=true exact=true detached=true "
                "refused=true undo=true redo=true persisted=true cleared=true cleaned=true")
    if expected not in output or "EDITOR_NESTED_MIXED_GROUPS cases=14" not in output or engine_diagnostic_lines(output):
        raise RuntimeError("Nested Int64 Inspector failed; see logs/development/editor-nested-int64-map.log")
    print("Nested Int64 Inspector: exact editing, undo, serialization and control cleanup passed")


def verify_nested_int64_map_storage():
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/nested-int64-map/storage.gd")], "nested-int64-storage", timeout=60)
    expected = ("NESTED_INT64_STORAGE defaults=true exact=true refused=true detached=true "
                "persisted=true cleared=true cleaned=true")
    if expected not in output or "NESTED_MIXED_STORAGE cases=14" not in output or engine_diagnostic_lines(output):
        raise RuntimeError("Nested Int64 property failed; see logs/development/nested-int64-storage.log")
    print("Nested Int64 storage: native setter validation, persistence and release passed")


def verify_nested_int64_map():
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/nested-int64-map/probe.gd")], "nested-int64-map", timeout=60)
    expected = ("NESTED_INT64_MAP exact=true typed=true detached=true refused=true "
                "return_refused=true recovered=true released=true")
    errors = engine_diagnostic_lines(output)
    invalid_argument = "Cannot convert argument 1 from Dictionary to Dictionary"
    variants = "NESTED_INT64_VARIANTS exact=true typed=true detached=true bounded=true refused=true"
    unsigned = "NESTED_ULONG_MAP exact=true unsigned_order=true detached=true binding_shape=true refused=true"
    indexed = "NESTED_INTEGRAL_ULONG_MAP exact=true unsigned_order=true detached=true binding_shape=true refused=true"
    mixed = "NESTED_MIXED_GROUPS cases=14 exact=true shape=true detached=true refused=true"
    if (mixed not in output or expected not in output or variants not in output or unsigned not in output or indexed not in output
            or len(errors) != 34 or any(invalid_argument not in error for error in errors)):
        raise RuntimeError("Nested Int64 method boundary failed; see logs/development/nested-int64-map.log")
    print("Nested Int64 map: typed arguments, detached output, rejection and cleanup passed")


GLTF_ANIMATION_POINTER_WORKFLOW = ("GLTF_ANIMATION_POINTER_WORKFLOW exported=true imported=true sampled=true "
                                   "refused=true core=true unregistered=true released=true")
GLTF_ANIMATION_POINTER_WARNING = re.compile(
    r"WARNING: glTF: Animation contained JSON pointer '/nodes/[0-9]+/extras/vertical_offset' "
    r"which could not be resolved\. This property will not be animated\.")


def gltf_animation_pointer_warnings(output):
    return diagnostic_spans(output, WARNING_MARKER)


def valid_gltf_animation_pointer_warnings(warnings):
    return len(warnings) == 2 and all(GLTF_ANIMATION_POINTER_WARNING.fullmatch(warning) for warning in warnings)


def verify_gltf_animation_pointer():
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/gltf-animation-pointer/probe.gd")],
                     "gltf-animation-pointer", timeout=60)
    trace = [line for line in output.splitlines() if line.startswith("GLTF_ANIMATION_POINTER_")]
    expected = ["GLTF_ANIMATION_POINTER_TYPED untyped_refused=true", GLTF_ANIMATION_POINTER_WORKFLOW,
                "GLTF_ANIMATION_POINTER_RESULT failures=0"]
    errors = engine_diagnostic_lines(output)
    if (trace != expected or len(errors) != 1 or "Cannot convert argument 3 from Array to Array" not in errors[0]
            or not valid_gltf_animation_pointer_warnings(gltf_animation_pointer_warnings(output))
            or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError("glTF animation pointer failed; see logs/development/gltf-animation-pointer.log")
    print("glTF animation pointer: custom animation tracks, refusal, stock behavior and lifetime passed")


GAME_CONTROL_TOOLTIP_TRANSLATION = (
    "GAME_CONTROL_TOOLTIP_TRANSLATION displayed=true local_point=true stock_only=true disposed=true"
)
GAME_CONTROL_TOOLTIP_WORKFLOW = (
    "GAME_CONTROL_TOOLTIP_WORKFLOW authored=true fallback=true refused=true cancelled=true callbacks=true released=true"
)
GAME_CONTROL_TOOLTIP_RESULT = "GAME_CONTROL_TOOLTIP_RESULT failures=0"


def verify_game_control_tooltip():
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/game-control-tooltip/probe.gd")],
                     "game-control-tooltip", timeout=30)
    trace = [line for line in output.splitlines() if line.startswith("GAME_CONTROL_TOOLTIP_")]
    if (trace != [GAME_CONTROL_TOOLTIP_TRANSLATION, GAME_CONTROL_TOOLTIP_WORKFLOW, GAME_CONTROL_TOOLTIP_RESULT]
            or export_log_errors(output)):
        raise RuntimeError("Game Control tooltip failed; see logs/development/game-control-tooltip.log")
    print("Game Control tooltip: real viewport scheduling, localization, custom body, fallback, cancellation and cleanup passed")


GLTF_NODE_INJECTION_WORKFLOW = (
    "GLTF_NODE_INJECTION_WORKFLOW injected=true mapped=true detached=true persisted=true "
    "refused=true disabled=true repeated=true released=true"
)
GLTF_NODE_INJECTION_RESULT = "GLTF_NODE_INJECTION_RESULT failures=0"


def verify_gltf_node_injection():
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/gltf-node-injection/probe.gd")],
                     "gltf-node-injection", timeout=30)
    trace = [line for line in output.splitlines() if line.startswith("GLTF_NODE_INJECTION_")]
    if trace != [GLTF_NODE_INJECTION_WORKFLOW, GLTF_NODE_INJECTION_RESULT] or export_log_errors(output):
        raise RuntimeError("GLTF node injection failed; see logs/development/gltf-node-injection.log")
    print("GLTF node injection: stock scene mapping, placement, persistence, unregister and release passed")


GLTF_EXPORT_CONVERSION_TRACE = [
    "GLTF_EXPORT_CONVERSION_CALLBACK " + phase for phase in ("converted", "post", "serialize") * 2
] + [
    "GLTF_EXPORT_CONVERSION_SHARED buffer=true stock=true file=true released=true",
    "GLTF_EXPORT_CONVERSION_RESULT failures=0",
]


def gltf_export_conversion_passed(output):
    trace = [line for line in output.splitlines() if line.startswith("GLTF_EXPORT_CONVERSION_")]
    return (trace == GLTF_EXPORT_CONVERSION_TRACE and not export_log_errors(output)
            and not re.search(r"Leaked instance|leaked at exit", output))


def verify_gltf_export_conversion():
    name = "gltf-export-conversion"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/gltf-export-conversion/probe.gd")], name, timeout=60)
    if not gltf_export_conversion_passed(output):
        raise RuntimeError(f"glTF export conversion failed; see logs/development/{name}.log")
    print("glTF export conversion: ordered node edits, GLB file and buffer, unregister and cleanup passed")


GLTF_IMPORT_POLICY_TRACE = [
    "GLTF_IMPORT_POLICY_CALLBACK " + decision for decision in ("allow", "allow", "reject", "reject", "allow")
] + [
    "GLTF_IMPORT_POLICY_SHARED buffer=true file=true veto=true stock=true repeated=true released=true",
    "GLTF_IMPORT_POLICY_RESULT failures=0",
]


def gltf_import_policy_passed(output):
    trace = [line for line in output.splitlines() if line.startswith("GLTF_IMPORT_POLICY_")]
    diagnostics = export_log_errors(output)
    return (trace == GLTF_IMPORT_POLICY_TRACE and len(diagnostics) == 2
            and all('Condition "err != OK" is true. Returning: err' in line for line in diagnostics)
            and not re.search(r"Leaked instance|leaked at exit", output))


def verify_gltf_import_policy():
    name = "gltf-import-policy"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/gltf-import-policy/probe.gd")], name, timeout=60)
    if not gltf_import_policy_passed(output):
        raise RuntimeError(f"glTF import policy failed; see logs/development/{name}.log")
    print("glTF import policy: parsed-node edits, file and buffer veto, unregister and cleanup passed")


GLTF_SCENE_NODE_WORKFLOW = (
    "GLTF_SCENE_NODE_WORKFLOW authored=true persisted=true disabled=true repeated=true released=true"
)
GLTF_SCENE_NODE_RESULT = "GLTF_SCENE_NODE_RESULT failures=0"


def verify_gltf_scene_node():
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/gltf-scene-node/probe.gd")],
                     "gltf-scene-node", timeout=30)
    trace = [line for line in output.splitlines() if line.startswith("GLTF_SCENE_NODE_")]
    if trace != [GLTF_SCENE_NODE_WORKFLOW, GLTF_SCENE_NODE_RESULT] or export_log_errors(output):
        raise RuntimeError("GLTF scene-node workflow failed; see logs/development/gltf-scene-node.log")
    print("GLTF scene nodes: authored root and child, stock fallback, PackedScene, unregister and cleanup passed")


GLTF_IMAGE_EXPORT_WORKFLOW = ("GLTF_IMAGE_EXPORT_WORKFLOW embedded=true external=true fallback=true "
                             "unregistered=true released=true")
# GLTFDocument duplicates registered script extensions for each document. The callbacks report on the actual instances.
GLTF_IMAGE_EXPORT_CALLBACKS = ["GLTF_IMAGE_EXPORT_CALLBACK " + kind
                               for kind in ("embedded", "texture", "external", "texture") * 2]
GLTF_IMAGE_EXPORT_REFUSAL = "GLTF_IMAGE_EXPORT_REFUSAL mime=true texture=true"
GLTF_IMAGE_EXPORT_RESULT = "GLTF_IMAGE_EXPORT_RESULT failures=0"


def verify_gltf_image_export():
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/gltf-image-export/probe.gd")],
                     "gltf-image-export", timeout=60)
    trace = [line for line in output.splitlines() if line.startswith("GLTF_IMAGE_EXPORT_")]
    expected = [*GLTF_IMAGE_EXPORT_CALLBACKS, GLTF_IMAGE_EXPORT_REFUSAL, GLTF_IMAGE_EXPORT_WORKFLOW, GLTF_IMAGE_EXPORT_RESULT]
    if trace != expected or export_log_errors(output):
        raise RuntimeError("glTF image export failed; see logs/development/gltf-image-export.log")
    print("glTF image export: embedded and external pixels, fallback, atomic rejection and release passed")


def verify_gltf_image_decoder():
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/gltf-image-decoder/probe.gd")], "gltf-image-decoder", timeout=60)
    expected = ("GLTF_IMAGE_DECODER exact=true wrong_signature=true wrong_mime=true "
                "unregistered=true released=true")
    pixels = "GLTF_CODEC pixels=255,4,5,255,0,19,250,127"
    events = [line for line in output.splitlines() if line.startswith("GLTF_CODEC ")]
    if (expected not in output or events != [pixels, "GLTF_CODEC extension=.ktpx"] * 2
            or engine_diagnostic_lines(output)):
        raise RuntimeError("glTF image decoder failed; see logs/development/gltf-image-decoder.log")
    print("glTF image decoder: bytes, file type callback, built-in fallback and cleanup passed")


GLTF_DOCUMENT_EXTRAS_SHARED_RESULT = (
    "GLTF_DOCUMENT_EXTRAS_SHARED committed=true cancelled=true invalid=true oversized=true shape=true absent=true "
    "stable=true late=true unregistered=true released=true"
)


def verify_gltf_document_extras():
    name = "gltf-document-extras"
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/gltf-document-extras/probe.gd")], name, timeout=60)
    if (GLTF_DOCUMENT_EXTRAS_SHARED_RESULT not in output or "GLTF_DOCUMENT_EXTRAS_RESULT failures=0" not in output
            or engine_diagnostic_lines(output) or re.search(r"Leaked instance|leaked at exit", output)):
        raise RuntimeError(f"glTF document extras failed; see logs/development/{name}.log")
    print("glTF document extras: staged GLB metadata, refusal and release passed")


def verify_gltf_node_export():
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/gltf-export-node/probe.gd")], "gltf-node-export", timeout=90)
    expected = ("GLTF_NODE_EXPORT committed=true cancelled=true invalid_refused=true oversized_refused=true "
                "gated=true unregistered=true released=true")
    errors = engine_diagnostic_lines(output)
    # The engine reports each deliberate non-OK _export_node result and continues the GLB export.
    expected_error = 'Condition "err != OK" is true. Continuing.'
    ownership = re.search(r"script counters: .*?instance_create=(\d+) .*?instance_free=(\d+)"
                          r".*?instances_alive=0 .*?container_fail=4\b", output)
    if (expected not in output or len(errors) != 6 or any(expected_error not in error for error in errors)
            or ownership is None or ownership[1] != ownership[2]):
        raise RuntimeError("glTF node export failed; see logs/development/gltf-node-export.log")
    print("glTF node export: staged extras, refusal and extension cleanup passed")


def verify_texture_volume():
    output = execute([str(ENGINE), "--headless", "--path", str(PROJECT),
                      "--script", str(ROOT / "parity/texture-volume/probe.gd")], "texture-volume", timeout=90)
    expected = "TEXTURE_VOLUME volume=true layered=true refused=true detached=true released=true"
    if expected not in output or engine_diagnostic_lines(output):
        raise RuntimeError("Texture3D and TextureLayered acceptance failed; see logs/development/texture-volume.log")
    print("Texture3D and TextureLayered: typed pixel readback, invalid layer refusal and image ownership passed")


def verify_editor_build_profile():
    # The engine writes a project-specific used-class cache. Keep it and the imports out of the shared test project.
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-build-profile-") as directory:
        project = Path(directory)
        addon = project / "addons/profile-probe"
        addon.mkdir(parents=True)
        shutil.copytree(PROJECT / "addons/godot-kotlin", project / "addons/godot-kotlin")
        shutil.copyfile(PROJECT / "addons/kotlin-editor-probe/build_profile.gd", addon / "probe.gd")
        (addon / "plugin.cfg").write_text('[plugin]\nname="Kotlin Build Profile Probe"\n'
                                         'description=""\nauthor=""\nversion="1"\nscript="probe.gd"\n')
        (project / "project.godot").write_text(
            'config_version=5\n[application]\nconfig/name="Godot Kotlin"\n'
            '[editor_plugins]\nenabled=PackedStringArray("res://addons/profile-probe/plugin.cfg")\n'
            '[rendering]\nrenderer/rendering_method="gl_compatibility"\n'
        )
        shutil.copyfile(PROJECT / "icon.svg", project / "icon.svg")
        (project / ".godot").mkdir()
        (project / ".godot/extension_list.cfg").write_text("res://addons/godot-kotlin/godot_kotlin.gdextension\n")
        (project / "scripts").mkdir()
        for script in ("kotlin_resource_loader.kt", "kotlin_import_plugin.kt"):
            shutil.copyfile(PROJECT / "scripts" / script, project / "scripts" / script)
        output = execute([str(ENGINE), "--headless", "--editor", "--path", str(project), "--language", "en"],
                         "editor-build-profile", env=editor_environment(), timeout=100)
        expected = ('PROFILE_PROBE imported=true classes=["Curve", "Gradient"] '
                    'dependencies=["res://profile_dependency.tres"] released=true')
        if expected not in output or engine_diagnostic_lines(output):
            raise RuntimeError("Editor Build Profile acceptance failed; see logs/development/editor-build-profile.log")
    print("Editor Build Profile: detected resource classes and importer build dependencies, then released both callbacks")


def verify_editor():
    env = os.environ.copy()
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "1"
    env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
    # The mounted Inspector matrix is frame-driven. Under load it reached the success
    # marker at the old 120-second boundary before Godot could finish shutting down.
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT),
                      "--quit-after", "600", "res://scene/preview.tscn"], "editor-placeholder", env=env, timeout=240)
    if ("EDITOR_PLACEHOLDER_RESULT failures=0" not in output or
            "[godot-kotlin] unregister_script_language returned 0" not in output or
            re.search(r"(?:SCRIPT )?ERROR:|Leaked instance|leaked at exit|EDITOR_PLACEHOLDER_FAIL", output)):
        raise RuntimeError("Editor placeholder acceptance failed; see logs/development/editor-placeholder.log")
    print("Editor placeholders: passed")
    # P1-9: `@Tool`. The same editor, a scene whose only script is a tool script: a real instance, its lifecycle run
    # once, and — the "closing cleanup" half — the binding's own exit ledger shows that instance created and freed,
    # with no leak line from the engine.
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "tool"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT),
                      "--quit-after", "600", "res://scene/tool_preview.tscn"], "editor-tool", env=env, timeout=120)
    if "EDITOR_TOOL_RESULT failures=0" not in output or re.search(r"(?:SCRIPT )?ERROR:|Leaked instance|leaked at exit|EDITOR_PLACEHOLDER_FAIL", output):
        raise RuntimeError("Editor tool-script acceptance failed; see logs/development/editor-tool.log")
    exit_ledger = re.findall(r"script counters: .*?instance_create=(\d+) .*?instance_free=(\d+) .*?instances_alive=(\d+)", output)
    if not exit_ledger or exit_ledger[-1] != ("1", "1", "0"):
        raise RuntimeError(f"Editor tool-script exit ledger is {exit_ledger[-1] if exit_ledger else None}, expected one "
                           f"instance created, one freed, none alive; see logs/development/editor-tool.log")
    print("Editor tool script: passed")
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "kresourceuid"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT),
                      "--max-fps", "60", "--quit-after", "1800", "res://scene/preview.tscn"],
                     "editor-resource-uid", env=env, timeout=120)
    if "EDITOR_RESOURCE_UID_RESULT failures=0" not in output or engine_diagnostic_lines(output):
        raise RuntimeError("Editor resource UID acceptance failed; see logs/development/editor-resource-uid.log")
    print("Editor resource UID: passed")
    env["GODOT_KOTLIN_EDITOR_PROBE"] = "kgeneratedboolrows"
    output = execute([str(ENGINE), "--headless", "--editor", "--path", str(PROJECT), "--max-fps", "60"],
                     "editor-generated-boolean-rows", env=env, timeout=120)
    if "EDITOR_GENERATED_BOOLEAN_ROWS_RESULT failures=0" not in output or engine_diagnostic_lines(output):
        raise RuntimeError("Editor Boolean row-map acceptance failed; see logs/development/editor-generated-boolean-rows.log")
    print("Editor generated Boolean rows: passed")
    verify_editor_build_profile()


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
# The engine looks for GODOT_VERSION_FULL_CONFIG as the directory name: on beta2 the first install to the
# longer "4.8.beta2.official" was not found; beta3's shipped version.txt reads "4.8.beta3" (setup.json).
TEMPLATE_DIR = Path.home() / "Library/Application Support/Godot/export_templates/4.8.beta3"
CLEANUP_CELLS = ("instances_alive", "script_refs_held", "pending_release", "owned_live",
                 "conn_live", "conn_handout_live", "cb_held_live")

# The scenes that need nothing but an engine process: each is its own run, terminates itself, and
# closes with the seven-cell cleanup ledger that `probe_result.finish` writes to `user://`. Used by
# both second targets — the iOS simulator and the exported macOS app — so a scene cannot be accepted
# on one and silently missing on the other. The `phase1*` regressions are absent because they drive
# the editor-side loader.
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
    "extension_virtuals_probe": "EXTENSION_RESULT failures=0",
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
    # B3's export surface is a build-time claim (the generated accessors, the ownership rewrites and the seed
    # literal are all compiled into the same dylib on every target), so it belongs in the products too. It joined
    # this table only after `_finish` started calling `probe_result.finish`: before that it quit on its own and the
    # seven-cell ledger was never read, which is why the comment above used to name it as absent.
    "export_probe": "EXPORT_RESULT failures=0",
    # B7b's debugger answers are a runtime claim about the language object, and the language object is the same
    # generated dylib in a product as it is in the editor, so the frames, the locals, the members and the engine's
    # own error-path consumption all belong here too. One assertion cannot travel: case B re-derives the frame's
    # line from the `.kt` text and an export packs none, so the driver prints `DEBUGGER_SOURCE` to say which half it
    # ran and `validate_scene_output` re-derives the line from the build input on the host instead — which is a
    # *stronger* channel in one way, since it compares the compiled-in table against the source on disk now.
    "debugger_probe": "DEBUGGER_RESULT failures=0",
    # P2-1: the math structs on every boundary channel.
    "math_probe": "MATH_RESULT failures=0",
    # P2-11: a game path — physics step, trigger signal, wall collision — on every target.
    "game_probe": "GAME_RESULT failures=0",
    # P2-16: a whole-scene change requested from Kotlin, reported by the scene that replaced the caller.
    "scene_change_probe": "SCENE_CHANGE_RESULT failures=0",
    # P3-2a: scripts on CharacterBody2D / Control / Node3D bases and a Kotlin custom Resource saved as `.tres`.
    "base_probe": "BASE_RESULT failures=0",
    # P5-6 (matrix 6.7): a Kotlin signal emitted from a worker thread is queued and delivered on the main thread.
    "thread_signal_probe": "THREAD_SIGNAL_RESULT failures=0",
    # P5-116 (matrix 4.6): a running game cannot reload the extension in place — the engine refuses, in the source
    # project's game run and in both products alike, and the loaded library keeps answering.
    "reload_limit_probe": "RELOAD_LIMIT_RESULT failures=0",
    # P5-129 (matrix 1.15): `_integrate_forces` called by the physics server, `_input_event` by physics picking.
    "physics_virtuals_probe": "PHYSICS_VIRTUALS_RESULT failures=0",
    # P5-306 (matrix 1.15): ResourceFormatLoader/ResourceFormatSaver/Translation virtuals through their public engine
    # callers (ResourceLoader.load/exists/…, ResourceSaver.save/set_uid, TranslationServer.translate/Object.tr).
    "resource_virtuals_probe": "RESOURCE_VIRTUALS_RESULT failures=0",
    "mixer_post_process_probe": "MIXER_POST_PROCESS_RESULT failures=0",
    "window_minimum_probe": "WINDOW_MINIMUM_RESULT failures=0",
    "nullable_ulong_probe": "NULLABLE_ULONG_RESULT failures=0",
    # P5-344 (matrix 1.15): the custom Mesh/Texture2D virtuals no probe had answered — `_get_aabb`,
    # `_surface_get_array_len`/`_array_index_len`/`_format`/`_primitive_type`/`_arrays`, `_surface_set_material`/
    # `_surface_get_material`, `_get_blend_shape_name` and `_draw_rect_region` — each driven by an engine caller of its
    # own (Mesh.get_aabb/get_faces/generate_triangle_mesh/create_trimesh_shape/surface_*, MeshInstance3D.get_aabb/
    # find_blend_shape_by_name, ImporterMesh.from_mesh, CanvasItem.draw_texture_rect_region and TextureRect's
    # STRETCH_KEEP_ASPECT_COVERED branch) and read on both channels.
    "mesh_texture_virtuals_probe": "MESH_TEXTURE_VIRTUALS_RESULT failures=0",
    # P5-345 (matrix 1.15): the nine GUI callback virtuals the dump lists on TextEdit and SyntaxHighlighter —
    # `_handle_unicode_input`, which binds no public spelling and so is reached only through `gui_input` and
    # `unhandled_key_input`, `_backspace`/`_cut`/`_copy`/`_paste`/`_paste_primary_clipboard` behind their
    # virtual-first public actions, and `_clear_highlighting_cache`/`_update_cache`/
    # `_get_line_syntax_highlighting` behind the SyntaxHighlighter cache and detach guards. Each is driven twice,
    # answered and renamed, and read on both channels.
    "gui_callback_virtuals_probe": "GUI_CALLBACK_VIRTUALS_RESULT failures=0",
    # P5-346b (matrix 1.15): the three CodeEdit completion virtuals — `_request_code_completion`, whose answer makes
    # `request_code_completion` return before `code_completion_requested` is emitted (code_edit.cpp:2482-2484 vs :2510),
    # `_filter_code_completion_candidates`, the one script virtual whose seven-key Dictionary record crosses the boundary
    # in both directions (the argument built at :3882-3892, read back at :3909-3915, empty answer cancelling at
    # :3900-3902), and `_confirm_code_completion`, asked only past the editable/active guard at :2600-2602. Answered,
    # renamed, fallback-filtered, cross-channel, plus the ledger refusal of an object-valued `default_value`.
    "code_completion_virtuals_probe": "CODE_COMPLETION_RESULT failures=0",
    # P5-347a (matrix 1.5): the four AnimationNode parameter virtuals, read back through the AnimationTree hub that asks
    # them. `_get_parameter_list` (:46, elements through `PropertyInfo::from_dict`) with the engine's own three timing
    # records appended whatever the script answered (:54-56); `_get_parameter_default_value` (:67) asked about four names
    # and not about `observer`/the trio (:61-66); `_is_parameter_read_only` (:73) asked about all eight, with only a
    # `true` answer taking over and the write guard additionally requiring `is_inside_tree()` (:1072-1074), so the same
    # six writes are refused inside the tree and accepted outside it; `_has_filter` (:406-410) hiding `filter_enabled`
    # and `filters` through `_validate_property` (:449-453). Answered, unbound, cross-channel, and the four writer
    # refusals read out of the ledger — with modes 2-4 shown reaching the engine on the GDScript channel instead.
    "animation_node_virtuals_probe": "ANIMATION_NODE_VIRTUALS_RESULT failures=0",
    # P5-347b (matrix 1.5): the fifth AnimationNode virtual, `_get_child_nodes` (h:192, bound cpp:578), whose answer the
    # hub walks instead of reading. `AnimationNode::get_child_nodes` (cpp:96-105) copies a Dictionary of
    # name -> node pairs, in iteration order (:99-103), into the recursion queue, so the table the script returns *is* the
    # walk that builds `parameters/custom/`: a refused call leaves it empty and silently turns the node into a leaf; a
    # non-string key becomes an empty name through `Variant::operator StringName()` (variant.cpp:1571-1579); a
    # non-node value becomes a silent null through `Ref<T>::operator=(Variant)` (ref_counted.h:156-164). Naming rules
    # 2-4 are the engine's own: a duplicate name rewrites `child_path` twice (cpp:866-867), an empty name makes the
    # first sweep skip it (:861) while the instance loop still recurses and clobbers the parent's `instance_map` entry
    # (:824) — which is where `list = 2 x reach` stops holding, because the second ask (:903) then lands on the child.
    # Plus the two order cells: swapping the table re-orders the directories, and `rename_node` re-keys in place
    # (:779-794) and rebuilds eagerly inside the signal (:797-798) before `_tree_changed` (:760-767) defers a third.
    "animation_node_children_probe": "ANIMATION_NODE_CHILDREN_RESULT failures=0",
    # P5-349 (matrix 1.5): `SkeletonModifier3D`'s four virtuals, read back through the only product caller they have in
    # this tree — `Skeleton3D`'s own pass (`skeleton_3d.cpp:1239-1277` → :1257/:1271 →
    # `skeleton_modifier_3d.cpp:126-132` → :134-143). Group 1 is the delta: `advance` adds into `update_delta` (:475)
    # and only `_process_modifiers` zeroes it (:1275-1276), including when the modifier is inactive, so two advances are
    # one ask carrying the sum, the next ask carries only its own, and a delta spent while inactive is gone; plus the
    # one-notify-per-frame cap (:1020-1022) and the two signals the pass leaves behind. Group 2 is the parent the
    # modifier stands on: `_skeleton_changed`/`_validate_bone_names` part company at cpp:67-72 (a move out from under a
    # skeleton answers the pair with `(id, null)` and asks no validate), `_find_modifiers` walks direct children only
    # (:1229-1233), and the child order is the ask order, read out of two modifiers seeing each other's writes.
    # Group 3 is `BonePoseBackup` (skeleton_3d.h:147-167, restored at :455-458): a modifier's write does not survive
    # its own frame, so `poses=` reports the two operands of the `influence` interpolation and the blend result itself
    # is a documented boundary (it goes to the RenderingServer at :440-452 and is readable from no channel). Group 4 is
    # `modifier_callback_mode_process` (:480-501, :463-468), which is the only group that cannot pin a number. Group 5
    # and 6 are the two refusals of one virtual: the `#ifndef DISABLE_DEPRECATED` fall-through at :138-139 answers
    # under the deprecated name and is live in every ordinary build, and a wrong arity is refused by a different
    # counter with no miss line (`KotlinScript.kt:1907-1912` vs :1914-1918) while the engine emits
    # `modification_processed` either way (cpp:131) — the ledger is the only thing that tells them apart.
    "skeleton_modifier_probe": "SKELETON_MODIFIER_RESULT failures=0",
    "boolean_choice_probe": "BOOLEAN_CHOICE_RESULT failures=0",
    "animation_node_walk_probe": "ANIMATION_NODE_WALK_RESULT failures=0",
    "logger_virtuals_probe": "LOGGER_VIRTUALS_RESULT failures=0",
    "video_stream_virtuals_probe": "VIDEO_STREAM_VIRTUALS_RESULT failures=0",
    "audio_stream_virtuals_probe": "AUDIO_STREAM_VIRTUALS_RESULT failures=0",
    "lifecycle_probe": "LIFECYCLE_RESULT failures=0",
    # P5-18 (matrix 3.4): the eight container export spellings no scene had run before.
    "container_export_probe": "CONTAINER_EXPORT_RESULT failures=0",
    # P5-307 (matrix 3.4): the null-slot parity cell, also run against the official C# reference by
    # parity/csharp_reference.py. The nullable list keeps the empty slot, the non-null list refuses it (a silent
    # prop_set_fail before the assignment); metadata, replacement/read-back and ownership are shared assertions.
    "null_slot_probe": "NULL_SLOT_RESULT failures=0",
    # P5-313 (matrix 3.2 + 3.5): the scalar-export parity cell, also run against the official C# reference by
    # parity/csharp_reference.py. Scalar metadata, defaults/revert, set/get round-trip and the range/enum hints are
    # shared assertions; the enum hint spelling, class_name, CLASS_IS_ENUM usage and the Int out-of-range write are
    # recorded language differences.
    "export_scalar_probe": "EXPORT_SCALAR_RESULT failures=0",
    # P5-314 (matrix 3.3): the object/resource-export parity cell, also run against the official C# reference by
    # parity/csharp_reference.py. Declaration metadata (type OBJECT, hint RESOURCE_TYPE/NODE_TYPE, hint_string =
    # class_name, usage), the set/get round-trip and null clearing are shared assertions; the wrong-class write and
    # the RefCounted reference lease are recorded language differences.
    "export_object_probe": "EXPORT_OBJECT_RESULT failures=0",
    # P5-315 (matrix 2.5 + 2.6): the method-metadata parity cell, also run against the official C# reference by
    # parity/csharp_reference.py. Overload windows [0,1,2] and count dispatch, the INT argument type, the name-keyed
    # arity answering one published width, a default-free control and a full defaulted call are shared assertions;
    # the published defaults, the omitted-argument substitution and the vararg shape are recorded language differences.
    "method_meta_probe": "METHOD_META_RESULT failures=0",
    # P5-316 (matrix 1.13 + 6.3): the signal & Callable parity cell, shared with the official C# reference run. The
    # three published signal names with their argument counts/types, a connect/emit/disconnect round trip, a Callable
    # is_valid + call and the freed-host refusal are shared assertions; the argument names, flags and usage are data.
    "signal_meta_probe": "SIGNAL_META_RESULT failures=0",
    # P5-317 (matrix 2.14): the property-form handle parity cell, shared with the official C# reference run. A method
    # name read as an attribute yields a valid Callable whose arity comes from the method list (0 and 2) and calls
    # through; a signal name yields a Signal; a declared @Export property still reads its value. The twin anchors data.
    "member_meta_probe": "MEMBER_META_RESULT failures=0",
    # P5-318 (matrix 1.10): the container-API parity cell, shared with the official C# reference run. A List<Long>/
    # List<String> parameter and a List<Long>/Map<String,Long> return publish ARRAY(28)/DICTIONARY(27) with hint=NONE/
    # empty hint_string and no vararg flag, and the element values round-trip (sum/scale/total/tally, empty included);
    # the name-keyed Callable answers the published arity. The usage bits and the GDScript twin's shape are data.
    "container_meta_probe": "CONTAINER_META_RESULT failures=0",
    # P5-319 (matrix 1.12): the enum parity cell, shared with the official C# reference run. A script `enum class`
    # parameter and return publish INT(2) with hint=NONE/empty hint_string and no vararg flag, and the in-range ordinal
    # round-trips (rank reads it, next advances wrapping at the end); the name-keyed Callable answers the published
    # arity. The usage bits (Kotlin CLASS_IS_ENUM vs C# Default), class_name and the GDScript twin's shape are data.
    "enum_meta_probe": "ENUM_META_RESULT failures=0",
    # P5-320 (matrix 1.4): the builtin-math-struct parity cell, shared with the official C# reference run. Each struct
    # (Vector2/Vector2i/Rect2/Color/Transform2D/Transform3D/Vector3) publishes its own Variant type code with
    # hint=NONE/empty hint_string and no vararg flag, and the float32-exact value round-trips; the transform cells use
    # a non-symmetric basis so a transposed apply answers a different vector. The name-keyed Callable answers the
    # published arity. The usage bits, class_name and the GDScript twin's shape are data.
    "math_meta_probe": "MATH_META_RESULT failures=0",
    # P5-321 (matrix 6.11): the bind/connect-flag parity cell, shared with the official C# reference run. A fully bound
    # Callable answers the remaining arity and the bound count and calls through; a bound signal handler receives the
    # caller's argument first and the tail after it; the four connect flags read back bit for bit; ONE_SHOT fires once;
    # DEFERRED and call_deferred deliver a frame later; a freed receiver invalidates the callable and drops the
    # connection; a CONNECT_PERSIST connection survives pack/save/free/load/instantiate with its bind tail.
    "bind_meta_probe": "BIND_META_RESULT failures=0",
    # P5-322 (matrix 2.9): the property-accessor parity cell, shared with the official C# reference run. The
    # construction seed does not run the author's setter (writes=0 at mount), an engine write runs the clamping and
    # the normalising setter, an engine read runs the transforming getter twice, a getter deriving from another
    # property re-evaluates, the accessor-backed exports keep hint NONE/empty hint_string/empty class_name and the
    # GDScript twin's usage, and a read-only computed property reads through the engine. Revert, the property-list
    # membership/category label and the read-only export's usage bits are data: C# generates no revert override
    # (csharp_script.cpp:1658-1705 only _callp an author override, and Object::property_can_revert never falls back to
    # the script default-value table), and in this TOOLS editor both C# list entries walk only exported_members_cache
    # (csharp_script.cpp:2953-2961 / :1587-1590) even though the generator builds a row for every compatible member
    # (:2226) — so `doubled`, which C# cannot spell as a get-only [Export] (a compile error,
    # ScriptPropertyDefValGenerator.cs:158-176), publishes no row there while Kotlin's read-only export does.
    "accessor_meta_probe": "ACCESSOR_META_RESULT failures=0",
    # P5-323 (matrix 2.11): the cross-script-call parity cell, shared with the official C# reference run. A typed child
    # borrow calls the sibling script's body, a scriptless child is refused, a path lookup calls the target and refuses
    # a missing path / a scriptless node / a native Node / a node carrying a different script class, the native Node2D
    # filter accepts self and a parent path, a cross-script write is visible through Object.get with the hit counter
    # proving the live instance ran, two borrows of one node are the same instance, the self node borrows as its own
    # class only, and a freed target stops resolving. The hard-cast and inheritance faces are data: C# also spells a
    # throwing GetNode<T> (NodeExtensions.cs:45-48) where Kotlin generates only the null-returning as<Class>()
    # (script-tables.gradle.kts:7825), and C#'s `as Base` succeeds on a subclass by CLR identity while Kotlin's cast
    # compares the per-instance holder type (:7827), so a CrossHeir node borrows as CrossHeir but not as CrossTarget.
    "cross_script_probe": "CROSS_SCRIPT_RESULT failures=0",
    # P5-324 (matrix 6.2): the script-swap parity cell, shared with the official C# reference run. A handle formed
    # while one script was mounted re-resolves by name after set_script, the swapped-in instance is fresh and its
    # lifecycle override has not re-run, removing the script leaves the node alive but answering nothing, and a
    # remount builds another fresh instance. The mounted Script-reference count is a language difference (data);
    # the release back to baseline is shared.
    "swap_probe": "SWAP_RESULT failures=0",
    # P5-325 (matrix 6.1): reference responsibility for parameter and return-value lifetime. An explicit hold
    # outlives the caller's handle, the disposal entry point returns the last reference deterministically (C#
    # IDisposable.Dispose, Kotlin release()), a returned object keeps the store's own hold, and a closed loop holds
    # itself until one edge is broken from the reachable side. Whether a bare parameter pins the object is a
    # language difference (data); liveness is read by the driver through ObjectDB, never by either twin.
    "ref_life_probe": "REF2_RESULT failures=0",
    # P5-326 (matrix 2.8): nullability and null semantics. A nullable object parameter receives NIL as a Kotlin
    # null in the body, a nullable return hands NIL back, the published metadata stays OBJECT on both sides, and a
    # GDScript twin defined in the driver answers identically. What NIL becomes for a non-null parameter, for a
    # `string`, and whether `= null` is published as a default are language differences (data, not gates).
    "null_semantics_probe": "NULL_RESULT failures=0",
    # P5-327 (matrix 6.3): connection identity and the two teardown orders. One method callable twice is refused and
    # stays one connection, two binds of one method are still one connection, CONNECT_REFERENCE_COUNTED needs two
    # disconnects, freeing the emitter leaves the handler and its callable alive while the Signal value no longer
    # resolves its object, and freeing the handler makes the engine drop the incoming connection. The per-emitter
    # connection baseline (C# self-connects an EventSignalMiddleman for every [Signal]) and what each language's own
    # "same handler" callable does when connected twice are language differences (data, not gates).
    "signal_ownership_probe": "OWN_RESULT failures=0",
    # P5-328 (matrix 1.14): the typed singleton entry points. Each language's own surface (Kotlin `object` holding
    # the engine id, C# `static partial class` + `<Name>Instance` + `Singleton`) must reach the engine's OWN object
    # and the engine's OWN value: the registry list, three instance ids, a timeScale write/read/restore witnessed
    # again from GDScript, OS/ProjectSettings/Time/AudioServer/DisplayServer/TranslationServer reads, five utility
    # channels and the version dictionary. Every engine-owned value is handed in by the driver, so no cell carries
    # an absolute id, path or project name. No refusal is asked for, so `expected_errors` has no entry and any
    # engine diagnostic at all fails the scene.
    "singleton_probe": "SINGLE_RESULT failures=0",
    # P5-329 (matrix 1.3): the node transform surface. C# emits every member as a property delegating to the
    # generated accessor (bindings_generator.cpp:2792-2827) over one ptrcall channel where float marshals as
    # double (:4812-4817); Kotlin's Node2D SPLITS between four hand-written raw-ptrcall properties
    # (NodeAccess.kt:371-408, :660-676) and the generated Variant surface, while Node3D is entirely generated.
    # The channel cell measures whether the two routes agree, and the rest measure local/global reads and writes,
    # Transform2D/Transform3D as wholes, skew, toGlobal/toLocal and the float32 narrowing, under a transformed
    # parent so global != local. Every engine-computed value is handed in by the driver. No refusal is asked for,
    # so `expected_errors` has no entry and any engine diagnostic at all fails the scene.
    "transform_probe": "XFORM_RESULT failures=0",
    # P5-330 (matrix 1.9): the typed file and resource surface. C# emits ResourceLoader/ResourceSaver as
    # `static partial class` (bindings_generator.cpp:2183-2184) and FileAccess/DirAccess as RefCounted classes
    # carrying 26/14 static methods, with PackedStringArray as `string[]` (:4986 -> :4964); Kotlin emits `object`
    # singletons and owner-first companion statics. `ResourceLoader.Load<T>` is HAND-WRITTEN
    # (ResourceLoaderExtensions.cs:25-28, a CLR hard cast that throws InvalidCastException) where Kotlin's generated
    # downcast asks the engine's class test and answers null — the same observable by a different mechanism. The
    # driver writes its OWN reference files and hands every read-back value in, wipes its scratch directory at both
    # ends, and prints no absolute path, uid literal or project name. No refusal is asked for: a failed
    # FileAccess/DirAccess open is silent (core/io/file_access.cpp:160-195, core/io/dir_access.cpp:236-258), so
    # `expected_errors` has no entry and any engine diagnostic at all fails the scene.
    "fileio_probe": "FIO_RESULT failures=0",
    # P5-331 (matrix 6.5): the threaded resource-loading contract. C# emits ResourceLoader as `static partial class`
    # (bindings_generator.cpp:2183-2184) with `public enum ThreadLoadStatus : long` (:2259) whose THREAD_LOAD_ prefix
    # is stripped (:1457-1489, :1522); Kotlin emits an `object` and a `value class ThreadLoadStatus(val value: Long)`.
    # The progress out-channel is a REAL language difference the driver prints rather than hides: core_bind.cpp:59-71
    # writes into the caller's Array, Godot's Array is a shared mutable reference (array.cpp operator= only _ref's,
    # resize mutates in place) and C# passes its own native handle (bindings_generator.cpp:5001-5003), so C# reads
    # size=1; Kotlin's generated `List<Any?>` is marshalled into a FRESH native Array (PackedMarshalling.kt:127-134 ->
    # SignalArguments.kt SArg.Items) that the immutable list can never observe, so Kotlin reads size=0. The driver
    # saves its OWN .tres references and hands every expected integer, name and instance id in, wipes its scratch
    # directory at both ends, and prints no absolute path or project name. ONE refusal is asked for: the missing-file
    # cell, whose engine line is pinned in `expected_errors` and counted in `RELEASE_ERROR_LINES`.
    "threaded_probe": "THR_RESULT failures=0",
    # P5-333 (matrix 1.8): the input parity cell, shared with the official C# reference run. Fifteen cells over the
    # 19-class input family (Input/InputMap singletons + InputEvent and its 16 descendants), five engine virtuals on
    # a Control store, and zero refusals asked for: get_joy_name(0) runs BEFORE get_joy_guid/get_joy_info so the
    # HashMap insertion (hash_map.h:572-580) satisfies their ERR_FAIL_COND_V (input.cpp:2408-2416), every other
    # missing-device query is silent by construction, and no InputMap call names a missing action.
    "input_probe": "INPUT_RESULT failures=0",
    # P5-334 (matrix 1.5): the animation parity cell, shared with the official C# reference run. Fourteen cells over
    # the 33-class animation family (30 Animation* + AnimatedSprite2D/3D + SpriteFrames; 580 members, 570 generated,
    # 10 skipped virtuals) and zero refusals asked for: every track readback is captured BEFORE the destructive tail
    # (remove_track(0) invalidates index 1 — ERR_FAIL_UNSIGNED_INDEX_V at animation.cpp:1042 prints "Index (uint32_t)
    # p_track = 1 is out of bounds"), the autoplay readback uses a detached AnimationPlayer that is never added to the
    # tree (set_autoplay WARN_PRINTs "Setting autoplay after the node has been added to the scene has no effect." —
    # animation_player.cpp:784-789), BlendSpace2D names every blend point (WARN_PRINT_ED at
    # animation_blend_space_2d.cpp:75) and sets auto_triangles=false before add_triangle, and each cell frees its own
    # rig so Godot never auto-renames a second "Target"/"Player"/"Tree". Measured silent in
    # logs/qoder-parity/p5334-preflight.log.
    "animation_probe": "ANIM_RESULT failures=0",
    # P5-335 (matrix 1.6): the physics parity cell. Measured silent in the first green run — the Area2D
    # overlaps a StaticBody2D with collision_layer 4 (mask match), the slide rig spawns above the floor and
    # lands inside one synchronous move_and_slide, and every numeric answer is handed IN and answered
    # with a boolean, so no engine diagnostic wording is printed.
    "physics_probe": "PHYS_RESULT failures=0",
    # P5-20 (matrix 6.11c): bound arguments reach Kotlin methods and closures, deferred and after the receiver died.
    "bind_probe": "BIND_RESULT failures=0",
    # P5-26 (matrix 1.5/1.6): a physics ray query (Dictionary answer) and a sprite animation, driven from Kotlin.
    "query_probe": "QUERY_RESULT failures=0",
    # P5-33 (matrix 6.8): the 200-round lifecycle, 100 re-mounts and 200 orphans, with bounded RSS and static memory,
    # inside the exported products (the Release one included), not only on the desktop.
    "stress_probe": "STRESS_RESULT failures=0",
}

# How many engine diagnostic lines the release product prints per probe scene, measured against
# logs/development/macos-release-product-*.log. The numbers are lower than the debug product's (50 lines there
# since P1-5/P1-6 added arity_probe groups V and N's three refusals and P2-1 math_probe's one — 46 before — and 13 here) and the reason is the engine's own build configuration, not a change in what was refused: the
# `SCRIPT ERROR:` call texts are produced by `GDScriptFunction::_get_call_error`, which exists only under
# `#ifdef DEBUG_ENABLED` (modules/gdscript/gdscript_vm.cpp:121-176), so a release template refuses the same
# arity, type and null-instance calls in silence — those 37 lines (33 before P1-5) are the whole 50→13 difference. The plain
# runtime diagnostics that are not debug-gated stay and stay identical: signal emissions (`emit_signalp`),
# `callv`, `Label.get_text` compatibility, the two loader lines of sourceless_probe, and `Signal::connect`'s
# `ERR_FAIL_NULL_V` on a dead host (`core/variant/callable.cpp:543`, the member_probe line below).
# That last row was 0 until B6e and 0 was wrong twice over: the line was attributed to a debug-gated check it is
# not, and the scanner that measured it was anchored to line starts, which the merged stdout/stderr pipe does not
# guarantee. `Parameter "obj" is null.` sat at the tail of a ledger line in the archived release log, and the
# Android release product — where logcat gives every engine line its own entry — printed it and failed the
# compare. Fixed the scanner, re-measured both variants: one row moves (member_probe 0→1) and nothing else in
# logs/development does, which is the before/after proof of the correction.
# The refusal proof in a release product is therefore the scene's own ledger — `_check` cases, `failures=0`,
# `PROBE_CLEANUP` and `probe-result.json` — and the text of every line that does print is still pinned by
# `expected_errors` above, so this table is a count and never a whitelist of one.
# Keyed per scene, and a scene missing from it fails the run: adding a fourteenth probe means measuring its
# release-side count rather than assuming the debug one carries over.
RELEASE_ERROR_LINES = {
    "defect_probe": 0,
    "callable_probe": 0,
    "object_list_probe": 0,
    # Matrix 5.7 — each deliberate closure fault also prints its Kotlin script error (`print_script_error`): +3 / +1.
    "signal_args_probe": 7,
    "boundary_probe": 2,
    "member_probe": 1,
    # Two, and it was 1 until this round: the row was measured in B6c/#55, when case J was the only place that asked
    # the engine for a stale `Label.get_text` hash. P0-1/#61 added M4 (`slot_stale_hash`), which asks for the same
    # one, and the debug-side check above was updated to 2 at that time while this row was not — no release export
    # of api_probe completed in between, because the one attempted this round died at M5 before the count was read.
    # Re-measured from logs/development/macos-release-product-api_probe.log: two `ERROR: Method 'Label.get_text' has
    # changed…` lines, the same two cases the debug side requires, and this variant prints no others.
    # P5-144: plus X9's two refused typed-array element conversions (ERR_FAIL in core/variant/array.cpp, not debug-gated).
    "api_probe": 4,
    # Both templates report the deliberately corrupt image in addition to the six callv refusals.
    "extension_virtuals_probe": 153,
    "syntax_probe": 0,
    "chain_probe": 0,
    "arity_probe": 1,
    "sourceless_probe": 2,
    # Measured, not carried over from the debug side: one line, `Error calling deferred method:
    # 'Node2D(export_holder.kt)::kotlin_write_then_fail': Method not found.` — case w5 asks the engine to call a
    # deferred method that raises, and `CallQueue::_call_function` reports the refusal with an `ERR_PRINT` that is
    # not inside any `#ifdef DEBUG_ENABLED` (core/object/message_queue.cpp:206, :218-220), so this variant prints it
    # exactly as the debug one does. Its text is pinned by `expected_errors` above; this row is only the count.
    "export_probe": 2,
    # P2-1: case E's refusal text is `_get_call_error`, debug-only, so the release template prints nothing here.
    "math_probe": 0,
    "game_probe": 0,
    "scene_change_probe": 0,
    # P3-2c: the deliberate wrong-class `callv` in case B (Object::callv's ERR_FAIL_V_MSG, core/object/object.cpp).
    "base_probe": 21,
    "thread_signal_probe": 0,
    "reload_limit_probe": 1,
    "physics_virtuals_probe": 0,
    # P5-306: every refusal is a silent return-code/bool answer (saver ERR_UNAVAILABLE, loader false bools via the
    # query APIs, translation fallback), so neither variant prints an engine ERROR line — measured 0, not assumed.
    "resource_virtuals_probe": 0,
    "mixer_post_process_probe": 0,
    "window_minimum_probe": 0,
    "nullable_ulong_probe": 12,
    # Required virtuals deliberately omitted by the renamed fixtures.
    "mesh_texture_virtuals_probe": 6,
    # P5-345: written to stay silent. Where the virtual answers, `GDVIRTUAL_CALL` returns before `_*__internal` runs, so
    # the answered side never reaches the display server. On the renamed twin every fallback that is driven is silent
    # under headless: `_handle_unicode_input_internal` (:8505-8536), `_backspace_internal` (:8538-8588) and
    # `_cut_internal`/`_copy_internal` (:8590-8668) touch only the text and `DisplayServer::clipboard_set`, which
    # headless overrides with an empty body (servers/display/display_server_headless.h:168-169), and
    # `_paste_primary_clipboard_internal` returns at :8721 because `has_feature` is overridden to answer false
    # (display_server_headless.h:59). `paste` is the one fallback deliberately not driven: `_paste_internal` (:8676)
    # reads `DisplayServer::clipboard_get`, whose base body is ERR_FAIL_V_MSG (display_server.cpp:547-549), and the
    # scene refuses that action by name instead. As in P5-344 the number is what the first run must measure: if a line
    # appears — `set_caret_*`/`_update_scrollbars` in a widget that never gets a frame are the candidates — record what
    # was measured here rather than editing the scene to hide it.
    "gui_callback_virtuals_probe": 0,
    # P5-346b (matrix 1.15): the completion trio's engine paths are all in-process (no display server, no input), the
    # `selected_index` ERR_FAIL_INDEX (:2591) is kept out of reach by only selecting an index the list has, and the one
    # refusal — a `default_value` carrying a RefCounted — answers the GDVIRTUAL call as a failure and counts
    # `container_fail` in the ledger instead of printing (KotlinScriptType.count, godot/binding/KotlinScript.kt:604).
    # As in P5-345 the number is what the first run must measure: `get_line`/`set_caret_*` on a widget that never gets a
    # frame are the candidates; record what was measured rather than editing the scene to hide it.
    "code_completion_virtuals_probe": 0,
    # P5-347a (matrix 1.5): every route here is in-process and answer-shaped, so there is nothing left to print. A
    # refused or unknown write is silent by construction — `AnimationTree::_set` returns false for a read-only pair
    # (:1072-1074) and for a path the hub does not have, and `Object::set` only reports through `r_valid`
    # (core/object/object.cpp:198-270); an unknown read falls out of `AnimationTree::_get` (:1093-1107) into
    # `Object::get`, which returns an empty Variant the same quiet way (:270-347). `Animation::validate_type_match`'s
    # ERR_FAIL_V_MSG (scene/resources/animation.cpp:5867) stays out of reach because each write matches the type the hub
    # already stores, and `needs_type_cast` (:5841-5857) only asks for a FLOAT/INT cast. The mixer never runs
    # (`callback_mode_process` is MANUAL and the tree is never activated), so no parameter validation and no
    # `_blend_node` filter path executes. The four writer refusals answer the GDVIRTUAL call as a failure and count
    # `container_fail`/`err_invalid_argument` in the ledger instead of printing. As in the two rounds before, the number
    # is what the first run must measure: the four `CONNECT_REFERENCE_COUNTED` connections
    # `AnimationRootNode::_add_node` makes on every child (:605-610) land on a *scripted* node here, so a signal route
    # that our method table interferes with would show up as an engine line — record what was measured rather than
    # editing the scene to hide it.
    "animation_node_virtuals_probe": 0,
    # P5-347b (matrix 1.5): `_get_child_nodes` is a `GDVIRTUAL0RC` with no arguments, so the only refusal this call can
    # produce is the answer-boundary one, and it is silent by construction — `readDictionary` counts `container_fail`
    # and returns CALL_ERROR_INVALID_METHOD before the engine's `Dictionary` is ever touched (GodotContainers.kt:1613-1652),
    # and the class test answers false without building a Variant (NodeAccess.kt:41-52), so `obj_gone` cannot move
    # either. The three value refusals (id 0, a dead id, a live non-AnimationNode) stay Kotlin-only for exactly this
    # gate: on the GDScript channel nothing stops them, and a null child reaches `ERR_FAIL_COND(p_node.is_null())`
    # (animation_tree.cpp:818), which prints into a run that must stay error-free. As in the round before, the number is
    # what the first run measures: the `CONNECT_REFERENCE_COUNTED` connections `AnimationRootNode::_add_node`
    # (:606-609) now also attach to the nodes the script *named*, so a signal route our table interferes with would show
    # up here as an engine line — record it rather than editing the scene to hide it.
    "animation_node_children_probe": 1,
    # P5-349 (matrix 1.5): every refusal this round drives is silent by construction. `GDVIRTUAL_CALL`'s script half
    # (core/object/make_virtuals.py, `$SCRIPTCALL`) reports a miss to the language through a `GDExtensionScriptInstance`
    # call and prints nothing itself; this binding counts it (KotlinScript.kt:1907-1918) and returns an error code the
    # engine's `#ifdef` at skeleton_modifier_3d.cpp:136-140 simply falls past. The driver's own writes are typed
    # (`influence` a float, `active` a bool, the knob calls int/float into Long/Double), so no `err_invalid_argument`
    # and no `prop_set_fail` reach the log either — and, as in the two rounds before, the number here is what the first
    # run measures: the `modification_processed`/`skeleton_updated` connections this rig makes land on scripted nodes,
    # so a signal route our method table interferes with would show up as an engine line rather than as a failure.
    "skeleton_modifier_probe": 0,
    "boolean_choice_probe": 0,
    "animation_node_walk_probe": 0,
    "logger_virtuals_probe": 0,
    "video_stream_virtuals_probe": 0,
    "audio_stream_virtuals_probe": 0,
    "lifecycle_probe": 0,
    "container_export_probe": 0,
    # P5-307 (matrix 3.4): the non-null null-slot refusal is a silent siSet return — KotlinScript.kt:1995-1998 counts
    # prop_set_fail and returns 0 before the assignment, with no ERR_PRINT — and the nullable acceptance, replacement
    # and ownership cells are ordinary property operations. Measured 0 engine ERROR lines on the debug side
    # (logs/development/null-slot-probe.log); the release gate is set to 0 on that basis, product CI to confirm.
    "null_slot_probe": 0,
    # P5-313 (matrix 3.2 + 3.5): the scalar refusals (Int out-of-range, enum out-of-range ordinal) are silent siSet
    # returns with no ERR_PRINT, and the metadata/default/round-trip cells are ordinary property operations. Expected
    # 0 engine ERROR lines on the debug side (logs/development/export-scalar-probe.log); the release gate is set to 0
    # on that basis, product CI to confirm.
    "export_scalar_probe": 0,
    # P5-314 (matrix 3.3): the wrong-class object/resource refusal is a silent siSet return (prop_set_fail, no
    # ERR_PRINT), and the metadata/round-trip/null cells are ordinary property operations. Expected 0 engine ERROR
    # lines on the debug side (logs/development/export-object-probe.log); the release gate is set to 0 on that basis,
    # product CI to confirm.
    "export_object_probe": 0,
    # P5-315 (matrix 2.5 + 2.6): every call this driver makes succeeds on the Kotlin side — Kotlin substitutes the
    # omitted default and collects the positional vararg — so the debug engine prints no error line. The two C#
    # refusals (omitted argument, positional vararg) live only in the reference run, recorded there as data. Expected
    # 0 engine ERROR lines on the debug side (logs/development/method-meta-probe.log); the release gate is set to 0 on
    # that basis, product CI to confirm.
    "method_meta_probe": 0,
    # P5-316 (matrix 1.13 + 6.3): every emission here is connected (two hits) or a declared-but-unconnected script
    # signal, which Object::emit_signalp answers ERR_UNAVAILABLE silently because has_script_signal is true
    # (core/object/object.cpp:1279-1282) — no ERROR line. The freed-host cell only reads Callable.is_valid(), never
    # calls through. Expected 0 engine ERROR lines on the debug side (logs/development/signal-meta-probe.log).
    "signal_meta_probe": 0,
    # P5-317 (matrix 2.14): every attribute the driver reads (kotlin_hello, kotlin_add, kotlin_pinged, label and the
    # twin spellings) is a declared method/signal/property, so the named-property path answers a handle or a value and
    # never falls through to an "Invalid get index" error; both Callable calls succeed. Expected 0 engine ERROR lines
    # on the debug side (logs/development/member-meta-probe.log); the release gate is set to 0 on that basis.
    "member_meta_probe": 0,
    # P5-318 (matrix 1.10): every container call here succeeds on the Kotlin side — the binding accepts the untyped
    # incoming GDScript array/dictionary and walks its elements — so no INVALID_ARGUMENT or other engine ERROR line is
    # printed. Expected 0 engine ERROR lines on the debug side (logs/development/container-meta-probe.log); the release
    # gate is set to 0 on that basis, product CI to confirm.
    "container_meta_probe": 0,
    # P5-319 (matrix 1.12): every enum call here uses an in-range ordinal, which both the binding's enumArg
    # (KotlinScriptMethods.kt:660-663) and C#'s ConvertTo<Posture> accept, so no INVALID_ARGUMENT or other engine ERROR
    # line is printed. The out-of-range refusal (Kotlin only) is a source-level difference, not called here. Expected 0
    # engine ERROR lines on the debug side (logs/development/enum-meta-probe.log); the release gate is set to 0 on that
    # basis, product CI to confirm.
    "enum_meta_probe": 0,
    # P5-320 (matrix 1.4): every call passes the exact declared struct type with float32-exact components, which both
    # the binding's math codec (MathMarshalling.kt) and C#'s GodotSharp struct marshalling accept, so no
    # INVALID_ARGUMENT or other engine ERROR line is printed. The wrong-type refusal (Kotlin only) is proven by
    # math_probe E, not called here. Expected 0 engine ERROR lines on the debug side
    # (logs/development/math-meta-probe.log); the release gate is set to 0 on that basis, product CI to confirm.
    "math_meta_probe": 0,
    # P5-321 (matrix 6.11): every connect uses a method the script really publishes with the arity the bind tail leaves,
    # every emission is well-typed, and the freed-receiver cell lets the engine drop the connection in ~Object
    # (core/object/object.cpp:2419-2427) instead of calling a dead callable, so no INVALID_ARGUMENT, no
    # "Error calling from signal" and no other engine ERROR line is printed. The interrupted-emission cases that do
    # print errors stay in bind_probe (4 lines), not here. Expected 0 engine ERROR lines on the debug side
    # (logs/development/bind-meta-probe.log); the release gate is set to 0 on that basis, product CI to confirm.
    "bind_meta_probe": 0,
    # P5-322 (matrix 2.9): every write passes the declared scalar type, so the author's accessors run without an
    # INVALID_ARGUMENT. The one read of a name Kotlin does not publish (`derived`, a non-exported accessor) goes
    # through Object::get, which falls past the script instance, the extension, the native getter and _getv and then
    # answers null with r_valid=false without printing anything (core/object/object.cpp:271-347, silent tail at
    # :342-345). Expected 0 engine ERROR lines on the debug side (logs/development/accessor-meta-probe.log); the
    # release gate is set to 0 on that basis, product CI to confirm.
    "accessor_meta_probe": 0,
    # P5-323 (matrix 2.11): every lookup goes through Node.get_node_or_null (NodeAccess.kt:419-425), which answers null
    # for a missing path without printing, and every refusal is the generated cast's own null branch
    # (script-tables.gradle.kts:7826-7827) rather than an engine error. The wrong-script and scriptless nodes are live
    # objects, so no INVALID_ARGUMENT and no freed-object access is involved; the one free() is a normal tree removal.
    # Expected 0 engine ERROR lines on the debug side (logs/development/cross-script-probe.log); the release gate is set
    # to 0 on that basis, product CI to confirm.
    "cross_script_probe": 0,
    # P5-324 (matrix 6.2): every channel this driver uses is silent on refusal — Object::_get_bind / _set_bind call
    # get/set without an r_valid out-param (core/object/object.cpp:1756-1762), Callable::is_valid for a name-keyed
    # callable is `get_object() && get_object()->has_method(get_method())` (core/variant/callable.cpp), and no call
    # is made through a handle whose method has gone away. set_script itself only ERR_FAILs on an abstract or
    # non-Script argument, neither of which happens here. Measured 0 engine ERROR lines on the debug side
    # (logs/development/swap-probe.log) and 0 on the C# side (csharp-reference-swap_probe.log); the release gate is
    # set to 0 on that basis — a release template prints a subset of debug, product CI to confirm.
    "swap_probe": 0,
    # P5-325 (matrix 6.1): every channel here is silent — LabelSettings.new / Resource.new / set_script with a
    # concrete non-abstract script, Object.call on methods the instance publishes, get_instance_id, and GDScript's
    # is_instance_id_valid (ObjectDB lookup, no r_valid error path). No argument is refused and no dead object is
    # dereferenced: each case owns a fresh subject and reads its id before dropping the handle.
    "ref_life_probe": 0,
    # P5-326 (matrix 2.8): the debug side prints exactly ONE engine error line — the deliberate NIL-to-non-null
    # refusal, whose text `expected_errors` pins. It is 0 here because that line cannot exist in a release
    # template: both the wording (`GDScriptFunction::_get_call_error`, modules/gdscript/gdscript_vm.cpp:121-154)
    # and its only call site for this path (:1964-2016, ending in OPCODE_BREAK at :2014) are inside
    # `#ifdef DEBUG_ENABLED`. Compiled out, the call answers NIL and the driver continues — which is also why the
    # refusal sits in its own `_call1` wrapper: in debug, OPCODE_BREAK leaves the calling function. Source ruling,
    # product CI to confirm; every other channel here (load/set_script/call/get_script_method_list/LabelSettings.new)
    # is silent, measured 0 further lines in logs/development/null-semantics-probe.log.
    "null_semantics_probe": 0,
    # P5-327 (matrix 6.3): the same THREE lines as debug. Every one is `ERR_FAIL_V_MSG` in `Object::connect`
    # (core/object/object.cpp:1630), which is not inside `#ifdef DEBUG_ENABLED` — the only conditional in that
    # region is TOOLS_ENABLED at :1608-1615, and it guards the invalid-script allowance, not the refusal. Nothing
    # else in this driver prints: `Signal.get_connections()` returns an empty Array without a diagnostic when its
    # object is gone (core/variant/callable.cpp:568-572), which is why the freed-emitter cell uses it instead of
    # `is_connected()` (:554-556, `ERR_FAIL_NULL_V`). Source ruling, product CI to confirm; measured 3 lines in
    # logs/development/signal-ownership-probe.log.
    "signal_ownership_probe": 3,
    # P5-328 (matrix 1.14): zero, and not because a refusal is debug-gated — this driver asks for none. Every
    # channel it touches is a silent query or a silent setter: `Engine::has_singleton` is a map lookup
    # (core/config/engine.cpp:392-394), `get_singletons` only skips editor-only entries (:396-401),
    # `ProjectSettings::has_setting` is a props lookup, and `ResourceUID::text_to_id` answers INVALID_ID without a
    # diagnostic for a malformed uid (core/io/resource_uid.cpp:92-111, the `_` hits the else at :106-108). The
    # timeScale write is a plain setter. Measured 0 lines in logs/development/singleton-probe.log.
    "singleton_probe": 0,
    # P5-329 (matrix 1.3): zero, and this driver asks for no refusal either. Every channel is a silent accessor:
    # Node2D caches rotation/scale/skew as members and its setters only carry ERR_THREAD_GUARD
    # (scene/2d/node_2d.cpp:159-205), set_scale's near-zero clamp is silent (:191-203), and set_global_position is
    # the parent's affine_inverse applied to the target (:298-307). Node3D's get_global_transform does refuse
    # outside the tree (scene/3d/node_3d.cpp:640-641), which is why the driver adds both 3D nodes before reading.
    # The matrices stay non-singular (no zero scale), so affine_inverse prints nothing. Measured 0 lines in
    # logs/development/transform-probe.log.
    "transform_probe": 0,
    # P5-330 (matrix 1.9): zero, and this driver asks for no refusal either. Every channel it touches is silent:
    # `FileAccess::open` returns an empty Ref without a diagnostic and records the reason in the static open-error
    # slot (core/io/file_access.cpp:160-195), `DirAccess::open` only prints when create_for_path fails (:236-258 of
    # core/io/dir_access.cpp), `FileAccessUnix::check_errors` writes last_error and prints nothing unless f == null
    # (drivers/unix/file_access_unix.cpp:48-62), and the scripting ResourceLoader/ResourceSaver entries are core_bind
    # wrappers whose has_cached/get_cached_ref (core/core_bind.cpp:123-131) and save (:181-183) are silent lookups and
    # pass-throughs. The one refusal channel that EXISTS but is never exercised is core_bind.cpp:82's
    # `Error loading resource: '%s'.` — every path this driver loads was just saved successfully. The absolute
    # DirAccess helpers (:280-308) are thin silent wrappers, and get_files_at/get_directories_at (:572-586) do print,
    # but only on a directory that exists. Measured 0 lines in logs/development/fileio-probe.log.
    "fileio_probe": 0,
    # P5-331 (matrix 6.5): two, and both survive into a release template. The missing-file cell's pair is
    # ERR_FAIL_COND_V_MSG at scene/resources/resource_format_text.cpp:1404 and core/io/resource_loader.cpp:317;
    # neither is `#ifdef DEBUG_ENABLED`-gated (unlike GDScript's `_get_call_error` wording), so the release engine
    # prints the same two lines the debug one does. Every other cell is silent by construction — see the
    # `expected_errors` entry above for the print_verbose / swallowed-Error citations. Measured 2 lines in
    # logs/development/threaded-probe.log.
    "threaded_probe": 2,
    # P5-333 (matrix 1.8): zero, by construction — the driver asks for no refusal and orders get_joy_name(0) first
    # so the two ERR_FAIL_COND_V getters (input.cpp:2408-2416) never fire. None of the cells' engine calls is
    # `#ifdef DEBUG_ENABLED`-gated wording, so the debug and release variants print the same silence.
    "input_probe": 0,
    # P5-334 (matrix 1.5): zero, by construction — the driver asks for no refusal, and the debug pre-flight printed
    # no engine ERROR or WARNING line at all (logs/qoder-parity/p5334-preflight.log, 14 ANIM_FAIL against the stub
    # store and nothing else). With no diagnostic wording emitted there is nothing for `#ifdef DEBUG_ENABLED` to
    # gate, so the release variant prints the same silence.
    "animation_probe": 0,
    # P5-335 (matrix 1.6): zero, by construction — the driver asks for no refusal: the Area rigs overlap by
    # layer/mask match, the slide rigs land in one synchronous move_and_slide, every property write is in-range,
    # and the store answers booleans the driver computed, so no engine diagnostic wording is printed. Measured
    # 0 lines in the first green run (logs/development/p5335-run4.log, PHYS_RESULT failures=0 and nothing else).
    "physics_probe": 0,
    "bind_probe": 4,
    "query_probe": 0,
    "stress_probe": 0,
    # Measured from logs/development/macos-release-product-debugger_probe.log, and the one line is case E's
    # `push_error`. Case F's `SCRIPT ERROR: Invalid call. Nonexistent function 'debug_throw (via call)'` is absent
    # from this variant and present in the debug one, because that wording is `GDScriptFunction::_get_call_error`'s
    # and it exists only under `#ifdef DEBUG_ENABLED` (modules/gdscript/gdscript_vm.cpp:121-176). What does *not*
    # differ is the engine's consumption of our frames: the `   Kotlin backtrace (most recent call first):` block
    # under case E's error prints here exactly as it does in debug, since neither `ScriptServer::capture_script_
    # backtraces` (core/object/script_language.cpp:565-582) nor `Logger::log_error`'s `format(3)` loop
    # (core/io/logger.cpp:72-76) is debug-gated. The refusal proof in this variant is the driver's own case-F
    # marker, which `validate_scene_output` requires and re-derives from the host source. Matrix 5.7 adds the second
    # line: case F's throw is also reported as `SCRIPT ERROR: Kotlin script DebugStore.debug_throw failed: …` through
    # `print_script_error`, which is not debug-gated.
    "debugger_probe": 2,
}


def project_user_dir():
    """`user://` for a macOS build — the name comes from the project, not from a guess."""
    name = re.search(r'config/name="([^"]+)"', (PROJECT / "project.godot").read_text()).group(1)
    return Path.home() / "Library/Application Support/Godot/app_userdata" / name


# `execute` merges the product's stderr into its stdout (`stderr=subprocess.STDOUT`), and a pipe has no line
# discipline: when stdout's buffer ends mid-line, the engine's ERROR text lands at the *end* of the previous line
# instead of at the start of its own. Measured in `logs/development/macos-release-product-member_probe.log`, where
# `...typed_dict_fail=0ERROR: Parameter "obj" is null.` sat inside a ledger line, so a line-anchored scan of that
# file found 0 diagnostics while the Android release product — where logcat keeps one entry per line — printed the
# same refusal as its own line and found 1. A line can therefore start a diagnostic anywhere the marker appears.
DIAGNOSTIC_MARKER = re.compile(r"(?:SCRIPT )?ERROR:")
WARNING_MARKER = re.compile(r"WARNING:")


def diagnostic_spans(output, *markers):
    """Every engine diagnostic in the text, each truncated at the next newline, in the order they appear.

    A span starts at the marker wherever it occurs, so the two halves of a glued pair read as two diagnostics
    rather than one; the slice stops at the newline, so a ledger key that merely contains lowercase `error`
    contributes nothing.
    """
    found = []
    for marker in markers:
        for match in marker.finditer(output):
            end = output.find("\n", match.start())
            found.append((match.start(), output[match.start():len(output) if end < 0 else end]))
    return [span for _, span in sorted(found)]


def engine_diagnostic_lines(output):
    return diagnostic_spans(output, DIAGNOSTIC_MARKER)


def export_log_errors(output):
    """Everything the exporter says that a green exit code does not cover."""
    return diagnostic_spans(output, DIAGNOSTIC_MARKER, WARNING_MARKER)


PACKED_STATE_SUFFIXES = (".gd", ".tscn", ".tres", ".cfg", ".godot", ".gdextension")


def project_state():
    """A fingerprint of everything the export packs besides the extension library.

    The cross-variant compares need the other product to describe *this* project, and the library hash alone does
    not say that: editing a `.gd` scene driver changes both PCKs while leaving every library hash untouched, so
    the first export of a fresh source state would accuse the variant flag of what the working tree did. Measured
    exactly that way (397,348 → 397,668 → 397,524 B across three edits) before this fingerprint existed.

    `.godot/` is excluded because it is not packed and it is rewritten by every editor invocation. Measured both
    ways: the exported PCK holds zero `res://.godot/` entries (strings over the 403,532 B package), while a single
    `export-macos` + `export-macos-release` pair wrote `.godot/editor/project_metadata.cfg`,
    `.godot/extension_list.cfg` and a new `.godot/editor/export-…-editor_rebuild_probe.scn-folding-….cfg` — so the
    fingerprint had already moved by the time the second variant compared against the first, and both sides
    reported `cross_variant_checks = skipped`. The guard then protected nothing in precisely the case it exists
    for (a source state no other export has described). Excluding the cache keeps the compare live without
    weakening it: a packed `.gd` still moves the fingerprint, an editor that merely opens the project does not.
    """
    cache = PROJECT / ".godot"
    fold = hashlib.sha256()
    for path in sorted(p for p in PROJECT.rglob("*") if p.is_file() and p.suffix in PACKED_STATE_SUFFIXES
                       and cache not in p.parents):
        fold.update(str(path.relative_to(PROJECT)).encode() + b"\0" + path.read_bytes() + b"\0")
    return fold.hexdigest()


# P4-4 — the Linux and Windows desktop products, cross-built and exported from this macOS host.
DESKTOP_TARGETS = {
    "linux": {"gradle": "LinuxX64", "built": "libgodot_kotlin_binding.so", "deployed": "libgodot_kotlin_binding.linux.x86_64.so",
              "preset": "Linux", "product": "KotlinPreview.x86_64", "templates": ("linux_debug.x86_64", "linux_release.x86_64"),
              "library_format": "ELF 64-bit LSB shared object, x86-64", "binary_format": "ELF 64-bit LSB",
              "entry_check": ["nm", "-D", "--defined-only"]},
    "windows": {"gradle": "MingwX64", "built": "godot_kotlin_binding.dll", "deployed": "godot_kotlin_binding.windows.x86_64.dll",
                "preset": "Windows Desktop", "product": "KotlinPreview.exe",
                "templates": ("windows_debug_x86_64.exe", "windows_release_x86_64.exe"),
                "library_format": "PE32+ executable (DLL)", "binary_format": "PE32+ executable",
                "entry_check": None},
}
DESKTOP_TEMPLATES = ROOT / "tools/desktop-templates"
TEMPLATE_TPZ = ROOT / "tools/Godot_v4.8-beta3_export_templates.tpz"

# What running these products needs, and why this host cannot: written into every export summary so the gap is the
# record's own field, not a sentence somewhere else.
DESKTOP_RUN_REQUIREMENTS = {
    "linux": ["an x86_64 Linux host or VM with glibc 2.34+ (the highest GLIBC_ symbol version the official template references, measured with `strings`; the binding itself needs only 2.14) and X11/Wayland or `--headless`",
              "copy binding/build/linux{,-release}/ (executable, .pck, libgodot_kotlin_binding.linux.x86_64.so) as one directory",
              "run `./KotlinPreview.x86_64 --headless` per probe with GODOT_KOTLIN_PROBE=<scene>; judge by the scene's "
              "success marker, PROBE_CLEANUP and probe-result.json exactly as the macOS products are judged"],
    "windows": ["an x86_64 Windows 10/11 host or VM",
                "copy binding/build/windows{,-release}/ (exe, .pck, godot_kotlin_binding.windows.x86_64.dll) as one directory",
                "run `KotlinPreview.exe --headless` per probe (the console wrapper is not exported, so capture with "
                "`--log-file`), judged as above"],
}


def desktop_templates():
    """Extract the official Linux/Windows x86_64 templates from the verified TPZ (same archive as every other template)."""
    DESKTOP_TEMPLATES.mkdir(parents=True, exist_ok=True)
    stamp = DESKTOP_TEMPLATES / "source.json"
    want = {"tpz_sha256": digest(TEMPLATE_TPZ)}
    names = [name for target in DESKTOP_TARGETS.values() for name in target["templates"]]
    if stamp.exists() and json.loads(stamp.read_text()) == want and all((DESKTOP_TEMPLATES / n).exists() for n in names):
        return
    import zipfile
    with zipfile.ZipFile(TEMPLATE_TPZ) as archive:
        for name in names:
            (DESKTOP_TEMPLATES / name).write_bytes(archive.read("templates/" + name))
    stamp.write_text(json.dumps(want, indent=2) + "\n")


def export_desktop(platform, release=False):
    """P4-4: link the binding for `platform`, deploy it at the `.gdextension` path, export with the official template,
    and check the product's parts. Running it needs a host this machine does not have (DESKTOP_RUN_REQUIREMENTS)."""
    target = DESKTOP_TARGETS[platform]
    variant = "release" if release else "debug"
    tag = f"{platform}-release" if release else platform
    # `main` has already run `build()`: the deployed `.kt` set and the generated tables this link compiles.
    kind = "Release" if release else "Debug"
    execute([str(BINDING / "gradlew"), "-p", str(BINDING), "--console=plain", f"link{kind}Shared{target['gradle']}"],
            f"{tag}-build", env=java_env(), timeout=1800)
    built = BINDING / f"build/bin/{target['gradle'][0].lower() + target['gradle'][1:]}/{variant}Shared" / target["built"]
    deployed = PROJECT / "addons/godot-kotlin/bin" / variant / target["deployed"]
    deployed.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(built, deployed)
    library_kind = subprocess.check_output(["file", "-b", str(deployed)], text=True)
    if target["library_format"] not in library_kind:
        raise RuntimeError(f"{tag}: the library is {library_kind.strip()!r}, not {target['library_format']!r}")
    if target["entry_check"]:
        symbols = subprocess.check_output(target["entry_check"] + [str(deployed)], text=True)
        if not re.search(r"\bT game_library_init$", symbols, re.M):
            raise RuntimeError(f"{tag}: game_library_init is not exported")
    else:
        definition = built.with_suffix(".def").read_text()
        if "game_library_init" not in definition:
            raise RuntimeError(f"{tag}: game_library_init is not in the DLL's export definition")
    desktop_templates()
    out = BINDING / f"build/{tag}"
    if out.exists():
        shutil.rmtree(out)  # exclusively this pipeline's output
    out.mkdir(parents=True)
    product = out / target["product"]
    output = execute([str(ENGINE), "--headless", "--verbose", "--path", str(PROJECT),
                      "--export-release" if release else "--export-debug", target["preset"], str(product)],
                     f"{tag}-export", timeout=600)
    if re.search(r"(?:SCRIPT )?ERROR:", output):
        raise RuntimeError(f"{tag}: the export printed an engine error; see logs/development/{tag}-export.log")
    pck = product.with_suffix(".pck")
    shipped_library = out / target["deployed"]
    for part in (product, pck, shipped_library):
        if not part.exists():
            raise RuntimeError(f"{tag}: the product has no {part.name}")
    binary_kind = subprocess.check_output(["file", "-b", str(product)], text=True)
    if target["binary_format"] not in binary_kind:
        raise RuntimeError(f"{tag}: the executable is {binary_kind.strip()!r}")
    if digest(shipped_library) != digest(built):
        raise RuntimeError(f"{tag}: the shipped library is not the one this run linked")
    packed_sources = sorted(re.findall(r"Storing File: (res://\S+\.kt(?:\.remap)?)\b", output))
    shipped_sources = sorted(p.name for p in (PROJECT / "scripts").glob("*.kt"))
    if packed_sources or not shipped_sources:
        raise RuntimeError(f"{tag}: packed .kt {packed_sources} (deployed {len(shipped_sources)})")
    skipped = re.search(r"GODOT_KOTLIN_EXPORT skipped_kt_sources=(\d+)", output)
    if not skipped or int(skipped.group(1)) != len(shipped_sources):
        raise RuntimeError(f"{tag}: the export plugin skipped {skipped.group(1) if skipped else 'nothing'} of "
                           f"{len(shipped_sources)} .kt")
    summary = {"platform": platform, "variant": variant, "template": target["templates"][1 if release else 0],
               "template_sha256": digest(DESKTOP_TEMPLATES / target["templates"][1 if release else 0]),
               "executable": {"name": product.name, "bytes": product.stat().st_size, "format": binary_kind.strip()},
               "library": {"name": shipped_library.name, "bytes": shipped_library.stat().st_size,
                           "sha256": digest(shipped_library), "format": library_kind.strip()},
               "pck": {"bytes": pck.stat().st_size, "sha256": digest(pck)},
               "packed_script_sources": packed_sources, "deployed_script_sources": len(shipped_sources),
               "run": {"status": "blocked", "reason": "no x86_64 Linux/Windows host, VM, container runtime or Wine on "
                       "this macOS arm64 machine (docker/podman/qemu/wine absent)",
                       "requirements": DESKTOP_RUN_REQUIREMENTS[platform]}}
    (LOGS / f"{tag}-export.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"{tag}: exported {product.name} + {pck.name} ({pck.stat().st_size} B, 0 .kt) + {shipped_library.name} "
          f"({summary['library']['sha256'][:16]}); run: BLOCKED — needs {DESKTOP_RUN_REQUIREMENTS[platform][0]}")


def export_macos(release=False):
    """Export one macOS variant and run the whole probe ledger inside the product.

    `release=False` is the debug template (`--export-debug`, features `template` + `debug` + `template_debug`),
    `release=True` the release template (`--export-release`, features `template` + `release` + `template_release`);
    the pair comes from `EditorExportPlatform::get_features` (editor_export_platform.cpp:756-794) and is what makes
    the same `.gdextension` resolve to two different libraries. Everything else — the preset's filters, the PCK
    content, the 12 scenes, the cleanup ledger — has to come out identical, which is the claim this function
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
                           f"the addons/godot-kotlin export plugin has to skip() every .kt the {preset!r} preset's "
                           f"`include_filter` lists")
    if not shipped_sources:
        raise RuntimeError("the project deployed no .kt at all, so an empty PCK scan would prove nothing")
    # P1-8b: the sources are *in* the export set (so the global-class cache keeps their entries) and skipped by the
    # plugin (so their bytes are not stored). The plugin's own count has to be every deployed source.
    skipped = re.search(r"GODOT_KOTLIN_EXPORT skipped_kt_sources=(\d+)", output)
    if skipped is None or int(skipped.group(1)) != len(shipped_sources):
        raise RuntimeError(f"the export plugin reported {skipped and skipped.group(1)} skipped .kt source(s), expected "
                           f"the {len(shipped_sources)} deployed — the global-class cache only keeps paths in the "
                           f"export set")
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


# B6e — Android: the first non-macOS target that has to *run*, not just link.
#
# The exporter decides the destination path, not us: `EditorExportPlatformAndroid::save_apk_so`
# (platform/android/export/export_plugin.cpp:798-830) requires a `lib*` filename, matches each `.gdextension` tag
# against the preset's enabled ABIs (`ABI("arm64-v8a", "arm64")`, ibid:703) and stores the bytes uncompressed at
# `lib/<abi>/<file>`. That is why the manifest row is `android.debug.arm64` and the packed entry is
# `lib/arm64-v8a/libgodot_kotlin_binding.so`.
ANDROID_SO = "libgodot_kotlin_binding.so"
ANDROID_ABI_DIR = "lib/arm64-v8a"
ANDROID_PACKAGE = "io.godotkotlin.preview"
ANDROID_ACTIVITY = ANDROID_PACKAGE + "/com.godot.game.GodotAppLauncher"
ANDROID_PRESET = "Android Debug"
ANDROID_RELEASE_PRESET = "Android Release"
ANDROID_APK = BINDING / "build/android/KotlinPreview.apk"
ANDROID_RELEASE_APK = BINDING / "build/android-release/KotlinPreview.apk"
ANDROID_BROKEN_APK = BINDING / "build/android-broken"  # directory; one APK per variant, see android_broken_apk()
ANDROID_DEBUG_BUILT = BINDING / "build/bin/androidNativeArm64/debugShared" / ANDROID_SO
ANDROID_RELEASE_BUILT = BINDING / "build/bin/androidNativeArm64/releaseShared" / ANDROID_SO
ANDROID_DEPLOYED = PROJECT / "addons/godot-kotlin/bin/debug" / ANDROID_SO
ANDROID_RELEASE_DEPLOYED = PROJECT / "addons/godot-kotlin/bin/release" / ANDROID_SO
# `export/android/android_sdk_path` in the user's editor settings names the Godot data directory, so that is where
# the exporter looks — and the real tree lives behind a symlink at a space-free path, because the Android
# command-line tools' own launcher scripts build a JVM classpath from `dirname $0` resolved with `pwd -P`, and an
# unquoted `…/Application Support/…` becomes `ClassNotFoundException: Support.Godot.android-sdk…`. Both names have
# to keep pointing at one directory; `android_toolchain()` refuses the run when they drift apart.
GODOT_DATA = Path.home() / "Library/Application Support/Godot"
ANDROID_SDK = GODOT_DATA / "android-sdk"
ANDROID_SDK_REAL = ROOT / "tools/android-sdk"
ANDROID_JDK = GODOT_DATA / "java-sdk-17"
ANDROID_DEBUG_KEYSTORE = GODOT_DATA / "keystores/debug.keystore"
# The release variant cannot be exported without a release keystore: `sign_apk` takes the preset rows or the
# `GODOT_ANDROID_KEYSTORE_RELEASE_*` env trio (export_plugin.h:50-52) and returns `ERR_FILE_CANT_OPEN` with
# "Could not find release keystore, unable to export." when neither names a readable file
# (export_plugin.cpp:3101-3118). The preset rows stay empty so that no signing identity is committed; the env trio
# points at a throwaway local test key instead. That makes the *release template* path packable and runnable on
# this machine — it is not a release signing story, which still belongs to whoever ships the app (README).
ANDROID_RELEASE_KEYSTORE = ROOT / "tools/keystores/release-test.keystore"
ANDROID_RELEASE_KEY_ALIAS = "gdk-release-test"
# This literal guards nothing: the keystore is created on demand by `android_release_keystore()` under the
# gitignored `tools/`, protects no user data, and never leaves this machine. It is not a signing identity — if it
# ever needs to be one, it belongs in the environment, not in this file.
ANDROID_RELEASE_KEYSTORE_PASS = "gdktest-release"
# `AndroidSDKManager::ANDROID_SDK_PACKAGES` (editor/export/android_sdk_manager.cpp:53-59) is exactly the list
# `_is_android_sdk_setup` walks before an export is allowed to start (ibid:713-723); naming the missing one here
# beats reading it out of a refused export.
ANDROID_SDK_PACKAGES = ("platform-tools", "build-tools/36.1.0", "platforms/android-36", "cmdline-tools/latest")
# What the exporter appends after the preset's own `command_line/extra_args` — `--xr_mode_regular`/`--xr-mode off`
# from the XR mode, `--fullscreen` from `screen/immersive_mode`, `--background_color #000000` from the preset color
# (export_plugin.cpp:3011-3057). Pinned because it is the price of the only channel an exported APK can carry a
# scene name through: the generated flags land *after* the user args, and `++` (main.cpp:2044) is what keeps them
# on the user side of the separator instead of being parsed as engine options.
ANDROID_GENERATED_CL_PARAMS = ["--xr_mode_regular", "--xr-mode", "off", "--fullscreen",
                               "--background_color", "#000000"]
# `assets/` entries that are not project content, so the cross-variant fold excludes them: the command line the
# export writes, and the two DEX baseline-profile files measured inside the official `android_release.apk` template
# (the debug template ships neither). Anything else under `assets/` is the project's own packed file.
ANDROID_NON_PROJECT_ASSETS = ("assets/_cl_", "assets/dexopt/")


def android_toolchain():
    """Check the external pieces by name, then hand back the `apksigner` this build can run."""
    if ANDROID_SDK.is_symlink() is False or ANDROID_SDK.resolve() != ANDROID_SDK_REAL.resolve():
        raise RuntimeError(f"{ANDROID_SDK} must be a symlink to {ANDROID_SDK_REAL}: the exporter reads the first "
                           "path from the editor settings and the command-line tools only work from the second")
    missing = [package for package in ANDROID_SDK_PACKAGES if not (ANDROID_SDK_REAL / package).is_dir()]
    for path, why in ((ANDROID_JDK / "bin/java", "the Java the SDK tools run on"),
                      (ANDROID_DEBUG_KEYSTORE, "the debug keystore the debug export signs with")):
        if not path.exists():
            missing.append(f"{path} ({why})")
    apksigner = ANDROID_SDK_REAL / ANDROID_SDK_PACKAGES[1] / "apksigner"
    if not apksigner.exists():
        missing.append(f"{apksigner} (apksigner, which signs and verifies the APK)")
    if missing:
        raise RuntimeError("Android toolchain is incomplete: " + ", ".join(missing)
                           + " — see README for the provisioning paths; nothing here edits the user's editor settings")
    return apksigner


def android_so_facts(path, name):
    """What the ELF itself says: architecture, DWARF, the entry symbol, and how much Kotlin survived linking.

    There is no `.note.gnu.build-id` in either variant (measured with `objdump -h`), so unlike the macOS chain —
    where `LC_UUID` ties a product to its build and a crash report to its `.dSYM` — file sha256 is the only identity
    an Android library can carry. The debug one keeps `.debug_info`/`.debug_line`; the release one keeps neither,
    which is the recorded gap in B6d's note, not a mistake in this batch.
    """
    header = execute(["/usr/bin/objdump", "-f", str(path)], name + "-format")
    arch = re.search(r"file format (\S+)", header)
    sections = re.findall(r"^\s*\d+\s+(\S+)", execute(["/usr/bin/objdump", "-h", str(path)], name + "-sections"),
                          re.MULTILINE)
    dynsym = execute(["/usr/bin/objdump", "-T", str(path)], name + "-dynsym")
    symtab = execute(["/usr/bin/objdump", "-t", str(path)], name + "-symtab")
    entry = re.search(r"^[ >]*\S*\s+\S+\s+\S+\s+\S+\s+\S+\s+game_library_init$", dynsym, re.MULTILINE)
    return {
        "path": str(path.relative_to(ROOT)),
        "sha256": digest(path),
        "bytes": path.stat().st_size,
        "file_format": arch.group(1) if arch else None,
        "sections": sections,
        "has_debug_info": ".debug_info" in sections,
        "has_build_id": ".note.gnu.build-id" in sections,
        "kfun_symbols": len(re.findall(r"\bkfun:", symtab)),
        "entry_symbol_in_dynsym": entry is not None,
    }


def build_android():
    """Deploy both Android variants and record the identity each one can carry into a product."""
    execute([str(BINDING / "gradlew"), "-p", str(BINDING), "--console=plain",
             "deployDebugAndroid", "deployReleaseAndroid"], "build-android", env=java_env(), timeout=1800)
    facts = {}
    for variant, built, deployed in (("debug", ANDROID_DEBUG_BUILT, ANDROID_DEPLOYED),
                                     ("release", ANDROID_RELEASE_BUILT, ANDROID_RELEASE_DEPLOYED)):
        if digest(built) != digest(deployed):
            raise RuntimeError(f"the deployed Android {variant} library differs from the one Gradle linked")
        facts[variant] = android_so_facts(deployed, "android-" + variant)
        item = facts[variant]
        if item["file_format"] != "elf64-littleaarch64":
            raise RuntimeError(f"the Android {variant} library is {item['file_format']}, not an arm64 ELF "
                               "the emulator's arm64-v8a image can load")
        if not item["entry_symbol_in_dynsym"]:
            raise RuntimeError(f"the Android {variant} library does not export `game_library_init` in .dynsym, "
                               "so the engine's dlopen + dlsym would find nothing")
        if item["has_build_id"]:
            raise RuntimeError("measured without a build-id note; the identity story below assumes sha256 is all "
                               "there is — if this changed, the attribution chain should use the note instead")
    want_dwarf = {"debug": True, "release": False}
    for variant, expected in want_dwarf.items():
        if facts[variant]["has_debug_info"] != expected:
            raise RuntimeError(f"the Android {variant} library's DWARF presence is "
                               f"{facts[variant]['has_debug_info']}, expected {expected}: which variant can be "
                               "symbolicated at all is decided here, so it is asserted rather than assumed")
    (LOGS / "deployment-android.json").write_text(json.dumps({
        "library": ANDROID_SO, "abi_dir": ANDROID_ABI_DIR,
        "sdk_path_read_by_exporter": str(ANDROID_SDK), "sdk_path_used_here": str(ANDROID_SDK_REAL),
        "variants": facts}, indent=2) + "\n")
    print("Android deployment verified:",
          ", ".join(f"{variant} {facts[variant]['sha256'][:16]} ({facts[variant]['bytes']:,} B, "
                    f"{facts[variant]['kfun_symbols']} kfun, DWARF={facts[variant]['has_debug_info']})"
                    for variant in ("debug", "release")))


def apk_entries(apk):
    """The APK as the device will see it: entry names with their storage, plus the command line baked into it."""
    with zipfile.ZipFile(apk) as archive:
        entries = {info.filename: {"compress_type": info.compress_type, "bytes": info.file_size,
                                   "crc": info.CRC} for info in archive.infolist()}
        raw = archive.read("assets/_cl_")
        so_bytes = archive.read(f"{ANDROID_ABI_DIR}/{ANDROID_SO}") if f"{ANDROID_ABI_DIR}/{ANDROID_SO}" in entries else None
    count = struct.unpack("<I", raw[:4])[0]
    position, params = 4, []
    for _ in range(count):
        length = struct.unpack("<I", raw[position:position + 4])[0]
        position += 4 + length
        params.append(raw[position - length:position].decode())
    if position != len(raw):
        raise RuntimeError(f"{apk} holds {len(raw) - position} trailing byte(s) after {count} command-line params")
    return entries, params, so_bytes


def apk_assets_digest(apk):
    """The project files the APK ships, folded into one hash — the Android stand-in for the macOS PCK compare.

    Android packs the project as loose `assets/…` entries instead of one `.pck`, so the fold has to say which of
    those entries are project content:

    * `assets/_cl_` is the command line the export itself writes (and carries a probe name), so it is compared
      separately rather than folded in.
    * `assets/dexopt/baseline.prof` and `.profm` are measured to come from the release *template*, not from us:
      `android_release.apk` already ships exactly those two entries and `android_debug.apk` ships neither, so
      leaving them in the fold would compare the template's Java layer and call it a project difference.

    Everything outside `assets/` is the Java/native layer — `classes*.dex` (13 in the debug template, 1 in the
    release one), `AndroidManifest.xml` (the `debuggable` flag), `META-INF/*` (the two signers alias differently)
    and `lib/arm64-v8a/libgodot_android.so` (the engine binary, a different build per variant). Those are exactly
    what the variant flag is allowed to change, which is why the macOS compare could hash one file and this one
    has to name the subset.
    """
    entries, _, _ = apk_entries(apk)
    project_assets = sorted(name for name in entries
                            if name.startswith("assets/") and not name.startswith(ANDROID_NON_PROJECT_ASSETS))
    if "assets/project.binary" not in project_assets:
        raise RuntimeError("the project-asset fold holds no project.binary, so a cross-variant hash of it would be "
                           "comparing an empty set")
    fold = hashlib.sha256()
    for name in project_assets:
        fold.update(name.encode() + b"\0" + str(entries[name]["bytes"]).encode()
                    + b"\0" + str(entries[name]["crc"]).encode() + b"\0")
    return fold.hexdigest(), len(project_assets)


def set_extra_args(preset, value):
    """Write one preset's `command_line/extra_args` and hand back the whole previous file text to restore."""
    path = PROJECT / "export_presets.cfg"
    original = path.read_text()
    header = re.search(r"^\[preset\.(\d+)\]\n\nname=\"" + re.escape(preset) + r"\"\n", original, re.MULTILINE)
    if header is None:
        raise RuntimeError(f"export_presets.cfg has no preset named {preset!r}")
    marker = "[preset." + header.group(1) + ".options]"
    if marker not in original:
        raise RuntimeError(f"{preset!r} has no {marker} section to write into")
    start = original.index(marker)
    end = original.find("\n[preset.", start + 1)
    end = len(original) if end < 0 else end
    block = original[start:end]
    line = re.compile(r"^command_line/extra_args=.*$", re.MULTILINE)
    if len(line.findall(block)) != 1:
        raise RuntimeError(f"{preset!r} does not carry exactly one command_line/extra_args row")
    path.write_text(original[:start] + line.sub('command_line/extra_args="' + value + '"', block) + original[end:])
    return original


def android_release_keystore():
    """Create the throwaway local test key the release template needs, with the same recipe as the debug one."""
    keytool = ANDROID_JDK / "bin/keytool"
    if ANDROID_RELEASE_KEYSTORE.exists():
        return
    ANDROID_RELEASE_KEYSTORE.parent.mkdir(parents=True, exist_ok=True)
    execute([str(keytool), "-genkey", "-keystore", str(ANDROID_RELEASE_KEYSTORE),
             "-storepass", ANDROID_RELEASE_KEYSTORE_PASS, "-alias", ANDROID_RELEASE_KEY_ALIAS,
             "-keypass", ANDROID_RELEASE_KEYSTORE_PASS, "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000",
             "-dname", "cn=Godot Kotlin test release, ou=Godot Kotlin, o=local, c=NL"],
            "android-release-keystore")


def apk_signer_identity(apksigner, apk, name):
    # `apksigner` is a shell launcher that looks for `java` on `PATH`, and on this machine there is no system
    # runtime — the JDK the SDK tools use is the one Godot's editor settings name (`java-sdk-17`). Godot's own
    # export run finds it through that setting, so only this direct call has to say it out loud.
    env = java_env()
    env["JAVA_HOME"] = str(ANDROID_JDK.resolve())
    env["PATH"] = env["JAVA_HOME"] + "/bin:" + env.get("PATH", "")
    report = execute([str(apksigner), "verify", "--print-certs", str(apk)], name, env=env)
    # Measured against logs/development/android-signed.log: apksigner 36.1.0 prints
    # `Signer #1 certificate SHA-256 digest: c676…`, which is neither of the `Certificate #0 …fingerprint` forms
    # other releases of the tool use. Both shapes are accepted and the line that matched is recorded, so a future
    # SDK that changes the wording fails the run with the report still in hand rather than silently matching nothing.
    fingerprints = re.findall(r"(Signer #\d+ certificate SHA-256 digest|Certificate #\d+ SHA-256 fingerprint|"
                              r"SHA-256 fingerprint of file.*?): ([0-9a-f]{64})", report)
    if not fingerprints:
        raise RuntimeError(f"apksigner printed no certificate fingerprint; see {LOGS / (name + '.log')}")
    dn = re.search(r"Signer #\d+ certificate DN: (.+)", report)
    return fingerprints[0][1], (dn.group(1).strip() if dn else "DN line not printed")


def android_broken_apk(release):
    """The negative product of one variant, kept on disk so `android_emulator.py` can install it.

    Per variant because both full exports write here, and the device has to know which library name each one is
    missing: the debug product points at `bin/debug/…`, the release one at `bin/release/…`.
    """
    return ANDROID_BROKEN_APK / ("release.apk" if release else "debug.apk")


def export_android(release=False, probe=None, apk=None, summary_name=None, negative=True, acceptance_exit=True):
    """Export one Android variant and assert what the APK really contains.

    The shape follows `export_macos`: a negative pass while a broken product costs nothing to overwrite, then the
    real export, then the content compares. What does not carry over is identity — an Android `.so` has no build-id
    and no `.ips`-style crash channel, so the product is pinned to its build by the sha256 of the bytes packed into
    `lib/arm64-v8a/`, and the scene ledger runs on the device (`android_emulator.py`), not here.

    `negative=False` is for the per-scene exports `android_emulator.py` runs once per `PROBES` entry: the broken
    APK they would rewrite is the same artifact each time, so re-exporting it would cost seconds and prove nothing
    the first run did not. The full pass still runs for the variant products.

    `acceptance_exit=False` leaves the driver running after it prints its verdict — the shape the GUI screenshot
    pass needs, since a product that quits itself has no frame to capture.
    """
    preset = ANDROID_RELEASE_PRESET if release else ANDROID_PRESET
    # Absolute because the record reads the product back from this path, and `str(broken_apk.absolute())`
    # is what the engine's positional argument needs; `resolve()` would fold away a symlinked build directory.
    product = Path(apk).absolute() if apk else (ANDROID_RELEASE_APK if release else ANDROID_APK)
    broken_apk = android_broken_apk(release)
    template = TEMPLATE_DIR / ("android_release.apk" if release else "android_debug.apk")
    if not template.exists():
        raise RuntimeError(f"Android template missing at {template}; it comes out of the same official TPZ as the "
                           "iOS and macOS ones — see logs/development/ios-template-source.json")
    apksigner = android_toolchain()
    entry_dir = "bin/release" if release else "bin/debug"
    deployed = ANDROID_RELEASE_DEPLOYED if release else ANDROID_DEPLOYED
    deployment = json.loads((LOGS / "deployment-android.json").read_text())["variants"]
    # The product must pack the library `build_android()` recorded, not merely the file that happens to sit in the
    # entry directory — an Android `.so` has no build-id to recover the link with after the fact.
    variant = "release" if release else "debug"
    if digest(deployed) != deployment[variant]["sha256"]:
        raise RuntimeError(f"the deployed {entry_dir} library hashes {digest(deployed)[:16]} but "
                           "logs/development/deployment-android.json recorded "
                           f"{deployment[variant]['sha256'][:16]}: run build-android first, or this product would "
                           "ship a library no build was verified against")
    variant_flag = "--export-release" if release else "--export-debug"
    tag = "android-release" if release else "android"
    cl_params = (["++", "--acceptance-exit"] if acceptance_exit else ["++"]) + \
        ([f"--probe={probe}"] if probe else [])
    extra_args = " ".join(cl_params)
    env = os.environ.copy()
    if release:
        android_release_keystore()
        env["GODOT_ANDROID_KEYSTORE_RELEASE_PATH"] = str(ANDROID_RELEASE_KEYSTORE)
        env["GODOT_ANDROID_KEYSTORE_RELEASE_USER"] = ANDROID_RELEASE_KEY_ALIAS
        env["GODOT_ANDROID_KEYSTORE_RELEASE_PASSWORD"] = ANDROID_RELEASE_KEYSTORE_PASS

    # The two Android presets must differ in nothing but name and output path, or "the release package carries no
    # source" would be a property of one file rather than of the variant. `extra_args` is written per export below,
    # so the compare runs against the committed text before any mutation.
    text = (PROJECT / "export_presets.cfg").read_text()
    sections = re.split(r"^\[(preset\.\d+(?:\.options)?)\]\s*\n", text, flags=re.MULTILINE)[1:]
    docs = {name: dict(line.split("=", 1) for line in block.strip().splitlines() if "=" in line)
            for name, block in zip(sections[::2], sections[1::2])}
    pairs = [(name, doc) for name, doc in docs.items()
             if not name.endswith(".options") and doc.get("platform") == '"Android"']
    if len(pairs) != 2:
        raise RuntimeError(f"expected the two Android presets, found {[doc.get('name') for _, doc in pairs]}")
    by_name = {doc.get("name"): doc for _, doc in pairs}
    debug_doc = by_name.get(f'"{ANDROID_PRESET}"')
    release_doc = by_name.get(f'"{ANDROID_RELEASE_PRESET}"')
    if debug_doc is None or release_doc is None:
        raise RuntimeError(f"the Android presets are named {sorted(by_name)}, expected {ANDROID_PRESET!r} and "
                           f"{ANDROID_RELEASE_PRESET!r}")
    drift = sorted(key for key in set(debug_doc) | set(release_doc)
                   if key not in {"name", "export_path"} and debug_doc.get(key) != release_doc.get(key))
    if drift:
        raise RuntimeError("the Android presets differ outside name/export_path: "
                           + ", ".join(f"{key}: {debug_doc.get(key)!r} vs {release_doc.get(key)!r}" for key in drift))

    # Negative pass: with the manifest row pointing at a library that is not on disk, `save_apk_so` reads the file
    # through `FileAccess::get_file_as_bytes` (which prints "Can't open file from path" and hands back an empty
    # array), stores that empty array under the sabotaged name and returns OK — so the export exits 0 and only the
    # log and the entry list say what happened. That is the same class of negative B6c recorded for macOS, and the
    # APK is kept for `android_emulator.py` to run: the device log is the only place this one can be seen whole.
    manifest = PROJECT / "addons/godot-kotlin/godot_kotlin.gdextension"
    original_manifest = manifest.read_bytes()
    sabotaged = original_manifest.replace(f"{entry_dir}/{ANDROID_SO}".encode(),
                                          f"{entry_dir}/libNOT_BUILT_kotlin_binding.so".encode())
    if sabotaged == original_manifest:
        raise RuntimeError("the negative pass cannot point the manifest at a library that is not there")
    broken_log = LOGS / (tag + "-export-without-library.log")
    if negative:
        try:
            manifest.write_bytes(sabotaged)
            if broken_apk.exists():
                broken_apk.unlink()
            broken_apk.parent.mkdir(parents=True, exist_ok=True)
            broken = execute([str(ENGINE), "--headless", "--path", str(PROJECT), variant_flag, preset,
                              str(broken_apk.absolute())], tag + "-export-without-library",
                             env=env, timeout=900)
            if not any("Can't open file from path" in line and entry_dir in line and "libNOT_BUILT" in line
                       for line in export_log_errors(broken)):
                raise RuntimeError(f"the sabotaged {preset!r} export produced no diagnostic naming "
                                   f"{entry_dir}/libNOT_BUILT…, so the exporter would have packed a project whose "
                                   "extension it never read")
            broken_entries, _, _ = apk_entries(broken_apk)
            if f"{ANDROID_ABI_DIR}/{ANDROID_SO}" in broken_entries:
                raise RuntimeError("the sabotaged export shipped a library the manifest never named")
            empty = broken_entries.get(f"{ANDROID_ABI_DIR}/libNOT_BUILT_kotlin_binding.so")
            if empty is None or empty["bytes"] != 0:
                raise RuntimeError(f"the sabotaged export does not hold the 0-byte {ANDROID_ABI_DIR}/libNOT_BUILT… "
                                   f"entry the engine writes when the read fails: {empty}")
            print(f"{tag} export negative pass: exit 0, the packed library is a 0-byte stand-in and the log names it "
                  f"-> {broken_log.relative_to(ROOT)}")
        finally:
            manifest.write_bytes(original_manifest)
    elif not broken_apk.exists():
        raise RuntimeError(f"{broken_apk.relative_to(ROOT)} is missing, so this run would record a negative "
                           "artifact that does not exist — run the variant export (negative=True) first")

    if product.exists():
        product.unlink()  # An APK from an earlier build must not be able to satisfy this one's assertions.
    product.parent.mkdir(parents=True, exist_ok=True)
    committed = set_extra_args(preset, extra_args)
    try:
        output = execute([str(ENGINE), "--headless", "--path", str(PROJECT), variant_flag, preset,
                          str(product.absolute())], tag + ("-probe-" + probe if probe else "-export"),
                         env=env, timeout=900)
    finally:
        (PROJECT / "export_presets.cfg").write_text(committed)
    reported = export_log_errors(output)
    if reported:
        raise RuntimeError(f"{preset!r} export printed {len(reported)} diagnostic(s), first: {reported[0]!r}")

    entries, params, packed_so = apk_entries(product)
    if params != cl_params + ANDROID_GENERATED_CL_PARAMS:
        raise RuntimeError(f"assets/_cl_ decoded to {params}, expected {extra_args!r} followed by the engine's own "
                           f"{ANDROID_GENERATED_CL_PARAMS}")
    if ANDROID_ABI_DIR + "/" + ANDROID_SO not in entries:
        raise RuntimeError(f"no {ANDROID_ABI_DIR}/{ANDROID_SO} in the APK: the variant flag did not select "
                           f"{entry_dir}, or the manifest row names another file")
    packed = entries[f"{ANDROID_ABI_DIR}/{ANDROID_SO}"]
    if packed["bytes"] != deployed.stat().st_size or hashlib.sha256(packed_so).hexdigest() != digest(deployed):
        raise RuntimeError(f"the packed library is {packed['bytes']} B / {hashlib.sha256(packed_so).hexdigest()[:16]}"
                           f" but the deployed {entry_dir} one is {deployed.stat().st_size} B / "
                           f"{digest(deployed)[:16]}: the product does not carry the library this build verified")
    if packed["compress_type"] != 0:
        raise RuntimeError("the library is compressed in the APK; `save_apk_so` stores it with Z_NO_COMPRESSION so "
                           "the linker can map it straight out of the archive")
    if f"{ANDROID_ABI_DIR}/libgodot_android.so" not in entries:
        raise RuntimeError("the template's own engine library is gone — the extension must be added next to it, "
                           "not in place of it")
    if "assets/project.binary" not in entries:
        raise RuntimeError("the APK holds no project.binary, so the product is not a packed project")
    if not [name for name in entries if name.endswith(".gdc")]:
        raise RuntimeError("no compiled GDScript in the APK, so the scene driver this run depends on was not packed")
    shipped_sources = sorted(path.name for path in (PROJECT / "scripts").glob("*.kt"))
    packed_sources = sorted(name for name in entries if name.endswith(".kt"))
    if packed_sources:
        raise RuntimeError(f"the APK still stores {len(packed_sources)} Kotlin source(s), first {packed_sources[0]}")
    if not shipped_sources:
        raise RuntimeError("the project deployed no .kt at all, so an empty source scan would prove nothing")
    fingerprint, signer_dn = apk_signer_identity(apksigner, product,
                                                 tag + ("-probe-" + probe if probe else "") + "-signed")

    other_name = "android-export.json" if release else "android-release-export.json"
    other_summary = LOGS / other_name
    other = json.loads(other_summary.read_text()) if other_summary.exists() else {}
    state = project_state()
    cross = "both variants exported from the current build and the current project"
    if other:
        stale = []
        if other.get("project_state") != state:
            stale.append(f"project {other.get('project_state', 'unrecorded')[:16]} against a current {state[:16]}")
        if other.get("deployed_so_sha256") != deployment["release" if not release else "debug"]["sha256"]:
            stale.append("its library deployment is no longer the deployed one")
        if stale:
            cross = "skipped: " + ", ".join(stale) + " — re-export both variants after touching a source"
            print(f"NOTE: Android cross-variant checks {cross}")
            other = {}
    assets_digest, asset_count = apk_assets_digest(product)
    if other.get("assets_sha256") is not None and other["assets_sha256"] != assets_digest:
        raise RuntimeError(f"the {preset!r} project assets hash {assets_digest[:16]} but the other variant's is "
                           f"{other['assets_sha256'][:16]}: the variant flag selects a template and a library entry, "
                           "not a different file list")
    if other.get("signer_fingerprint") == fingerprint:
        raise RuntimeError("both variants signed with the same key, so the release export silently fell back to the "
                           "debug keystore")

    record = {
        "preset": preset,
        "template_apk_sha256": digest(template),
        "template_tpz_sha256": json.loads((LOGS / "ios-template-source.json").read_text())["sha256"],
        "apk": str(product.relative_to(ROOT)),
        "apk_bytes": product.stat().st_size,
        "apk_sha256": digest(product),
        "project_state": state,
        "probe": probe,
        "extra_args": extra_args,
        "acceptance_exit": acceptance_exit,
        "command_line_params": params,
        "deployed_so_sha256": digest(deployed),
        "packed_so_bytes": packed["bytes"],
        "packed_so_sha256": hashlib.sha256(packed_so).hexdigest(),
        "library_is_build_id_free": True,
        "assets_sha256": assets_digest,
        "asset_entries": asset_count,
        "packed_script_sources": packed_sources,
        "deployed_script_sources": len(shipped_sources),
        "signer_fingerprint": fingerprint,
        "signer_dn": signer_dn,
        "other_variant_signer_fingerprint": other.get("signer_fingerprint"),
        "other_variant_assets_sha256": other.get("assets_sha256"),
        "cross_variant_checks": cross,
        "negative_apk": str(broken_apk.relative_to(ROOT)),
        "negative_pass_ran": negative,
        "export_without_library_log": f"logs/development/{tag}-export-without-library.log",
    }
    summary = LOGS / (summary_name or (tag + ("-probe-" + probe if probe else "-export") + ".json"))
    summary.write_text(json.dumps(record, indent=2) + "\n")
    if probe is None:
        print(f"android {'release' if release else 'debug'} product: {product.name} {record['apk_bytes']:,} B packs "
              f"{ANDROID_ABI_DIR}/{ANDROID_SO} at {record['packed_so_bytes']:,} B (sha "
              f"{record['packed_so_sha256'][:16]}, stored uncompressed), {asset_count} asset entries, no "
              f"{len(shipped_sources)}-file Kotlin source set, signed with {fingerprint[:16]} -> "
              f"{summary.relative_to(ROOT)}")
    return record


TOOLS_LOCK = ROOT / "tools.lock.json"
TEMPLATES_DIR = Path.home() / "Library/Application Support/Godot/export_templates/4.8.beta3"


def find_locked_archives(source, lock):
    """Resolve the local archives by pinned size and digest, without unpacking them."""
    found = {}
    candidates = None

    def matches(path, item):
        if path.is_symlink() or not path.is_file() or path.stat().st_size != item["size"]:
            return False
        sha256 = hashlib.sha256()
        with path.open("rb") as archive:
            for block in iter(lambda: archive.read(1 << 20), b""):
                sha256.update(block)
        return sha256.hexdigest() == item["sha256"]

    for key, item in lock["required"].items():
        expected = source / item["name"]
        if matches(expected, item):
            found[key] = expected
            continue
        if candidates is None:
            candidates = sorted(source.rglob("*"))
        match = next((path for path in candidates if path != expected and matches(path, item)), None)
        if match is None:
            raise RuntimeError(f"setup: no file in {source} matches {item['name']} (sha256 {item['sha256'][:16]}…); "
                               f"download it from {item['url']}")
        found[key] = match
    return found


def setup(source_dir):
    """P5-4: populate tools/ in a fresh checkout from archives in `source_dir`, verified against tools.lock.json.

    Files are matched by size and SHA-256, not by name (a download may be renamed). The editor zip is unpacked to
    tools/Godot.app; the export-template archive is copied to tools/ and the macOS template is installed where the
    editor looks for it (only the files the desktop pipeline uses; an installed copy is kept if it is byte-identical).
    """
    import zipfile
    lock = json.loads(TOOLS_LOCK.read_text())
    source = Path(source_dir).expanduser().resolve()
    TOOLS = ROOT / "tools"
    TOOLS.mkdir(exist_ok=True)
    found = find_locked_archives(source, lock)
    editor = TOOLS / "Godot.app"
    if not editor.exists():
        with zipfile.ZipFile(found["editor"]) as archive:
            archive.extractall(TOOLS)
        # zipfile drops the executable bit; restore it on the bundle's binaries
        for binary in (editor / "Contents/MacOS").iterdir():
            binary.chmod(0o755)
    subprocess.run(["codesign", "--verify", "--deep", "--strict", str(editor)], check=True, capture_output=True)
    tpz = TOOLS / lock["required"]["export_templates"]["name"]
    if not tpz.exists() or digest(tpz) != lock["required"]["export_templates"]["sha256"]:
        shutil.copyfile(found["export_templates"], tpz)
    TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
    installed = []
    with zipfile.ZipFile(tpz) as archive:
        for name in ("templates/version.txt", "templates/macos.zip"):
            data = archive.read(name)
            target = TEMPLATES_DIR / name.split("/", 1)[1]
            if not target.exists() or target.read_bytes() != data:
                target.write_bytes(data)
                installed.append(target.name)
    summary = {"editor": str(editor), "editor_zip_sha256": lock["required"]["editor"]["sha256"],
               "templates_dir": str(TEMPLATES_DIR), "templates_written": installed,
               "version": (TEMPLATES_DIR / "version.txt").read_text().strip()}
    LOGS.mkdir(parents=True, exist_ok=True)
    (LOGS / "setup.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"setup: Godot.app (codesign ok), templates {summary['version']} at {TEMPLATES_DIR} "
          f"(written: {installed or 'already identical'})")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("setup", "build", "build-staged", "build-release", "run", "preview", "editor", "check",
                                            "verify-failure", "verify-rebuild", "verify-editor-rebuild", "verify-path-lifecycle", "verify-editor-workflow", "verify-editor-gui", "verify-editor-hot-reload", "verify-debugger-break", "verify-debugger-lazy", "verify-debugger-try-continuations", "verify-owner-debug", "verify-editor-debug-panel", "verify-editor-breakpoint-gutter", "verify-editor-headless-breakpoints", "verify-native-only", "verify-scene-uids", "verify-macos-app", "verify-editor-opener", "verify-native-menu", "verify-editor-plugin", "verify-editor-pipeline", "verify-editor-gizmo", "verify-editor-debugger", "verify-editor-translation", "verify-editor-import-presets", "verify-editor-scene-importer", "verify-editor-converter", "verify-editor-post-import", "verify-editor-post-import-script", "verify-editor-context-menu", "verify-editor-syntax-highlighting", "verify-editor-script", "verify-editor-build", "verify-editor-loop", "verify-editor-new-script", "verify-ide-debug",
                                            "export-linux", "export-linux-release", "export-windows", "export-windows-release",
                                            "verify-deploy-transaction", "verify-coverage", "verify-virtual-census",
                                            "verify-editor", "verify-generator", "export-macos",
                                            "export-macos-release", "symbolicate", "build-android",
                                            "export-android", "export-android-release"))
    parser.add_argument("--from", dest="source", help="setup: directory holding the archives tools.lock.json pins")
    parser.add_argument("--headless", action="store_true", help="check: omit window-only probes without opening a window")
    parser.add_argument("--editor-compilation", help="editor: select a macOS Kotlin compilation for the project model")
    args = parser.parse_args()
    if args.editor_compilation is not None and args.command != "editor":
        parser.error("--editor-compilation is supported by editor")
    if args.headless and args.command not in ("check", "editor"):
        parser.error("--headless is supported by check and editor")
    if args.command == "setup":
        setup(args.source or (ROOT / "tools"))
        return
    if args.command == "build-staged":
        # The editor-open path: publish the new library through a rename so a resident Godot keeps the image it
        # mapped. It does the same two Gradle tasks the Copy task does and then moves the result into place.
        build(staged=True)
        return
    if args.command == "verify-editor-headless-breakpoints":
        verify_editor_headless_breakpoints()
        return
    # The debug variant first, always: the scenes run from the source project, and the source project — including
    # the reference smoke run inside an export — is the one the editor loads, which selects `macos.debug.arm64`.
    build()
    if args.command == "build-release":
        build(release=True)
    elif args.command == "run":
        run_scene("automatic_loader", "automatic-loader", expected="AUTOMATIC_LOADER_RESULT failures=0")
    elif args.command == "preview":
        subprocess.run([str(ENGINE), "--path", str(PROJECT), "res://scene/preview.tscn"], check=True)
    elif args.command == "editor":
        compilation = [f"-Pgodot.editorCompilation={args.editor_compilation}"] if args.editor_compilation else []
        execute([str(BINDING / "gradlew"), "-p", str(BINDING), "--offline", "--console=plain", *compilation,
                 "writeEditorCompletionSourceRoots", "writeEditorCompletionDependencyAttachments"],
                "editor-project-model", env=java_env(), timeout=GRADLE_TIMEOUT)
        headless = ["--headless"] if args.headless else []
        subprocess.run([str(ENGINE), "--editor", *headless, "--path", str(PROJECT)], env=editor_environment(), check=True)
    elif args.command == "verify-editor-workflow":
        verify_editor_workflow()
    elif args.command == "verify-editor-gui":
        verify_editor_gui()
    elif args.command == "verify-editor-hot-reload":
        verify_editor_hot_reload()
    elif args.command == "verify-debugger-try-continuations":
        verify_debugger_try_continuations()
    elif args.command == "verify-debugger-lazy":
        verify_debugger_lazy()
    elif args.command == "verify-debugger-break":
        verify_debugger_break()
    elif args.command == "verify-owner-debug":
        verify_owner_debug()
    elif args.command == "verify-editor-debug-panel":
        verify_editor_debug_panel()
    elif args.command == "verify-editor-breakpoint-gutter":
        verify_editor_breakpoint_gutter()
    elif args.command == "verify-native-only":
        verify_native_only()
    elif args.command == "verify-scene-uids":
        verify_scene_uids()
    elif args.command == "verify-macos-app":
        verify_macos_app()
    elif args.command == "verify-editor-opener":
        verify_editor_opener()
    elif args.command == "verify-native-menu":
        verify_native_menu()
    elif args.command == "verify-editor-plugin":
        verify_editor_plugin()
    elif args.command == "verify-editor-pipeline":
        verify_editor_pipeline()
    elif args.command == "verify-editor-gizmo":
        verify_editor_gizmo()
    elif args.command == "verify-editor-debugger":
        verify_editor_debugger()
    elif args.command == "verify-editor-translation":
        verify_editor_translation()
    elif args.command == "verify-editor-import-presets":
        verify_editor_import_presets()
    elif args.command == "verify-editor-scene-importer":
        verify_editor_scene_importer()
    elif args.command == "verify-editor-converter":
        verify_editor_converter()
    elif args.command == "verify-editor-post-import":
        verify_editor_post_import()
    elif args.command == "verify-editor-post-import-script":
        verify_editor_post_import_script()
    elif args.command == "verify-editor-context-menu":
        verify_editor_context_menu()
    elif args.command == "verify-editor-syntax-highlighting":
        verify_editor_syntax_highlighting()
    elif args.command == "verify-editor-script":
        verify_editor_script()
    elif args.command == "verify-editor-build":
        verify_editor_build()
    elif args.command == "verify-editor-loop":
        verify_editor_loop()
    elif args.command == "verify-editor-new-script":
        verify_editor_new_script()
    elif args.command == "verify-ide-debug":
        verify_ide_debug()
    elif args.command in ("export-linux", "export-linux-release", "export-windows", "export-windows-release"):
        export_desktop(args.command.split("-")[1], release=args.command.endswith("-release"))
    elif args.command == "verify-path-lifecycle":
        verify_path_lifecycle()
    elif args.command == "verify-failure":
        verify_failed_build()
        verify_failed_build(type_error=True)
    elif args.command == "verify-rebuild":
        verify_rebuild()
    elif args.command == "verify-editor-rebuild":
        verify_editor_rebuild()
    elif args.command == "verify-deploy-transaction":
        verify_deploy_transaction()
    elif args.command == "verify-coverage":
        verify_coverage()
    elif args.command == "verify-virtual-census":
        verify_virtual_census()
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
    elif args.command == "build-android":
        build_android()
    elif args.command == "export-android":
        build_android()
        export_android()
    elif args.command == "export-android-release":
        build_android()
        export_android(release=True)
    elif args.command == "check":
        refresh_global_classes()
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
        run_scene("reload_limit_probe", "reload-limit-probe", expected="RELOAD_LIMIT_RESULT failures=0")
        run_scene("physics_virtuals_probe", "physics-virtuals-probe", expected="PHYSICS_VIRTUALS_RESULT failures=0")
        # P5-306 (matrix 1.15): resource & translation virtuals through ResourceLoader/ResourceSaver/TranslationServer.
        run_scene("resource_virtuals_probe", "resource-virtuals-probe", expected="RESOURCE_VIRTUALS_RESULT failures=0", error_lines=0)
        run_scene("mixer_post_process_probe", "mixer-post-process-probe", expected="MIXER_POST_PROCESS_RESULT failures=0", error_lines=0)
        run_scene("window_minimum_probe", "window-minimum-probe", expected="WINDOW_MINIMUM_RESULT failures=0", error_lines=0)
        run_scene("nullable_ulong_probe", "nullable-ulong-probe", expected="NULLABLE_ULONG_RESULT failures=0", error_lines=12)
        # P5-344 (matrix 1.15): custom Mesh/Texture2D virtuals through get_aabb/get_faces/generate_triangle_mesh/
        # create_trimesh_shape/surface_*_material/MeshInstance3D/ImporterMesh.from_mesh/CanvasItem draw/TextureRect.
        run_scene("mesh_texture_virtuals_probe", "mesh-texture-virtuals-probe", expected="MESH_TEXTURE_VIRTUALS_RESULT failures=0", error_lines=6)
        verify_texture_volume()
        verify_gltf_node_export()
        verify_gltf_document_extras()
        verify_gltf_animation_pointer()
        verify_gltf_image_decoder()
        verify_gltf_image_export()
        verify_game_control_tooltip()
        verify_gltf_scene_node()
        verify_gltf_import_policy()
        verify_gltf_export_conversion()
        verify_gltf_node_injection()
        print(execute([sys.executable, str(ROOT / "parity/gridmap_resource_rows.py"),
                       "--evidence", str(LOGS / "gridmap-resource-rows.json")],
                      "gridmap-resource-rows-gate", timeout=45).strip())
        verify_astar3d()
        verify_astar2d_routes()
        verify_export_preset_options()
        verify_tile_runtime()
        verify_audio_playlist_metadata()
        verify_wav_import()
        verify_font_metrics_text_server()
        verify_mesh_blend_shapes()
        verify_locale_text_server()
        verify_camera_feed()
        verify_double_row_arrays()
        verify_float32_rows()
        verify_int32_rows()
        verify_unsigned_boolean_rows()
        verify_unsigned_string_rows()
        verify_unsigned_integral_rows()
        verify_unsigned_narrow_rows()
        verify_unsigned_enum_rows()
        verify_keyed_ulong_rows()
        verify_ulong_rows()
        verify_ulong_key_rows()
        verify_nullable_ulong_rows()
        verify_outline_rows()
        verify_visual_shader_code()
        verify_visual_shader_hooks()
        verify_packed_file_variants()
        verify_file_dictionary_keys()
        verify_file_dictionary_types()
        verify_file_name_path_keys()
        verify_file_integral_keys()
        verify_stream_packet_variants()
        verify_owned_metadata()
        verify_callable_result_value()
        verify_animation_track_values()
        verify_named_2d_paths()
        verify_grouped_3d_paths()
        verify_grouped_palettes()
        verify_grouped_geometry()
        verify_grouped_animation_samples()
        verify_grouped_integer_rows()
        verify_grouped_binary_chunks()
        verify_grouped_translation_rows()
        verify_named_mesh_indices()
        verify_named_mesh_tangents()
        verify_named_astar_routes()
        verify_named_translation_rows()
        verify_named_animation_samples()
        verify_projected_obstructions()
        verify_projected_obstructions_3d()
        verify_navigation_path_snapshots()
        verify_node_child_options()
        verify_rpc_payload()
        verify_physics_shape_snapshots()
        verify_physics_ray_snapshots()
        verify_physics_motion_snapshots()
        verify_physics_contact_snapshots()
        verify_physics_body_motion_snapshots()
        verify_packed_byte_rows()
        verify_double_row_maps()
        for key_mode in ("int8", "uint8", "int16", "uint16", "int32", "uint32"):
            verify_narrow_row_keys(key_mode)
        for mode in ("int8", "uint8", "int16", "uint16", "int32", "uint32"):
            verify_integer_row_maps(mode)
        for bits in (8, 16):
            verify_narrow_row_map_inspector(bits)
        verify_nested_int64_map()
        verify_nested_int64_map_inspector()
        verify_nested_int64_map_storage()
        # P5-345 (matrix 1.15): TextEdit's `_handle_unicode_input` through both key routes and its five actions
        # through the virtual-first public entries, SyntaxHighlighter's three virtuals through the cache, attach,
        # lines_edited_from and clear paths — answered, renamed, and compared across the GDScript/Kotlin channels.
        run_scene("gui_callback_virtuals_probe", "gui-callback-virtuals-probe", expected="GUI_CALLBACK_VIRTUALS_RESULT failures=0", error_lines=0)
        # P5-346b (matrix 1.15): CodeEdit's completion trio through the engine entries that only run when nothing
        # answers — request suppression and the signal, the seven-key candidate Dictionary both ways (order authoritative,
        # empty answer cancelling), the confirm behind its editable/active guard — answered, renamed, cross-channel, and
        # with the object-valued `default_value` refusal read out of the ledger.
        run_scene("code_completion_virtuals_probe", "code-completion-virtuals-probe", expected="CODE_COMPLETION_RESULT failures=0", error_lines=0)
        # P5-347a (matrix 1.5): AnimationNode's parameter virtuals, all read back through the AnimationTree hub that asks
        # them — the six-key records the hub keys at `parameters/custom/<name>`, the three timing parameters the engine
        # appends itself, the defaults it answers for four of the eight before the virtual runs, the read-only takeover
        # that only works one way and only inside the tree, and `_has_filter` hiding two of the node's own properties.
        # Answered, unbound, cross-channel, plus the four refusals of this binding's own writer against the same answers
        # reaching the engine from GDScript.
        run_scene("animation_node_virtuals_probe", "animation-node-virtuals-probe", expected="ANIMATION_NODE_VIRTUALS_RESULT failures=0", error_lines=0)
        # P5-347b (matrix 1.5): AnimationNode._get_child_nodes, the fifth virtual of the same class and the only one whose
        # answer the hub *walks* (animation_tree.cpp:96-105 -> :857 -> :865-867) instead of reading. The cells are the four
        # consequences of that: the pair order is the listing order, one rebuild asks a reached node for its parameter list
        # twice (:840 and :903) while its child table is asked once, a name that collides with another child hands the
        # second ask to whichever node wrote the path last (:824), and a rename re-keys and rebuilds from inside the signal
        # (:779-798) before `_tree_changed` defers a third sweep (:760-767). Value refusals stay Kotlin-only because a null
        # child hits `ERR_FAIL_COND` (:818) and would print.
        run_scene("animation_node_children_probe", "animation-node-children-probe", expected="ANIMATION_NODE_CHILDREN_RESULT failures=0", error_lines=1)
        # P5-349 (matrix 1.5): the four `SkeletonModifier3D` virtuals, driven entirely by `Skeleton3D`'s own modifier
        # pass — the accumulated-and-then-eaten delta (:475 vs :1275-1276), the once-per-frame notify cap (:1020-1022),
        # the `(0, sk)`/`(sk, sk)`/`(sk, null)`/`(null, sk)` shapes of `_skeleton_changed` and the one of them that
        # skips `_validate_bone_names` (skeleton_modifier_3d.cpp:67-72), the direct-children-only walk (:1229-1233),
        # `modification_processed` against `skeleton_updated` as the only script-visible trace that a bone was written
        # before :455-458 restored it, the two callback modes that install the advance (:463-468), and the two shapes
        # of refusal the ledger separates: an absent name (miss line) and a present name of the wrong arity (no miss
        # line, no argument read), with the deprecated `GDVIRTUAL0` answer reaching the bone through :139 in every
        # ordinary build.
        run_scene("skeleton_modifier_probe", "skeleton-modifier-probe", expected="SKELETON_MODIFIER_RESULT failures=0", error_lines=0)
        run_scene("boolean_choice_probe", "boolean-choice-probe", expected="BOOLEAN_CHOICE_RESULT failures=0", error_lines=0)
        run_scene("animation_node_walk_probe", "animation-node-walk-probe", expected="ANIMATION_NODE_WALK_RESULT failures=0", error_lines=0)
        run_scene("logger_virtuals_probe", "logger-virtuals-probe", expected="LOGGER_VIRTUALS_RESULT failures=0", error_lines=0)
        run_scene("video_stream_virtuals_probe", "video-stream-virtuals-probe", expected="VIDEO_STREAM_VIRTUALS_RESULT failures=0", error_lines=0)
        run_scene("audio_stream_virtuals_probe", "audio-stream-virtuals-probe", expected="AUDIO_STREAM_VIRTUALS_RESULT failures=0", error_lines=0)
        verify_main_loop_virtuals()
        execute([sys.executable, "parity/script_profiler.py", "--skip-build"], "script-profiler-check", timeout=120)
        print("script-profiler: passed")
        verify_native_extension_coexistence()
        # P5-160 (matrix 1.15): StyleBox drawing, RichTextEffect per glyph, cursor shape, SubViewportContainer gating,
        # an AnimationRootNode processed by an AnimationTree — each through its engine caller.
        run_scene("extension_virtuals_probe", "extension-virtuals-probe", expected="EXTENSION_RESULT failures=0", error_lines=153)
        print(execute([sys.executable, str(ROOT / "parity/stylebox-draw-rect/run.py"),
                       "--engine", str(ENGINE), "--project", str(PROJECT),
                       "--log", str(LOGS / "stylebox-draw-rect-kotlin.log")],
                      "stylebox-draw-rect-driver", timeout=100).strip())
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
        # B7b: the debugger protocol. Six cases — an empty stack, one frame with truthful `file:line` plus its
        # locals and members, a re-entrant pair in the right order, a worker thread that must see none of the main
        # thread's frames, the engine's own error-print path, and a body that throws. `validate_scene_output` adds
        # the half the driver cannot see: the Kotlin backtrace the engine printed under case E's error line.
        run_scene("debugger_probe", "debugger-probe", expected="DEBUGGER_RESULT failures=0")
        verify_debugger_lazy()
        verify_debugger_try_continuations()
        run_scene("math_probe", "math-probe", expected="MATH_RESULT failures=0")
        # The game paths run several hundred real frames (physics, animation, audio teardown, the 3D fall), so the
        # watchdog sits above them; the scene quits itself through probe_result.finish long before it.
        run_scene("game_probe", "game-probe", expected="GAME_RESULT failures=0", quit_after=3000)
        run_scene("scene_change_probe", "scene-change", expected="SCENE_CHANGE_RESULT failures=0")
        run_scene("base_probe", "base-probe", expected="BASE_RESULT failures=0")
        run_scene("thread_signal_probe", "thread-signal-probe", expected="THREAD_SIGNAL_RESULT failures=0")
        run_scene("lifecycle_probe", "lifecycle-probe", expected="LIFECYCLE_RESULT failures=0")
        run_scene("container_export_probe", "container-export-probe", expected="CONTAINER_EXPORT_RESULT failures=0")
        # P5-307 (matrix 3.4): the null-slot parity cell, shared with the official C# reference run.
        run_scene("null_slot_probe", "null-slot-probe", expected="NULL_SLOT_RESULT failures=0")
        # P5-313 (matrix 3.2 + 3.5): the scalar-export parity cell, shared with the official C# reference run.
        run_scene("export_scalar_probe", "export-scalar-probe", expected="EXPORT_SCALAR_RESULT failures=0")
        # P5-314 (matrix 3.3): the object/resource-export parity cell, shared with the official C# reference run.
        run_scene("export_object_probe", "export-object-probe", expected="EXPORT_OBJECT_RESULT failures=0")
        # P5-315 (matrix 2.5 + 2.6): the method-metadata parity cell, shared with the official C# reference run.
        run_scene("method_meta_probe", "method-meta-probe", expected="METHOD_META_RESULT failures=0")
        # P5-316 (matrix 1.13 + 6.3): the signal & Callable parity cell, shared with the official C# reference run.
        run_scene("signal_meta_probe", "signal-meta-probe", expected="SIGNAL_META_RESULT failures=0")
        # P5-317 (matrix 2.14): the property-form handle parity cell, shared with the official C# reference run.
        run_scene("member_meta_probe", "member-meta-probe", expected="MEMBER_META_RESULT failures=0")
        # P5-318 (matrix 1.10): the container-API parity cell, shared with the official C# reference run.
        run_scene("container_meta_probe", "container-meta-probe", expected="CONTAINER_META_RESULT failures=0")
        # P5-319 (matrix 1.12): the enum parity cell, shared with the official C# reference run.
        run_scene("enum_meta_probe", "enum-meta-probe", expected="ENUM_META_RESULT failures=0")
        # P5-320 (matrix 1.4): the builtin-math-struct parity cell, shared with the official C# reference run.
        run_scene("math_meta_probe", "math-meta-probe", expected="MATH_META_RESULT failures=0")
        # P5-321 (matrix 6.11): the bind/connect-flag parity cell, shared with the official C# reference run.
        run_scene("bind_meta_probe", "bind-meta-probe", expected="BIND_META_RESULT failures=0")
        # P5-322 (matrix 2.9): the property-accessor parity cell, shared with the official C# reference run.
        run_scene("accessor_meta_probe", "accessor-meta-probe", expected="ACCESSOR_META_RESULT failures=0")
        # P5-323 (matrix 2.11): the cross-script-call parity cell, shared with the official C# reference run.
        run_scene("cross_script_probe", "cross-script-probe", expected="CROSS_SCRIPT_RESULT failures=0")
        # P5-324 (matrix 6.2): the script-swap/reclaim parity cell, shared with the official C# reference run.
        run_scene("swap_probe", "swap-probe", expected="SWAP_RESULT failures=0")
        # P5-325 (matrix 6.1): the reference-responsibility parity cell, shared with the official C# reference run.
        run_scene("ref_life_probe", "ref-life-probe", expected="REF2_RESULT failures=0")
        # P5-326 (matrix 2.8): the nullability/null-semantics parity cell, shared with the official C# reference run.
        run_scene("null_semantics_probe", "null-semantics-probe", expected="NULL_RESULT failures=0")
        # P5-327 (matrix 6.3): the connection-identity/ownership parity cell, shared with the official C# reference run.
        run_scene("signal_ownership_probe", "signal-ownership-probe", expected="OWN_RESULT failures=0")
        # P5-328 (matrix 1.14): the singleton parity cell, shared with the official C# reference run.
        run_scene("singleton_probe", "singleton-probe", expected="SINGLE_RESULT failures=0")
        # P5-329 (matrix 1.3): the node transform parity cell, shared with the official C# reference run.
        run_scene("transform_probe", "transform-probe", expected="XFORM_RESULT failures=0")
        # P5-330 (matrix 1.9): the file/resource parity cell, shared with the official C# reference run.
        run_scene("fileio_probe", "fileio-probe", expected="FIO_RESULT failures=0")
        # P5-331 (matrix 6.5): the background-loading parity cell, shared with the official C# reference run.
        run_scene("threaded_probe", "threaded-probe", expected="THR_RESULT failures=0")
        # P5-333 (matrix 1.8): the input parity cell, shared with the official C# reference run.
        run_scene("input_probe", "input-probe", expected="INPUT_RESULT failures=0")
        # P5-334 (matrix 1.5): the animation parity cell, shared with the official C# reference run.
        run_scene("animation_probe", "animation-probe", expected="ANIM_RESULT failures=0")
        # P5-335 (matrix 1.6): the physics parity cell, shared with the official C# reference run.
        run_scene("physics_probe", "physics-probe", expected="PHYS_RESULT failures=0")
        run_scene("bind_probe", "bind-probe", expected="BIND_RESULT failures=0")
        run_scene("query_probe", "query-probe", expected="QUERY_RESULT failures=0")
        # P2-12: user code that leaves its own KotlinFormatLoader registered must not crash shutdown. The binding
        # reclaims it before unregistering the class; the run has to exit 0 and say so with balanced counters.
        output = run_scene("leaked_loader_probe", "leaked-loader", expected="LEAKED_LOADER_RESULT failures=0")
        if "Kotlin resource loaders at shutdown: created=2 freed=2 reclaimed=1" not in (output or ""):
            leaked_log = (LOGS / "leaked-loader.log").read_text()
            if "Kotlin resource loaders at shutdown: created=2 freed=2 reclaimed=1" not in leaked_log:
                raise RuntimeError("leaked-loader: the shutdown reclaim did not balance; see logs/development/leaked-loader.log")
        print("leaked-loader: shutdown reclaimed the user loader and exited 0")
        # P5-7 (NEXT_TODO line 56): the same rule for the .kt saver a user scene registers and never removes.
        run_scene("leaked_saver_probe", "leaked-saver", expected="LEAKED_SAVER_RESULT failures=0")
        if "Kotlin resource savers at shutdown: created=1 freed=1 reclaimed=1" not in (LOGS / "leaked-saver.log").read_text():
            raise RuntimeError("leaked-saver: the shutdown reclaim did not balance; see logs/development/leaked-saver.log")
        print("leaked-saver: shutdown reclaimed the user saver and exited 0")
        # #32: each of these is its own process, because the question is what the *shutdown* does with the
        # residue, and a crash in one shape of leak must not be reported as a clean exit for the others.
        # Matrix 6.17 (P5-74) — KotlinScript objects and a script instance left alive by user code at exit.
        run_scene("leaked_script_probe", "leaked-script", expected="LEAKED_SCRIPT_RESULT failures=0", residue=(2, 0, 1))
        leaked_script = (LOGS / "leaked-script.log").read_text()
        if not re.search(r"script counters: created=2 freed=0 .*instance_create=1 .*instance_free=0", leaked_script) or \
                "ObjectDB instances were leaked at exit" not in leaked_script:
            raise RuntimeError("leaked-script: the residue is not the two scripts and one instance left behind; "
                               "see logs/development/leaked-script.log")
        print("leaked-script: two KotlinScripts and one instance left alive at exit — counted, warned, exit 0")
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
        verify_editor_source_workflow()
        # P5-342: the skipped-virtual denominator split into engine-cited lists, re-derived from the pinned engine tree.
        verify_virtual_census()
        # Selection-only checks: no compiler and no engine, so they run before the expensive probe.
        index_selection = execute([sys.executable, "parity/editor_index_selection.py", "--evidence",
                                   str(LOGS / "editor-index-selection.json")], "editor-index-selection", timeout=120)
        print(index_selection.rstrip().splitlines()[-1])
        if sys.platform == "darwin":
            recovery = execute([sys.executable, "parity/linked_pull_recovery.py"],
                               "linked-pull-recovery", timeout=180)
            print(recovery.rstrip().splitlines()[-1])
            sealed = execute([sys.executable, "parity/linked_pull_sealed.py"],
                             "linked-pull-sealed", timeout=180)
            print(sealed.rstrip().splitlines()[-1])
            preimages = execute([sys.executable, "parity/linked_pull_pending_preimages.py"],
                                "linked-pull-pending-preimages", timeout=180)
            print(preimages.rstrip().splitlines()[-1])
            journal_proof = execute([sys.executable, "parity/linked_pull_journal_proof.py"],
                                    "linked-pull-journal-proof", timeout=180)
            print(journal_proof.rstrip().splitlines()[-1])
            tree_spelling = execute([sys.executable, "parity/linked_pull_tree_spelling.py"],
                                    "linked-pull-tree-spelling", timeout=180)
            print(tree_spelling.rstrip().splitlines()[-1])
            extended = execute([sys.executable, "parity/linked_pull_extended.py"],
                               "linked-pull-extended", timeout=450)
            print(extended.rstrip().splitlines()[-1])
            large_pull = execute([sys.executable, "parity/linked_pull_large.py"],
                                 "linked-pull-large", timeout=300)
            print(large_pull.rstrip().splitlines()[-1])
            deep_pull = execute([sys.executable, "parity/linked_pull_large.py", "--deep"],
                                "linked-pull-deep", timeout=450)
            print(deep_pull.rstrip().splitlines()[-1])
            deep_changes = execute([sys.executable, "parity/linked_pull_deep_changes.py"],
                                   "linked-pull-deep-changes", timeout=180)
            print(deep_changes.rstrip().splitlines()[-1])
            expanded_pull = execute([sys.executable, "parity/linked_pull_large.py", "--expanded"],
                                    "linked-pull-expanded", timeout=650)
            print(expanded_pull.rstrip().splitlines()[-1])
            larger_pull = execute([sys.executable, "parity/linked_pull_large.py", "--larger"],
                                  "linked-pull-larger", timeout=650)
            print(larger_pull.rstrip().splitlines()[-1])
            parent_absence = execute([sys.executable, "parity/linked_pull_parent_absence.py"],
                                     "linked-pull-parent-absence", timeout=180)
            print(parent_absence.rstrip().splitlines()[-1])
            folded_rename = execute([sys.executable, "parity/linked_pull_folded_rename.py"],
                                    "linked-pull-folded-rename", timeout=180)
            print(folded_rename.rstrip().splitlines()[-1])
            created_dir = execute([sys.executable, "parity/linked_pull_created_directory.py"],
                                  "linked-pull-created-directory", timeout=180)
            print(created_dir.rstrip().splitlines()[-1])
            expanded_mixed = execute([sys.executable, "parity/linked_pull_deep_changes.py", "--expanded"],
                                     "linked-pull-expanded-mixed", timeout=240)
            print(expanded_mixed.rstrip().splitlines()[-1])
            expanded_payloads = execute([sys.executable, "parity/linked_pull_deep_changes.py", "--expanded-payload"],
                                        "linked-pull-expanded-payloads", timeout=240)
            print(expanded_payloads.rstrip().splitlines()[-1])
            expanded_depth = execute([sys.executable, "parity/linked_pull_deep_changes.py", "--expanded-deep"],
                                     "linked-pull-expanded-deep", timeout=240)
            print(expanded_depth.rstrip().splitlines()[-1])
            mode_changes = execute([sys.executable, "parity/linked_pull_modes.py"],
                                   "linked-pull-modes", timeout=180)
            print(mode_changes.rstrip().splitlines()[-1])
            unicode_names = execute([sys.executable, "parity/linked_pull_unicode.py"],
                                    "linked-pull-unicode", timeout=180)
            print(unicode_names.rstrip().splitlines()[-1])
            literal_names = execute([sys.executable, "parity/linked_pull_literal_names.py"],
                                     "linked-pull-literal-names", timeout=180)
            print(literal_names.rstrip().splitlines()[-1])
            nested_paths = execute([sys.executable, "parity/linked_pull_nested.py"],
                                   "linked-pull-nested", timeout=180)
            print(nested_paths.rstrip().splitlines()[-1])
            deletions = execute([sys.executable, "parity/linked_pull_deletions.py"],
                                "linked-pull-deletions", timeout=180)
            print(deletions.rstrip().splitlines()[-1])
            additions = execute([sys.executable, "parity/linked_pull_additions.py"],
                                "linked-pull-additions", timeout=180)
            print(additions.rstrip().splitlines()[-1])
            rollback = execute([sys.executable, "parity/linked_pull_rollback.py"],
                               "linked-pull-rollback", timeout=180)
            print(rollback.rstrip().splitlines()[-1])
            retirement = execute([sys.executable, "parity/linked_pull_retire.py"],
                                 "linked-pull-retire", timeout=180)
            print(retirement.rstrip().splitlines()[-1])
            finalization = execute([sys.executable, "parity/linked_pull_finalize.py"],
                                   "linked-pull-finalize", timeout=180)
            print(finalization.rstrip().splitlines()[-1])
            advanced_tracker = execute([sys.executable, "parity/linked_pull_advanced_tracker.py"],
                                       "linked-pull-advanced-tracker", timeout=180)
            print(advanced_tracker.rstrip().splitlines()[-1])
            settled_lock = execute([sys.executable, "parity/linked_pull_settled_lock.py"],
                                   "linked-pull-settled-lock", timeout=180)
            print(settled_lock.rstrip().splitlines()[-1])
            publication = execute([sys.executable, "parity/linked_pull_publication.py"],
                                  "linked-pull-publication", timeout=180)
            print(publication.rstrip().splitlines()[-1])
            pull_preview = execute([sys.executable, "parity/linked_pull_preview.py"],
                                   "linked-pull-preview", timeout=180)
            print(pull_preview.rstrip().splitlines()[-1])
            confirmed_preview = execute([sys.executable, "parity/linked_pull_confirmed_preview.py"],
                                        "linked-pull-confirmed-preview", timeout=180)
            print(confirmed_preview.rstrip().splitlines()[-1])
            multi_pull = execute([sys.executable, "parity/linked_pull_multi.py"], "linked-pull-multi", timeout=240)
            print(multi_pull.rstrip().splitlines()[-1])
            wide_pull = execute([sys.executable, "parity/linked_pull_wide.py"], "linked-pull-wide", timeout=180)
            print(wide_pull.rstrip().splitlines()[-1])
            resume = execute([sys.executable, "parity/linked_pull_resume.py"], "linked-pull-resume", timeout=240)
            print(resume.rstrip().splitlines()[-1])
            preparation = execute([sys.executable, "parity/linked_pull_preparation.py"],
                                  "linked-pull-preparation", timeout=180)
            print(preparation.rstrip().splitlines()[-1])
            history_gc = execute([sys.executable, "parity/linked_pull_history_gc.py"],
                                 "linked-pull-history-gc", timeout=180)
            print(history_gc.rstrip().splitlines()[-1])
            bundle = execute([sys.executable, "parity/linked_pull_bundle.py"],
                             "linked-pull-bundle", timeout=180)
            print(bundle.rstrip().splitlines()[-1])
            history_list = execute([sys.executable, "parity/linked_pull_history_list.py"],
                                   "linked-pull-history-list", timeout=180)
            print(history_list.rstrip().splitlines()[-1])
        # These read the same deployed binding in independent temporary projects. Finish
        # every one before the path lifecycle check starts rebuilding that binding.
        def editor_suite(script, name, timeout, *arguments):
            return execute([sys.executable, script, *arguments], name, timeout=timeout)

        # The combined beta3 run reached 2430 seconds after the successful import lookup,
        # before bare expressions and parameter lookup. Include the new context-member
        # session and observed variance of the compiler stress case. Per-editor deadlines
        # and all result markers remain enforced by editor_tooling.py.
        print(editor_suite("parity/editor_tooling.py", "editor-completion", 2760, "--compiler").strip())
        with ThreadPoolExecutor(max_workers=4) as suites:
            # The full beta3 run hit 960 seconds after 728 launches, before the final
            # directory, discard and history checks. Each editor still has its own 45-second limit.
            vcs = suites.submit(editor_suite, "parity/editor_vcs.py", "editor-vcs", 1260,
                                "--evidence", str(LOGS / "editor-vcs.json"))
            # The 253-session matrix reached 242 clean shutdowns before the 840-second
            # suite deadline under parallel load. Each editor retains its own 45-second gate.
            advanced = suites.submit(editor_suite, "parity/editor_vcs_advanced.py", "editor-vcs-advanced", 1080,
                                     "--evidence", str(LOGS / "editor-vcs-advanced.json"))
            protocols = suites.submit(editor_suite, "parity/editor_vcs_protocols.py", "editor-vcs-protocols", 900,
                                      "--evidence", str(LOGS / "editor-vcs-protocols.json"))
            linked_preview = suites.submit(editor_suite, "parity/editor_vcs_linked_preview.py",
                                           "editor-vcs-linked-preview", 180)
            linked_apply = suites.submit(editor_suite, "parity/editor_vcs_linked_apply.py",
                                         "editor-vcs-linked-apply", 360)
            linked_file = suites.submit(editor_suite, "parity/editor_vcs_linked_file.py",
                                        "editor-vcs-linked-file", 540)
            linked_recovery = suites.submit(editor_suite, "parity/editor_vcs_linked_recovery.py",
                                            "editor-vcs-linked-recovery", 420)
            linked_export = suites.submit(editor_suite, "parity/editor_vcs_linked_export.py",
                                         "editor-vcs-linked-export", 420)
            linked_retire = suites.submit(editor_suite, "parity/editor_vcs_linked_retire.py",
                                         "editor-vcs-linked-retire", 360)
            linked_pending = suites.submit(editor_suite, "parity/editor_vcs_linked_pending.py",
                                          "editor-vcs-linked-pending", 420)
            overlay = suites.submit(editor_suite, "parity/editor_overlay_bounds.py", "editor-overlay-bounds", 240)
            binary_plus = suites.submit(editor_suite, "parity/editor_binary_plus.py", "editor-binary-plus", 360)
            binary_punctuation = suites.submit(editor_suite, "parity/editor_binary_plus.py", "editor-binary-punctuation", 360,
                                               "--spelling", "punctuation", "--log-dir", str(LOGS / "binary-punctuation"))
            async_navigation = suites.submit(editor_suite, "parity/editor_async_navigation.py",
                                             "editor-async-navigation-run", 360)
            template_navigation = suites.submit(
                editor_suite, "parity/editor_async_navigation.py", "editor-template-navigation", 120,
                "--case", "template-lookup", "--case", "template-short-lookup",
                "--log-dir", str(LOGS / "template-navigation"),
            )
            escaped_template_navigation = suites.submit(
                editor_suite, "parity/editor_async_navigation.py", "editor-escaped-template-navigation", 120,
                "--case", "template-escaped-lookup", "--log-dir", str(LOGS / "template-escaped-navigation"),
            )
            property_read_navigation = suites.submit(
                editor_suite, "parity/editor_async_navigation.py", "editor-property-read-navigation", 120,
                "--case", "property-read-lookup", "--log-dir", str(LOGS / "property-read-navigation"),
            )
            same_package_navigation = suites.submit(
                editor_suite, "parity/editor_async_navigation.py", "editor-same-package-navigation", 120,
                "--case", "same-package-overload-lookup", "--log-dir", str(LOGS / "same-package-navigation"),
            )
            member_property_navigation = suites.submit(
                editor_suite, "parity/editor_async_navigation.py", "editor-member-property-navigation", 120,
                "--case", "member-property-lookup", "--case", "member-property-this-lookup",
                "--case", "member-property-chain-lookup", "--case", "member-property-super-lookup", "--log-dir", str(LOGS / "member-property-navigation"),
            )
            object_property_navigation = suites.submit(
                editor_suite, "parity/editor_async_navigation.py", "editor-member-property-object-navigation", 90,
                "--case", "member-property-object-lookup", "--log-dir", str(LOGS / "member-property-object-navigation"),
            )
            property_mutation_navigation = suites.submit(
                editor_suite, "parity/editor_async_navigation.py", "editor-member-property-mutation-navigation", 90,
                "--case", "member-property-mutation-lookup",
                "--log-dir", str(LOGS / "member-property-mutation-navigation"),
            )
            extension_property_navigation = suites.submit(
                editor_suite, "parity/editor_async_navigation.py", "editor-extension-property-navigation", 90,
                "--case", "extension-property-lookup", "--log-dir", str(LOGS / "extension-property-navigation"),
            )
            invalid_call_navigation = suites.submit(
                editor_suite, "parity/editor_async_navigation.py", "editor-invalid-call-input-navigation", 90,
                "--case", "invalid-call-input-lookup", "--log-dir", str(LOGS / "invalid-call-input-navigation"),
            )
            dirty_property_navigation = suites.submit(
                editor_suite, "parity/editor_dirty_property_navigation.py", "editor-dirty-property-navigation", 240,
            )
            source_root_completion = suites.submit(
                editor_suite, "parity/editor_source_root_completion.py", "editor-source-root-completion", 240,
            )
            completion_delivery = [
                suites.submit(editor_suite, "parity/editor_completion_delivery.py", f"editor-completion-{phase}", 120,
                              "--phase", phase, "--log-dir", str(LOGS / f"completion-{phase}"))
                for phase in ("before-publication", "after-publication")
            ]
            completion_delivery.extend(
                suites.submit(editor_suite, "parity/editor_completion_delivery.py", f"editor-receiver-{phase}", 120,
                              "--mode", "receiver", "--phase", phase,
                              "--log-dir", str(LOGS / f"completion-receiver-{phase}"))
                for phase in ("before-publication", "after-publication", "warm-cache")
            )
            hover_invalidation = suites.submit(
                editor_suite, "parity/editor_hover_invalidation.py", "editor-hover-invalidation", 120,
                "--log-dir", str(LOGS / "hover-invalidation"),
            )
            hover_repath = suites.submit(
                editor_suite, "parity/editor_hover_invalidation.py", "editor-hover-repath", 120,
                "--mode", "repath", "--log-dir", str(LOGS / "hover-repath"),
            )
            visibility = suites.submit(editor_suite, "parity/editor_module_visibility.py", "editor-module-visibility-run", 420)
            constructors = suites.submit(editor_suite, "parity/editor_secondary_constructors.py",
                                           "editor-secondary-constructors-run", 360)
            vcs.result()
            print("editor-vcs: headless repository and file transport checks passed")
            print(advanced.result().rstrip().splitlines()[-1])
            print(protocols.result().rstrip().splitlines()[-1])
            print(linked_preview.result().rstrip().splitlines()[-1])
            print(linked_apply.result().rstrip().splitlines()[-1])
            print(linked_file.result().rstrip().splitlines()[-1])
            print(linked_recovery.result().rstrip().splitlines()[-1])
            print(linked_export.result().rstrip().splitlines()[-1])
            print(linked_retire.result().rstrip().splitlines()[-1])
            print(linked_pending.result().rstrip().splitlines()[-1])
            print(overlay.result().rstrip().splitlines()[-1])
            binary_plus.result()
            print("editor-binary-plus: read-only source coordinates and attachment refusals passed")
            binary_punctuation.result()
            print("editor-binary-punctuation: exact escaped names and attachment refusals passed")
            async_navigation.result()
            print("editor-async-navigation: stale source, changed buffer, tab switch and expired answers handled")
            print(template_navigation.result().strip())
            print(escaped_template_navigation.result().strip())
            print(property_read_navigation.result().strip())
            print(same_package_navigation.result().strip())
            print(member_property_navigation.result().strip())
            print(object_property_navigation.result().strip())
            print(property_mutation_navigation.result().strip())
            print(extension_property_navigation.result().strip())
            print(invalid_call_navigation.result().strip())
            print(dirty_property_navigation.result().strip())
            print(source_root_completion.result().strip())
            for delivery in completion_delivery:
                print(delivery.result().rstrip().splitlines()[-1])
            print(hover_invalidation.result().rstrip().splitlines()[-1])
            print(hover_repath.result().rstrip().splitlines()[-1])
            print(visibility.result().rstrip().splitlines()[-1])
            print(constructors.result().rstrip().splitlines()[-1])
        # Give the linked HTTPS fixture its own deadline instead of extending the parallel VCS matrix.
        print(editor_suite("parity/editor_vcs_advanced.py", "editor-vcs-linked-https", 180,
                           "--linked-https-receive-only", "--evidence", str(LOGS / "editor-vcs-linked-https.json")).rstrip().splitlines()[-1])
        print(editor_suite("parity/editor_vcs_protocols.py", "editor-vcs-linked-ssh", 240,
                           "--linked-ssh-receive-only", "--evidence", str(LOGS / "editor-vcs-linked-ssh.json")).rstrip().splitlines()[-1])
        print(editor_suite("parity/editor_vcs_protocols.py", "editor-vcs-linked-git-daemon", 300,
                           "--linked-git-daemon-receive-only", "--evidence", str(LOGS / "editor-vcs-linked-git-daemon.json")).rstrip().splitlines()[-1])
        # P1-12: the add → rename → delete regression, last because it rebuilds three times and restores the set.
        verify_path_lifecycle()
        if not args.headless:
            verify_editor_workflow()
            verify_editor_gui()
        verify_editor_hot_reload()
        verify_debugger_break()
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--log", str(LOGS / "debugger-authored-conditions-engine.log")],
                      "debugger-authored-conditions", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "custom-range", "--log", str(LOGS / "debugger-custom-range-engine.log")],
                      "debugger-custom-range", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "grouped-custom-ranges", "--log", str(LOGS / "debugger-grouped-custom-ranges-engine.log")],
                      "debugger-grouped-custom-ranges", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "grouped-index-operands", "--log", str(LOGS / "debugger-grouped-index-operands-engine.log")],
                      "debugger-grouped-index-operands", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "grouped-index-assignments", "--log", str(LOGS / "debugger-grouped-index-assignments-engine.log")],
                      "debugger-grouped-index-assignments", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "grouped-index-compound", "--log", str(LOGS / "debugger-grouped-index-compound-engine.log")],
                      "debugger-grouped-index-compound", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "grouped-elvis", "--log", str(LOGS / "debugger-grouped-elvis-engine.log")],
                      "debugger-grouped-elvis", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "grouped-transfers", "--log", str(LOGS / "debugger-grouped-transfers-engine.log")],
                      "debugger-grouped-transfers", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "grouped-try-transfers", "--log", str(LOGS / "debugger-grouped-try-transfers-engine.log")],
                      "debugger-grouped-try-transfers", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "conditional-assignments",
                       "--log", str(LOGS / "debugger-conditional-assignments-engine.log")],
                      "debugger-conditional-assignments", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "conditional-arguments",
                       "--log", str(LOGS / "debugger-conditional-arguments-engine.log")],
                      "debugger-conditional-arguments", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "reordered-conditionals",
                       "--log", str(LOGS / "debugger-reordered-conditionals-engine.log")],
                      "debugger-reordered-conditionals", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "conditional-loops", "--log", str(LOGS / "debugger-conditional-loops-engine.log")],
                      "debugger-conditional-loops", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "conditional-arms", "--log", str(LOGS / "debugger-conditional-arms-engine.log")],
                      "debugger-conditional-arms", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "conditional-subjects", "--log", str(LOGS / "debugger-conditional-subjects-engine.log")],
                      "debugger-conditional-subjects", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "conditional-headers", "--log", str(LOGS / "debugger-conditional-headers-engine.log")],
                      "debugger-conditional-headers", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "conditional-do-tails", "--log", str(LOGS / "debugger-conditional-do-tails-engine.log")],
                      "debugger-conditional-do-tails", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "conditional-for-sources",
                       "--log", str(LOGS / "debugger-conditional-for-sources-engine.log")],
                      "debugger-conditional-for-sources", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "boolean-return-groups",
                       "--log", str(LOGS / "debugger-boolean-return-groups-engine.log")],
                      "debugger-boolean-return-groups", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "elvis-transfer-groups",
                       "--log", str(LOGS / "debugger-elvis-transfer-groups-engine.log")],
                      "debugger-elvis-transfer-groups", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "safe-transfer-groups",
                       "--log", str(LOGS / "debugger-safe-transfer-groups-engine.log")],
                      "debugger-safe-transfer-groups", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "elvis-argument-groups",
                       "--log", str(LOGS / "debugger-elvis-argument-groups-engine.log")],
                      "debugger-elvis-argument-groups", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "null-control-operands",
                       "--log", str(LOGS / "debugger-null-control-operands-engine.log")],
                      "debugger-null-control-operands", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "null-boolean-headers",
                       "--log", str(LOGS / "debugger-null-boolean-headers-engine.log")],
                      "debugger-null-boolean-headers", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "structured-template-operands",
                       "--log", str(LOGS / "debugger-structured-template-operands-engine.log")],
                      "debugger-structured-template-operands", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "structured-index-operands",
                       "--log", str(LOGS / "debugger-structured-index-operands-engine.log")],
                      "debugger-structured-index-operands", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "structured-index-updates",
                       "--log", str(LOGS / "debugger-structured-index-updates-engine.log")],
                      "debugger-structured-index-updates", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "structured-operator-operands",
                       "--log", str(LOGS / "debugger-structured-operator-operands-engine.log")],
                      "debugger-structured-operator-operands", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "structured-spreads",
                       "--log", str(LOGS / "debugger-structured-spreads-engine.log")],
                      "debugger-structured-spreads", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "catch-scope",
                       "--log", str(LOGS / "debugger-catch-scope-engine.log")],
                      "debugger-catch-scope", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "structured-writes",
                       "--log", str(LOGS / "debugger-structured-writes-engine.log")],
                      "debugger-structured-writes", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "structured-when-labels",
                       "--log", str(LOGS / "debugger-structured-when-labels-engine.log")],
                      "debugger-structured-when-labels", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "structured-prefix",
                       "--log", str(LOGS / "debugger-structured-prefix-engine.log")],
                      "debugger-structured-prefix", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "structured-infix",
                       "--log", str(LOGS / "debugger-structured-infix-engine.log")],
                      "debugger-structured-infix", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "structured-short-circuit",
                       "--log", str(LOGS / "debugger-structured-short-circuit-engine.log")],
                      "debugger-structured-short-circuit", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "signed-bound-divisors",
                       "--log", str(LOGS / "debugger-signed-bound-divisors-engine.log")],
                      "debugger-signed-bound-divisors", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "structured-arithmetic",
                       "--log", str(LOGS / "debugger-structured-arithmetic-engine.log")],
                      "debugger-structured-arithmetic", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "structured-elvis-when",
                       "--log", str(LOGS / "debugger-structured-elvis-when-engine.log")],
                      "debugger-structured-elvis-when", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "safe-values",
                       "--log", str(LOGS / "debugger-safe-values-engine.log")],
                      "debugger-safe-values", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "grouped-membership", "--log", str(LOGS / "debugger-grouped-membership-engine.log")],
                      "debugger-grouped-membership", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "split-type-operands", "--log", str(LOGS / "debugger-split-type-operands-engine.log")],
                      "debugger-split-type-operands", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "grouped-type-operands", "--log", str(LOGS / "debugger-grouped-type-operands-engine.log")],
                      "debugger-grouped-type-operands", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "split-bound-references", "--log", str(LOGS / "debugger-split-bound-references-engine.log")],
                      "debugger-split-bound-references", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "split-class-references", "--log", str(LOGS / "debugger-split-class-references-engine.log")],
                      "debugger-split-class-references", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "grouped-boolean", "--log", str(LOGS / "debugger-grouped-boolean-engine.log")],
                      "debugger-grouped-boolean", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "local-updates", "--log", str(LOGS / "debugger-local-updates-engine.log")],
                      "debugger-local-updates", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "odd-divisors", "--log", str(LOGS / "debugger-odd-divisors-engine.log")],
                      "debugger-odd-divisors", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "parity-divisors", "--log", str(LOGS / "debugger-parity-divisors-engine.log")],
                      "debugger-parity-divisors", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "forced-bit-divisors", "--log", str(LOGS / "debugger-forced-bit-divisors-engine.log")],
                      "debugger-forced-bit-divisors", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "cross-width-divisors", "--log", str(LOGS / "debugger-cross-width-divisors-engine.log")],
                      "debugger-cross-width-divisors", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "bounded-arithmetic-divisors", "--log", str(LOGS / "debugger-bounded-arithmetic-divisors-engine.log")],
                      "debugger-bounded-arithmetic-divisors", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "wrap-and-product-divisors", "--log", str(LOGS / "debugger-wrap-and-product-divisors-engine.log")],
                      "debugger-wrap-and-product-divisors", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "lowest-bit-divisors", "--log", str(LOGS / "debugger-lowest-bit-divisors-engine.log")],
                      "debugger-lowest-bit-divisors", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "offset-xor-divisors", "--log", str(LOGS / "debugger-offset-xor-divisors-engine.log")],
                      "debugger-offset-xor-divisors", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "inline-fallback-locals", "--log", str(LOGS / "debugger-inline-fallback-locals-engine.log")],
                      "debugger-inline-fallback-locals", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "inline-extrema-locals", "--log", str(LOGS / "debugger-inline-extrema-locals-engine.log")],
                      "debugger-inline-extrema-locals", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "inline-computed-callback-locals", "--log", str(LOGS / "debugger-inline-computed-callback-locals-engine.log")],
                      "debugger-inline-computed-callback-locals", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "crossinline-callback-locals", "--log", str(LOGS / "debugger-crossinline-callback-locals-engine.log")],
                      "debugger-crossinline-callback-locals", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "inline-derived-binding-locals", "--log", str(LOGS / "debugger-inline-derived-binding-locals-engine.log")],
                      "debugger-inline-derived-binding-locals", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "inline-try-callback-locals", "--log", str(LOGS / "debugger-inline-try-callback-locals-engine.log")],
                      "debugger-inline-try-callback-locals", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "inline-nullable-callback-locals", "--log", str(LOGS / "debugger-inline-nullable-callback-locals-engine.log")],
                      "debugger-inline-nullable-callback-locals", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "inline-typed-scalar-locals", "--log", str(LOGS / "debugger-inline-typed-scalar-locals-engine.log")],
                      "debugger-inline-typed-scalar-locals", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "immutable-callback-step", "--log", str(LOGS / "debugger-immutable-callback-step-engine.log")],
                      "debugger-immutable-callback-step", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "selected-authored-callback-locals", "--log", str(LOGS / "debugger-selected-authored-callback-locals-engine.log")],
                      "debugger-selected-authored-callback-locals", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "nested-authored-callback-locals", "--log", str(LOGS / "debugger-nested-authored-callback-locals-engine.log")],
                      "debugger-nested-authored-callback-locals", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "subject-selected-callback-locals", "--log", str(LOGS / "debugger-subject-selected-callback-locals-engine.log")],
                      "debugger-subject-selected-callback-locals", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "ordered-guard-argument-locals", "--log", str(LOGS / "debugger-ordered-guard-argument-locals-engine.log")],
                      "debugger-ordered-guard-argument-locals", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "branch-guard-divisors", "--log", str(LOGS / "debugger-branch-guard-divisors-engine.log")],
                      "debugger-branch-guard-divisors", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "relay-guard-divisors", "--log", str(LOGS / "debugger-relay-guard-divisors-engine.log")],
                      "debugger-relay-guard-divisors", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "alias-guard-divisors", "--log", str(LOGS / "debugger-alias-guard-divisors-engine.log")],
                      "debugger-alias-guard-divisors", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "subject-guard-divisors", "--log", str(LOGS / "debugger-subject-guard-divisors-engine.log")],
                      "debugger-subject-guard-divisors", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "range-guard-divisors", "--log", str(LOGS / "debugger-range-guard-divisors-engine.log")],
                      "debugger-range-guard-divisors", timeout=150).strip())
        for comparison_case in ("split-comparisons", "split-literal-null", "split-floating-comparisons",
                                "split-comparison-inline-guard", "split-prefix-operands"):
            print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                           "--case", comparison_case,
                           "--log", str(LOGS / f"debugger-{comparison_case}-engine.log")],
                          f"debugger-{comparison_case}", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "earlier-inline", "--log", str(LOGS / "debugger-earlier-inline-engine.log")],
                      "debugger-earlier-inline", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "standard-inline", "--log", str(LOGS / "debugger-standard-inline-engine.log")],
                      "debugger-standard-inline", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "repeat-inline-locals", "--log", str(LOGS / "debugger-repeat-inline-locals-engine.log")],
                      "debugger-repeat-inline-locals", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "result-inline-branches", "--log", str(LOGS / "debugger-result-inline-branches-engine.log")],
                      "debugger-result-inline-branches", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "result-selected-callbacks", "--log", str(LOGS / "debugger-result-selected-callbacks-engine.log")],
                      "debugger-result-selected-callbacks", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "iterable-inline-locals", "--log", str(LOGS / "debugger-iterable-inline-locals-engine.log")],
                      "debugger-iterable-inline-locals", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "fold-inline-locals", "--log", str(LOGS / "debugger-fold-inline-locals-engine.log")],
                      "debugger-fold-inline-locals", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "iterable-map-expression", "--log", str(LOGS / "debugger-iterable-map-expression-engine.log")],
                      "debugger-iterable-map-expression", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "iterable-map-indexed", "--log", str(LOGS / "debugger-iterable-map-indexed-engine.log")],
                      "debugger-iterable-map-indexed", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "iterable-filter-results", "--log", str(LOGS / "debugger-iterable-filter-results-engine.log")],
                      "debugger-iterable-filter-results", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "collection-prefix-predicates", "--log", str(LOGS / "debugger-collection-prefix-engine.log")],
                      "debugger-collection-prefix", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "collection-quantified-predicates", "--log", str(LOGS / "debugger-collection-quantified-engine.log")],
                      "debugger-collection-quantified", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "collection-selection-predicates", "--log", str(LOGS / "debugger-collection-selection-engine.log")],
                      "debugger-collection-selection", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "collection-nullable-transforms", "--log", str(LOGS / "debugger-collection-nullable-engine.log")],
                      "debugger-collection-nullable", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "collection-labeled-results", "--log", str(LOGS / "debugger-collection-labeled-engine.log")],
                      "debugger-collection-labeled", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "fold-accumulation-results", "--log", str(LOGS / "debugger-fold-accumulation-engine.log")],
                      "debugger-fold-accumulation", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "reduction-results", "--log", str(LOGS / "debugger-reduction-engine.log")],
                      "debugger-reduction", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "association-results", "--log", str(LOGS / "debugger-association-engine.log")],
                      "debugger-association", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "paired-collection-results", "--log", str(LOGS / "debugger-paired-collection-engine.log")],
                      "debugger-paired-collection", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "array-callback-results", "--log", str(LOGS / "debugger-array-callback-engine.log")],
                      "debugger-array-callback", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "iteration-callbacks", "--log", str(LOGS / "debugger-iteration-engine.log")],
                      "debugger-iteration", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "array-accumulation-results", "--log", str(LOGS / "debugger-array-accumulation-engine.log")],
                      "debugger-array-accumulation", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "collection-partition-results", "--log", str(LOGS / "debugger-collection-partition-engine.log")],
                      "debugger-collection-partition", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "collection-zip-results", "--log", str(LOGS / "debugger-collection-zip-engine.log")],
                      "debugger-collection-zip", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "collection-flattening-results", "--log", str(LOGS / "debugger-collection-flattening-engine.log")],
                      "debugger-collection-flattening", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "collection-grouping-results", "--log", str(LOGS / "debugger-collection-grouping-engine.log")],
                      "debugger-collection-grouping", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "destination-collection-results", "--log", str(LOGS / "debugger-destination-collection-engine.log")],
                      "debugger-destination-collection", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "custom-infix", "--log", str(LOGS / "debugger-custom-infix-engine.log")],
                      "debugger-custom-infix", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "grouped-infix", "--log", str(LOGS / "debugger-grouped-infix-engine.log")],
                      "debugger-grouped-infix", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "grouped-operator-receivers",
                       "--log", str(LOGS / "debugger-grouped-operator-receivers-engine.log")],
                      "debugger-grouped-operator-receivers", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "assignment-setters", "--log", str(LOGS / "debugger-assignment-setters-engine.log")],
                      "debugger-assignment-setters", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "commented-destructuring", "--log", str(LOGS / "debugger-commented-destructuring-engine.log")],
                      "debugger-commented-destructuring", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "composite-control", "--log", str(LOGS / "debugger-composite-control-engine.log")],
                      "debugger-composite-control", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "scoped-loop-tail", "--log", str(LOGS / "debugger-scoped-loop-tail-engine.log")],
                      "debugger-scoped-loop-tail", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "initialized-continue-tail", "--log", str(LOGS / "debugger-initialized-continue-tail-engine.log")],
                      "debugger-initialized-continue-tail", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "late-initialized-tail", "--log", str(LOGS / "debugger-late-initialized-tail-engine.log")],
                      "debugger-late-initialized-tail", timeout=150).strip())
        print(execute([sys.executable, "parity/debugger_authored_conditions.py",
                       "--case", "when-subject-entry", "--log", str(LOGS / "debugger-when-subject-entry-engine.log")],
                      "debugger-when-subject-entry", timeout=150).strip())
        print(execute([sys.executable, "parity/debugger_authored_conditions.py",
                       "--case", "when-grouped-subject", "--log", str(LOGS / "debugger-when-grouped-subject-engine.log")],
                      "debugger-when-grouped-subject", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "when-dynamic-labels", "--log", str(LOGS / "debugger-when-dynamic-labels-engine.log")],
                      "debugger-when-dynamic-labels", timeout=150).strip())
        print(execute([sys.executable, "parity/debugger_authored_conditions.py",
                       "--case", "when-bound-continuation", "--log", str(LOGS / "debugger-when-bound-continuation-engine.log")],
                      "debugger-when-bound-continuation", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "when-typed-continuation", "--log", str(LOGS / "debugger-when-typed-continuation-engine.log")],
                      "debugger-when-typed-continuation", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "when-parameterized-continuation",
                       "--log", str(LOGS / "debugger-when-parameterized-continuation-engine.log")],
                      "debugger-when-parameterized-continuation", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "commented-inline-entry", "--log", str(LOGS / "debugger-commented-inline-entry-engine.log")],
                      "debugger-commented-inline-entry", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "nullable-inline-scope", "--log", str(LOGS / "debugger-nullable-inline-scope-engine.log")],
                      "debugger-nullable-inline-scope", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "reordered-inline-scope", "--log", str(LOGS / "debugger-reordered-inline-scope-engine.log")],
                      "debugger-reordered-inline-scope", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "when-inline-scope", "--log", str(LOGS / "debugger-when-inline-scope-engine.log")],
                      "debugger-when-inline-scope", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "selector-chain-locals", "--log", str(LOGS / "debugger-selector-chain-locals-engine.log")],
                      "debugger-selector-chain-locals", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "inline-scope-snapshot", "--log", str(LOGS / "debugger-inline-scope-snapshot-engine.log")],
                      "debugger-inline-scope-snapshot", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "finally-definite-assignment",
                       "--log", str(LOGS / "debugger-finally-definite-assignment-engine.log")],
                      "debugger-finally-definite-assignment", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "do-while-definite-assignment",
                       "--log", str(LOGS / "debugger-do-while-definite-assignment-engine.log")],
                      "debugger-do-while-definite-assignment", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "nonreturning-definite-assignment",
                       "--log", str(LOGS / "debugger-nonreturning-definite-assignment-engine.log")],
                      "debugger-nonreturning-definite-assignment", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "labeled-loop-definite-assignment",
                       "--log", str(LOGS / "debugger-labeled-loop-definite-assignment-engine.log")],
                      "debugger-labeled-loop-definite-assignment", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "branch-loop-definite-assignment",
                       "--log", str(LOGS / "debugger-branch-loop-definite-assignment-engine.log")],
                      "debugger-branch-loop-definite-assignment", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "finally-loop-definite-assignment",
                       "--log", str(LOGS / "debugger-finally-loop-definite-assignment-engine.log")],
                      "debugger-finally-loop-definite-assignment", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "constant-while-definite-assignment",
                       "--log", str(LOGS / "debugger-constant-while-definite-assignment-engine.log")],
                      "debugger-constant-while-definite-assignment", timeout=150).strip())
        print(execute([sys.executable, str(ROOT / "parity/debugger_authored_conditions.py"),
                       "--case", "indexed-update-locals", "--log", str(LOGS / "debugger-indexed-update-locals-engine.log")],
                      "debugger-indexed-update-locals", timeout=150).strip())
        verify_owner_debug()
        verify_editor_headless_breakpoints()
        if not args.headless:
            verify_editor_debug_panel()
            verify_editor_breakpoint_gutter()
        verify_editor_opener()
        verify_editor_plugin()
        verify_editor_pipeline()
        print(execute([sys.executable, str(ROOT / "parity/export-customization/run.py"),
                       "--logs", str(LOGS / "export-customization")],
                      "editor-export-customization", timeout=630).strip())
        verify_editor_gizmo()
        verify_editor_debugger()
        verify_editor_translation()
        verify_editor_import_presets()
        verify_editor_scene_importer()
        verify_editor_converter()
        verify_editor_post_import()
        verify_editor_post_import_script()
        verify_editor_context_menu()
        verify_editor_syntax_highlighting()
        verify_editor_script()
        verify_native_only()
        verify_scene_uids()
        if not args.headless:
            verify_editor_build()
            verify_editor_loop()
            verify_editor_new_script()
        else:
            print("check: window-only probes skipped (editor-workflow, editor-gui, editor-debug-panel, "
                  "editor-breakpoint-gutter, editor-build, editor-loop, editor-new-script)")
        verify_ide_debug()


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, subprocess.CalledProcessError) as error:
        print("FAILED:", error, file=sys.stderr)
        sys.exit(1)
