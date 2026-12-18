"""Compare reflected invocation contracts on the two official Godot hosts."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import csharp_reference as ref

out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True)
env = ref.dotnet_env()
with tempfile.TemporaryDirectory() as tmp:
    for lang in ("kotlin", "csharp"):
        managed = lang == "csharp"
        project = Path(tmp) / lang
        src = ref.WORK / "project" if managed else ref.ROOT / "test-project"
        subprocess.run(["cp", "-cR", src, project], check=True)
        shutil.copy2(HERE / "calls.gd", project)
        shutil.copy2(HERE / "dispatch.gd", project)
        if managed:
            shutil.copy2(ref.ROOT / "examples/call-transfer/ExplicitArguments.cs", project / "scripts")
            shutil.copy2(HERE / "DefaultBridge.cs", project / "scripts")
            shutil.copy2(HERE / "OrderProbe.cs", project / "scripts")
            shutil.copy2(HERE / "order.gd", project)
            for name in ("ArityStore.cs", "EnumMetaStore.cs"):
                shutil.copy2(HERE.parent / "csharp-reference/scripts" / name, project / "scripts")
            if ref.run([ref.DOTNET, "build"], out / "build.log", cwd=project, env=env)[0]:
                raise RuntimeError("managed build")
    engine = ref.WORK / "editor/Godot_mono.app/Contents/MacOS/Godot"
    code, text, _ = ref.run([engine, "--headless", "--path", Path(tmp) / "csharp", "--quit-after", "200",
                             "--script", "res://order.gd"], out / "order.log", env=env, timeout=90)
    if (code or "ERROR:" in text or "WARNING:" in text or "mono.official.6b1d9928d" not in text
            or ref.prefixed(text, "ORDER ") != ["ORDER integer_first type=2 result=int/7",
                                                "ORDER text_first type=4 result=text/七", "ORDER passed=true"]):
        raise RuntimeError("same-arity C# dispatch")
    print("C# same-arity reflection passed")
    for source in ("kotlin", "csharp", "expanded"):
        for action, lang in (("send", "csharp" if source == "expanded" else source), ("receive", "kotlin"), ("receive", "csharp")):
            engine = ref.WORK / "editor/Godot_mono.app" if lang == "csharp" else ref.ROOT / "tools/Godot.app"
            stem = f"{source}-{action}-{lang}"
            code, text, _ = ref.run([engine / "Contents/MacOS/Godot", "--headless", "--path", Path(tmp) / lang,
                                    "--quit-after", "200", "--script", "res://calls.gd", "--", lang, action,
                                    out / (source + ".bin"), source], out / (stem + ".log"), env=env, timeout=90)
            count = 16 if source != "csharp" else 7
            expected = f"CALLS {action} count={count} missing_defaults={9 if lang == 'csharp' else 0} failures=0"
            print(stem, code, ref.prefixed(text, "CALLS "))
            if source == "expanded" and action == "send" and ref.prefixed(text, "EXPANDED ") != ["EXPANDED defaults=10 refused=7"]:
                raise RuntimeError(stem)
            if len(ref.prefixed(text, "CONTRACT ")) != 2:
                raise RuntimeError(stem)
            if ref.prefixed(text, "DISPATCH ") != [f"DISPATCH count={9 if source != 'csharp' else 8}"]:
                raise RuntimeError(stem)
            if lang == "kotlin":
                if "instance_create=2 " not in text or "instance_free=2 " not in text:
                    raise RuntimeError("instance cleanup")
            elif ref.prefixed(text, "SOURCE_DEFAULTS ") != ["SOURCE_DEFAULTS checked=9"]:
                raise RuntimeError("C# defaults")
            if (code or "ERROR:" in text or "WARNING:" in text or "official.6b1d9928d" not in text
                    or ref.prefixed(text, "CALLS ") != [expected]):
                raise RuntimeError(stem)

if (out / "expanded.bin").read_bytes() != (out / "kotlin.bin").read_bytes():
    raise RuntimeError("expanded C# and Kotlin argument streams differ")
print("Expanded C# and Kotlin argument streams match byte for byte")
