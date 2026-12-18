"""Test persistent signal wiring across official 4.8 script backends."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import csharp_reference as ref

FILES = {"kotlin": ("member_meta_store.kt", "signal_ownership_store.kt"),
         "csharp": ("MemberMetaStore.cs", "SignalOwnershipStore.cs")}


def run(out):
    out.mkdir(parents=True)
    env = ref.dotnet_env()
    with tempfile.TemporaryDirectory() as tmp:
        def launch(lang, stem, *args):
            engine = (ref.ROOT / "tools/Godot.app" if lang == "kotlin" else ref.WORK / "editor/Godot_mono.app")
            code, text, _ = ref.run([engine / "Contents/MacOS/Godot", "--headless", "--path", Path(tmp) / lang,
                                     "--quit-after", "300", "--script", "res://scene/transfer.gd", "--", *args],
                                    out / (stem + ".log"), env=env, timeout=90)
            print(stem, code, ref.prefixed(text, "RESULT "))
            if code or f"RESULT {args[0]} failures=0" not in text or "ERROR:" in text or "WARNING:" in text:
                raise RuntimeError(stem)

            if "6b1d9928d" not in text or "4.8.stable" not in text:
                raise RuntimeError("Expected official 4.8 stable")
            if args[0] == "load":
                if ref.prefixed(text, "TRANSFER ") != [f"TRANSFER {i} released=15" for i in range(3)]:
                    raise RuntimeError("Incomplete re-entry check")
                if lang == "kotlin" and ("instance_create=45 " not in text or "instance_free=45 " not in text):
                    raise RuntimeError("Kotlin script lifetime mismatch")

        for lang, files in FILES.items():
            project = Path(tmp) / lang
            src = ref.ROOT / "test-project" if lang == "kotlin" else ref.WORK / "project"
            subprocess.run(["cp", "-cR", src, project], check=True)
            shutil.copy2(HERE / "transfer.gd", project / "scene")
            if lang == "csharp":
                for name in files:
                    shutil.copy2(HERE.parent / "csharp-reference/scripts" / name, project / "scripts")
                if ref.run([ref.DOTNET, "build"], out / "build.log", cwd=project, env=env)[0]:
                    raise RuntimeError("Managed build failed")
            launch(lang, lang, "save", "res://wire.tscn", *("res://scripts/" + f for f in files))
            shutil.copy2(project / "wire.tscn", out / (lang + ".tscn"))
        for sender, originals in FILES.items():
            for target, names in FILES.items():
                text = (out / (sender + ".tscn")).read_text()
                if sender != target:
                    text = re.sub(r' uid="uid://[^"]+"', '', text)
                    for src, dst in zip(originals, names, strict=True):
                        if text.count("res://scripts/" + src) != 1:
                            raise ValueError(src)
                        text = text.replace("res://scripts/" + src, "res://scripts/" + dst)
                stem = sender + "-" + target
                (out / (stem + ".tscn")).write_text(text)
                (Path(tmp) / target / "receive.tscn").write_text(text)
                launch(target, stem, "load", "res://receive.tscn")


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
