#!/usr/bin/env python3
"""P5-143 — matrix 6.10: a double-precision engine refuses the standard-precision Kotlin extension, and does not crash.

  python3 parity/abi_precision.py

Engines (built by SCons in WORK from `git archive` of the pinned engine commit, one source tree, flags identical but
for `precision`; see WORK/build.sh and its logs):
  double   WORK/src/bin/godot.macos.editor.double.arm64   scons platform=macos arch=arm64 target=editor precision=double vulkan=no
  single   WORK/src/bin/godot.macos.editor.arm64          the same command with precision=single (the positive control)
  official tools/Godot.app (the official editor pinned by tools.lock.json)

Each engine runs in its own copy of test-project (with the library `dev.py build` deployed into it), so nothing it
writes reaches the Kotlin project. The run is `--headless --path <copy> -s res://abi_check.gd`: the extension loads at
startup as in any game, then the check script reports the engine's precision, whether the Kotlin classes were
registered, and — only where they were — loads a Kotlin script and calls it. Exit codes are the processes' own.
"""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs" / "development"
WORK = ROOT.parent / "godot-kotlin-abi-work"
PROJECT = ROOT / "test-project"
LOCK = json.loads((ROOT / "tools.lock.json").read_text())
COMMIT = LOCK["engine_commit"]
ENGINES = {
    "double": WORK / "src" / "bin" / "godot.macos.editor.double.arm64",
    "single": WORK / "src" / "bin" / "godot.macos.editor.arm64",
    "official": ROOT / "tools" / "Godot.app" / "Contents" / "MacOS" / "Godot",
}
CHECK = """extends SceneTree

func _init() -> void:
\tvar info := Engine.get_version_info()
\tprint("ABI_ENGINE string=", info.get("string"), " hash=", info.get("hash"), " double=", OS.has_feature("double"))
\tvar languages := []
\tfor i in Engine.get_script_language_count():
\t\tlanguages.append(Engine.get_script_language(i).get_class())
\tvar registered := ClassDB.class_exists("KotlinScript")
\tprint("ABI_REGISTERED kotlin_script=", registered, " languages=", ",".join(languages))
\tif registered:
\t\tvar script = load("res://scripts/physics_virtuals.kt")
\t\tvar body := RigidBody2D.new()
\t\tbody.set_script(script)
\t\tprint("ABI_CALL kotlin_names=", body.call("kotlin_names", 1, 2, 3), " state=", body.call("kotlin_state"))
\t\tbody.free()
\telse:
\t\tprint("ABI_CALL skipped: the Kotlin classes are not registered")
\tprint("ABI_DONE")
\tquit(0)
"""


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    # Check all three engines before touching the disposable projects. Old beta2 precision binaries
    # must be rebuilt explicitly for the pinned commit before they can provide current ABI evidence.
    versions = {}
    for name, binary in ENGINES.items():
        if not binary.is_file():
            raise SystemExit(f"abi_precision: missing {name} engine at {binary}; build the pinned {COMMIT}")
        version = subprocess.run([str(binary), "--headless", "--version"], capture_output=True,
                                 text=True, timeout=15)
        lines = version.stdout.strip().splitlines()
        if version.returncode != 0 or not lines or lines[-1].split(".")[-1] != COMMIT[:9]:
            raise SystemExit(f"abi_precision: {name} engine is not the pinned {LOCK['godot_release']} "
                             f"commit {COMMIT}; rebuild or install it before running this probe")
        versions[name] = lines[-1]
    library = PROJECT / "addons" / "godot-kotlin" / "bin" / "debug" / "libgodot_kotlin_binding.dylib"
    report = {"engine_commit": COMMIT, "library": str(library.relative_to(ROOT)), "library_sha256": sha256(library),
              "build_results": (WORK / "build-results.txt").read_text().splitlines()[:2], "runs": []}
    for name, binary in ENGINES.items():
        copy = WORK / f"project-{name}"
        if copy.exists():
            shutil.rmtree(copy)
        shutil.copytree(PROJECT, copy, symlinks=True)
        (copy / "abi_check.gd").write_text(CHECK)
        version = versions[name]
        result = subprocess.run([str(binary), "--headless", "--path", str(copy), "-s", "res://abi_check.gd"],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=300)
        log = LOGS / f"abi-precision-{name}.log"
        log.write_text(f"$ {binary} --headless --path {copy} -s res://abi_check.gd\n{result.stdout}\n[exit {result.returncode}]\n")
        # The same engine on a real Kotlin scene: the shared physics-virtuals probe (its scripts are .kt files).
        scene = subprocess.run([str(binary), "--headless", "--path", str(copy), "--quit-after", "600",
                                "res://scene/physics_virtuals_probe.tscn"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, timeout=300)
        scene_log = LOGS / f"abi-precision-{name}-scene.log"
        scene_log.write_text(f"$ {binary} --headless --path {copy} --quit-after 600 res://scene/physics_virtuals_probe.tscn\n"
                             f"{scene.stdout}\n[exit {scene.returncode}]\n")
        scene_result = next((l for l in scene.stdout.splitlines() if l.startswith("PHYSICS_VIRTUALS_RESULT")), None)
        lines = result.stdout.splitlines()
        pick = lambda key: [l for l in lines if key in l]
        report["runs"].append({
            "engine": name, "binary": str(binary), "binary_sha256": sha256(binary), "version": version,
            "exit": result.returncode, "crashed": "handle_crash" in result.stdout,
            "witness": pick("abi witness:"), "refusal": pick("Kotlin not registered"),
            "abi_lines": [l for l in lines if l.startswith("ABI_")], "log": str(log.relative_to(ROOT)),
            "scene_exit": scene.returncode, "scene_crashed": "handle_crash" in scene.stdout, "scene_result": scene_result,
            "scene_kt_load_errors": len([l for l in scene.stdout.splitlines() if ".kt" in l and "ERROR" in l]),
            "scene_no_loader": len([l for l in scene.stdout.splitlines() if l.startswith("ERROR: No loader found for resource: res://scripts/")]),
            "scene_log": str(scene_log.relative_to(ROOT)),
        })
    by = {r["engine"]: r for r in report["runs"]}
    double, single, official = by["double"], by["single"], by["official"]
    checks = {
        "double: engine is a double build of the pinned commit": any("double=true" in l and COMMIT in l for l in double["abi_lines"]),
        "double: witness reads real_t=double": any("real_t=double" in l for l in double["witness"]),
        "double: registration refused with the message": len(double["refusal"]) == 1,
        "double: KotlinScript not in ClassDB": any("kotlin_script=false" in l for l in double["abi_lines"]),
        "double: no crash, exit 0": double["exit"] == 0 and not double["crashed"] and any(l == "ABI_DONE" for l in double["abi_lines"]),
        "single: same commit, float build": any("double=false" in l and COMMIT in l for l in single["abi_lines"]),
        "single: witness reads real_t=float, nothing refused": any("real_t=float" in l for l in single["witness"]) and not single["refusal"],
        "single: Kotlin registered and a Kotlin method answers": any("kotlin_names=123" in l for l in single["abi_lines"]),
        "single: no crash, exit 0": single["exit"] == 0 and not single["crashed"],
        # Measured: with Kotlin unregistered, no `.kt` has a loader and the driver (which names KotlinScript) does
        # not compile, so no Kotlin code runs at all; the engine reports each and keeps going to --quit-after.
        "double: a Kotlin scene loads no Kotlin and does not crash": not double["scene_crashed"] and
            double["scene_result"] is None and double["scene_no_loader"] >= 1 and double["scene_exit"] == 0,
        "single: the Kotlin scene passes": single["scene_result"] == "PHYSICS_VIRTUALS_RESULT failures=0" and single["scene_exit"] == 0,
        "official: same commit, float build": any("double=false" in l and COMMIT in l for l in official["abi_lines"]),
        "official: Kotlin registered and a Kotlin method answers": any("kotlin_names=123" in l for l in official["abi_lines"]) and official["exit"] == 0,
    }
    report["checks"] = checks
    report["passed"] = all(checks.values())
    (LOGS / "abi-precision.json").write_text(json.dumps(report, indent=2) + "\n")
    for key, ok in checks.items():
        print(("ok    " if ok else "FAIL  ") + key)
    for r in report["runs"]:
        print(f"{r['engine']}: exit {r['exit']} crashed={r['crashed']} {r['witness'][:1]} {r['refusal'][:1]} | scene exit {r['scene_exit']} "
              f"crashed={r['scene_crashed']} {r['scene_result']} kt-errors={r['scene_kt_load_errors']}")
    print("ABI_PRECISION " + ("passed" if report["passed"] else "FAILED"))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
