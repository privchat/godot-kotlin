"""Save and migrate a resource graph across Kotlin and .NET using official Godot."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import csharp_reference as ref

FILES = {"kotlin": "kotlin_named_packed_resources.kt", "csharp": "NamedPackedResourcesReference.cs"}


def run(out):
    out.mkdir(parents=True)
    env = ref.dotnet_env()
    with tempfile.TemporaryDirectory() as tmp:
        for lang, filename in FILES.items():
            project = Path(tmp) / lang
            src = ref.ROOT / "test-project" if lang == "kotlin" else ref.WORK / "project"
            subprocess.run(["cp", "-cR", src, project], check=True)
            if lang == "csharp":
                shutil.copy2(HERE.parent / "lifetime-transfer/Collector.cs", project / "scripts")
                shutil.copy2(HERE.parent / "csharp-reference/scripts" / filename, project / "scripts")
                if ref.run([ref.DOTNET, "build"], out / "build.log", cwd=project, env=env)[0]:
                    raise RuntimeError("Managed build failed")
            shutil.copy2(HERE / "transfer.gd", project / "scene")
            (project / "scene/packed_base.gd").write_text(
                (HERE / "probe.gd").read_text().replace(FILES["kotlin"], filename))

        def launch(lang, stem, mode):
            app = ref.ROOT / "tools/Godot.app" if lang == "kotlin" else ref.WORK / "editor/Godot_mono.app"
            code, text, _ = ref.run([app / "Contents/MacOS/Godot", "--headless", "--path", Path(tmp) / lang,
                                     "--quit-after", "300", "--script", "res://scene/transfer.gd", "--", mode],
                                    out / (stem + ".log"), env=env, timeout=90)
            print(stem, code, ref.prefixed(text, "BUNDLE "))
            if (code or f"BUNDLE {mode} errors=0" not in text or "ERROR:" in text or "WARNING:" in text
                    or "6b1d9928d" not in text or "4.8.stable" not in text):
                raise RuntimeError(stem)
            if lang == "kotlin":
                count = 2 if mode == "write" else 10
                if not {f"instance_create={count}", f"instance_free={count}", "instances_alive=0"} <= set(text.split()):
                    raise RuntimeError("Unbalanced resource lifetime")

        for source, name in FILES.items():
            launch(source, source, "write")
            original = (Path(tmp) / source / "bundle.tres").read_text()
            (out / (source + ".tres")).write_text(original)
            if original.count("res://scripts/" + name) != 1:
                raise ValueError(name)
            for target, dest in FILES.items():
                project = Path(tmp) / target
                data = original
                if source != target:
                    data = re.sub(r' uid="uid://[^"]+"', '', data).replace("res://scripts/" + name, "res://scripts/" + dest)
                (project / "incoming.tres").write_text(data)
                stem = source + "-" + target
                launch(target, stem, "read")
                for filename in ("roundtrip.res", "roundtrip.tres", "empty.res", "empty.tres"):
                    shutil.copy2(project / filename, out / (stem + "-" + filename))


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
