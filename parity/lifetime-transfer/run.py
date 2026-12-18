"""Trace weak references in disposable copies of the shared official Godot probes."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import csharp_reference as ref

# Only IDs and WeakRefs can cross the end-of-scene barrier.
MARKS = {
    "null_slot": [('var rid := res.get_instance_id()', 'rid')],
    "export_object": [('var after_set: int = tex.get_reference_count()', 'weakref(tex)')],
    "ref_life": [('print("REF2_BORROW ", answer)', 'sid'), ('var lid := left.get_instance_id()', 'lid')],
    "logger_virtuals": [('var logger_ref: WeakRef = weakref(initial_logger)', 'logger_ref')],
    "audio_stream_virtuals": [('var weak: WeakRef = weakref(fixture)', 'weak')],
    "video_stream_virtuals": [('var playback_ref: WeakRef = weakref(playback)', 'playback_ref')],
    "bind_meta": [('holder.name = "Holder"', 'holder.get_instance_id()')],
    "signal_ownership": [('host.set_script(store_res)', 'host.get_instance_id()')],
}


def run(out, natural=False):
    out.mkdir(parents=True)
    env = ref.dotnet_env()
    with tempfile.TemporaryDirectory() as tmp:
        for lang in ("kotlin", "csharp"):
            kt = lang == "kotlin"
            engine = (ref.ROOT / "tools/Godot.app" if kt else ref.WORK / "editor/Godot_mono.app") / "Contents/MacOS/Godot"
            project = Path(tmp) / lang
            source = ref.ROOT / "test-project" if kt else ref.WORK / "project"
            subprocess.run(["cp", "-cR", source, project], check=True)
            if not kt:
                shutil.copy2(HERE / "Collector.cs", project / "scripts")
                if ref.run([ref.DOTNET, "build"], out / "build.log", cwd=project, env=env)[0]:
                    raise RuntimeError("Managed build failed")
            scenes = project / "scene"
            collector = "null" if kt else 'load("res://scripts/Collector.cs").new()'
            (scenes / "probe_result.gd").write_text((HERE / "finish.gd").read_text().replace("@COLLECTOR@", collector))
            store = "signal_ownership_store.kt" if kt else "SignalOwnershipStore.cs"
            (scenes / "rebind.gd").write_text((HERE / "rebind.gd").read_text().replace("@STORE@", store))
            code, result, _ = ref.run([engine, "--headless", "--path", project, "--quit-after", "600",
                                       "--script", "res://scene/rebind.gd"], out / f"{lang}-rebind.log", env=env, timeout=120)
            print(lang, "rebind", code, ref.prefixed(result, "REBIND "))
            for key, markers in MARKS.items():
                scene = key + "_probe"
                driver = scenes / (scene + ".gd")
                text = driver.read_text()
                for line, item in markers:
                    if text.count(line) != 1:
                        raise ValueError((scene, line))
                    text = text.replace(line, line + f'\n\tget_tree().set_meta("tracking", get_tree().get_meta("tracking", []) + [{item}])')
                driver.write_text(text)
                command = [engine, "--headless", "--path", project, "--quit-after", "900"]
                if natural:
                    command.extend(["--max-fps", "60"])
                command.append("res://scene/" + scene + ".tscn")
                if natural:
                    command.extend(["--", "--natural"])
                code, result, _ = ref.run(command, out / f"{lang}-{key}.log", env=env, timeout=120)
                print(lang, key, code, ref.prefixed(result, "LIFETIME "))


if __name__ == "__main__":
    run(Path(sys.argv[1]), natural="--natural" in sys.argv[2:])
    from verify import verify
    verify(Path(sys.argv[1]), natural="--natural" in sys.argv[2:])
