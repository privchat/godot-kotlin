"""Verify when-subject Elvis navigation in the official headless Script Editor."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import dev


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(profile, output, native_root, compiler_build_dir, godot_app):
    with tempfile.TemporaryDirectory(prefix=f"godot-when-elvis-{profile}-") as directory:
        scratch = Path(directory)
        (scratch / "_sc_").touch()
        app = scratch / "Godot.app"
        subprocess.run(["cp", "-cR", str(godot_app), str(app)], check=True)
        engine = app / "Contents/MacOS/Godot"
        project = scratch / "project"
        sources = project / "scripts"
        sources.mkdir(parents=True)
        addon = project / "addons/kotlin-editor-probe"
        addon.mkdir(parents=True)
        (addon / "plugin.cfg").write_text('[plugin]\nname="When Elvis navigation probe"\nscript="probe.gd"\n')
        shutil.copy2(HERE / "probe.gd", addon / "probe.gd")
        native = native_root / "test-project/addons/godot-kotlin"
        built = native_root / "binding/build/bin/macosArm64/debugShared/libgodot_kotlin_binding.dylib"
        deployed = native / "bin/debug/libgodot_kotlin_binding.dylib"
        staged = project / "addons/godot-kotlin" / deployed.relative_to(native)
        staged.parent.mkdir(parents=True)
        shutil.copy2(deployed, staged)
        shutil.copy2(native / "godot_kotlin.gdextension", staged.parents[2])
        shutil.copy2(native_root / "test-project/scripts/debug_store.kt", sources)
        native_hash = digest(staged)
        assert native_hash == digest(deployed) == digest(built)
        cache = project / ".godot"
        cache.mkdir()
        (cache / "extension_list.cfg").write_text("res://addons/godot-kotlin/godot_kotlin.gdextension\n")
        (project / "project.godot").write_text(
            'config_version=5\n[application]\nconfig/name="When Elvis Navigation"\n'
            '[editor_plugins]\nenabled=PackedStringArray("res://addons/kotlin-editor-probe/plugin.cfg")\n')
        declarations = {
            "TryReceiverTypes": "open class FallbackBase\nclass PreferredTarget : FallbackBase()\n"
                                "class LoadingFailure : Exception()\nclass PreferredHolder(val target: PreferredTarget)\n"
                                "class FallbackHolder(val target: FallbackBase)",
            "GenericHolder": "open class GenericHolder<T>(val target: T)",
            "MiddleHolder": "open class MiddleHolder<U : FallbackBase>(value: U) : GenericHolder<U>(value)",
            "chain_middle": "class SpecificHolder(value: PreferredTarget) : MiddleHolder<PreferredTarget>(value)",
            "WideHolder": "class WideHolder(value: FallbackBase) : MiddleHolder<FallbackBase>(value)",
            "ATryBroadAim": "fun FallbackBase.aimPoint(value: Int): Int = 0",
            "ZTryNarrowAim": "fun PreferredTarget.aimPoint(value: Int): Int = value",
            "ATryBroadFallback": "fun fallbackTarget(failure: Any): FallbackBase = FallbackBase()",
            "ZTryNarrowFallback": "fun fallbackTarget(failure: LoadingFailure): PreferredTarget = PreferredTarget()",
        }
        over_budget = profile == "large"
        for index in range(780 if over_budget else 0):
            declarations[f"ATryReceiverFiller{index:03}"] = f"class TryReceiverFiller{index:03}"
        for name, declaration in declarations.items():
            (sources / (name + ".kt")).write_text(f"package proof.tryreceiver\n{declaration}\n")
        before = {script: digest(script) for script in sources.glob("*.kt")}
        env = {key: value for key, value in os.environ.items() if not key.startswith("GODOT_KOTLIN_COMPLETION_")}
        env.update(
            GODOT_KOTLIN_COMPLETION_HOST=str(ROOT / "binding/compiler-tools/editor-completion/host.py"),
            GODOT_KOTLIN_COMPLETION_BUILD_DIR=str(compiler_build_dir), GODOT_KOTLIN_COMPLETION_LARGE_INDEX="1",
        )
        command = [str(engine), "--headless", "--editor", "--single-window", "--disable-crash-handler",
                   "--path", str(project), "--max-fps", "100"]
        completed = subprocess.run(command, env=env, cwd=project, capture_output=True, text=True, timeout=170)
        text = completed.stdout + completed.stderr
        log = output / f"{profile}.engine.log"
        log.write_text("$ " + " ".join(command) + "\n" + text + f"\n[exit {completed.returncode}]\n")
        preserved = before == {script: digest(script) for script in sources.glob("*.kt")}
        engine_sha = digest(engine)
    markers = [row for row in text.splitlines() if row.startswith("WHEN_ELVIS_NAVIGATION_")]
    budget_state = str(over_budget).lower()
    expected = (f"WHEN_ELVIS_NAVIGATION_RESULT exact=11 fallback_refused={budget_state} over_budget={budget_state}"
                " buffers_preserved=true closed=true failures=0")
    passed = (completed.returncode == 0 and markers[-1:] == [expected] and preserved
              and not dev.engine_diagnostic_lines(text) and "leaked at exit" not in text)
    return {
        "profile": profile, "passed": passed, "engine_exit": completed.returncode, "engine_sha256": engine_sha,
        "native_sha256": native_hash, "compiler_jar_sha256": digest(compiler_build_dir / "compiler-tools/godot-editor-completion.jar"),
        "disk_preserved": preserved, "source_count": len(before), "trace": markers, "log": log.name,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--profile", choices=("small", "large", "both"), default="both")
    parser.add_argument("--native-root", type=Path, default=ROOT)
    parser.add_argument("--compiler-build-dir", type=Path, default=ROOT / "binding/build")
    parser.add_argument("--godot-app", type=Path, default=dev.ENGINE.parents[2])
    args = parser.parse_args()
    compiler_build = args.compiler_build_dir.resolve()
    native_classes = compiler_build / "classes/kotlin/macosArm64/main"
    required = (
        compiler_build / "compiler-tools/godot-editor-completion.jar",
        native_classes / "klib/godot-kotlin-binding",
        native_classes / "cinterop/godot-kotlin-binding-cinterop-godot",
    )
    missing = [str(product) for product in required if not product.exists()]
    if missing:
        parser.error("missing editor completion build products: " + ", ".join(missing))
    args.out.mkdir(parents=True, exist_ok=True)
    results = [run(profile, args.out, args.native_root.resolve(), compiler_build, args.godot_app.resolve())
               for profile in (("small", "large") if args.profile == "both" else (args.profile,))]
    report = {"passed": all(result["passed"] for result in results), "results": results}
    (args.out / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
