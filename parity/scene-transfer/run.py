"""Run after csharp_reference.py --only-shared; each write and read uses a fresh process."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import csharp_reference as ref
from composed import exercise, verify_composed
from verify import verify


def run(out):
    report = json.loads((ref.ROOT / "logs/development/shared-scenes/report.json").read_text())
    engines = {"kotlin": ref.ROOT / "tools/Godot.app/Contents/MacOS/Godot",
               "csharp": ref.WORK / "editor/Godot_mono.app/Contents/MacOS/Godot"}
    projects = {"kotlin": ref.ROOT / "test-project", "csharp": ref.WORK / "project"}
    native = report["kotlin_runtime"]["begin"]
    hashes = {engines["kotlin"]: native["engine_sha256"], engines["csharp"]: report["editor"]["binary_sha256"],
              projects["kotlin"] / "addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib": native["deployed_library_sha256"],
              projects["csharp"] / ".godot/mono/temp/bin/Debug/CSharpReference.dll": report["steps"][0]["assembly_sha256"]}
    def validate():
        if not report["passed"] or any(ref.sha256(path) != digest for path, digest in hashes.items()):
            raise RuntimeError("Refresh the shared reference first")
    validate()
    out.mkdir(parents=True, exist_ok=False)
    (out / "inputs.json").write_text(json.dumps({str(k): v for k, v in hashes.items()}, indent=2))
    def translate(source, target, text):
        names = ["export_scalar_store", "null_slot_store"]
        if not text.startswith("[gd_scene"):
            names.append("null_semantics_store")
        for name in names:
            paths = {"kotlin": f"res://scripts/{name}.kt", "csharp": f"res://scripts/{ref.SCRIPTS[name]}.cs"}
            if text.count(paths[source]) != 1:
                raise ValueError(paths[source])
            text = text.replace(paths[source], paths[target])
        return text
    for lang in engines:
        (out / (lang + ".gd")).write_text(translate("kotlin", lang, (HERE / "transfer.gd").read_text()))
    def invoke(lang, action, path, case):
        code, text, _ = ref.run([engines[lang], "--headless", "--path", projects[lang], "--quit-after", "100",
                                "--script", out / (lang + ".gd"), "--", action, path, case, HERE / "checked_int32.gd"],
                               path.with_suffix("." + action + ".log"), env=ref.dotnet_env(), timeout=60)
        print(path.stem, action, code, ref.prefixed(text, "TRANSFER"))
    def preflight(path, rules=HERE / "rules.json"):
        log = path.with_suffix(".guard.log")
        status, text, _ = ref.run([engines["kotlin"], "--headless", "--path", projects["kotlin"],
                                   "--script", HERE / "preflight.gd", "--", path, rules],
                                  log, env=ref.dotnet_env(), timeout=60)
        print(path.stem, "guard", status, ref.prefixed(text, "PREFLIGHT"))
    for source in engines:
        for case in ("normal", "edge"):
            original = out / f"{source}-{case}.tscn"
            invoke(source, "write", original, case)
            for target in engines:
                path = out / f"{source}-{case}-{target}.tscn"
                path.write_text(translate(source, target, original.read_text()))
                if target == "kotlin":
                    preflight(path)
                # Deliberately load rejected fixtures only to measure unguarded engine behaviour.
                invoke(target, "read", path, case)
    normal = (out / "kotlin-normal-kotlin.tscn").read_text()
    for name, value in (("min", -2147483648), ("max", 2147483647), ("under", -2147483649), ("over", 2147483648)):
        path = out / (name + ".tscn")
        path.write_text(normal.replace("lives = 7", f"lives = {value}"))
        preflight(path)
    missing = out / "missing.tscn"
    missing.write_text(normal.replace("lives = 7", ""))
    preflight(missing)

    def load_scene(lang, path):
        code, text, _ = ref.run([engines[lang], "--headless", "--path", projects[lang], "--quit-after", "100",
                                 "--script", HERE / "composed.gd", "--", path],
                                path.with_suffix(".branches.log"), env=ref.dotnet_env(), timeout=60)
        print(path.stem, code, ref.prefixed(text, "COMPOSED"))

    exercise(out, preflight, load_scene)
    verify(out)
    verify_composed(out)
    validate()


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
