#!/usr/bin/env python3
"""Check SCENE teardown in verbose exports and shared metadata workflows."""
import argparse
import json
from pathlib import Path
import re
import sys
import tempfile


def shutdown_stats(output):
    releases = re.findall(r"^\[godot-kotlin\] scene metadata released: slots=(\d+) names=(\d+) hints=(\d+)$",
                          output, re.MULTILINE)
    orphans = output.count("Orphan StringName:")
    unclaimed = sum(map(int, re.findall(r"(\d+) unclaimed string names", output)))
    return {"releases": len(releases), "released": list(map(int, releases[0])) if releases else [],
            "orphans": orphans, "unclaimed": unclaimed,
            "passed": len(releases) == 1 and int(releases[0][1]) > 0 and not orphans and not unclaimed}


def prepare_reload(r, dev):
    import shutil
    p = r / "addons/probe"
    p.mkdir(parents=True, exist_ok=True)
    (r / '.godot').mkdir(exist_ok=True)
    (r / 'project.godot').write_text('config_version=5\n[application]\nconfig/name="MetadataShutdown"\n[editor_plugins]\nenabled=PackedStringArray("res://addons/probe/plugin.cfg")\n')
    (r / '.godot/extension_list.cfg').write_text('res://addons/godot-kotlin/godot_kotlin.gdextension\n')
    for f in ['addons/godot-kotlin/godot_kotlin.gdextension',
              'addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib',
              'scripts/method_meta_store.kt', 'scripts/tool_store.kt']:
        (r / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(dev.PROJECT / f, r / f)
    (p / 'plugin.cfg').write_text('[plugin]\nname="Probe"\ndescription="Reload"\nauthor="Kotlin"\nversion="1"\nscript="plugin.gd"\n')
    shutil.copy2(Path(__file__).with_name("metadata_reload.gd"), p / "plugin.gd")


def check_reload(ref, dev, env):
    r = ref.WORK / "reload"
    prepare_reload(r, dev)
    code, output, _ = ref.run([str(dev.ENGINE), "--headless", "--editor", "--verbose", "--disable-crash-handler",
                               "--path", str(r), "--quit-after", "1800"], ref.LOGS / "reload.log", env=env, timeout=180)
    releases = re.findall(r"scene metadata released: slots=(\d+) names=(\d+) hints=(\d+)", output)
    passed = (code == 0 and len(releases) == 3 and all(all(int(n) > 0 for n in row) for row in releases)
              and ref.prefixed(output, "TABLE_") == [
                  "TABLE_DEFAULT [5]", "TABLE_RELOAD 0 status=0", "TABLE_DEFAULT [5]",
                  "TABLE_RELOAD 1 status=0", "TABLE_DEFAULT [5]", "TABLE_RESULT passed=true"]
              and not re.search(r"ERROR:|Orphan StringName:|unclaimed string names|leaked at exit", output))
    return {"exit": code, "releases": releases, "passed": passed}


def main():
    import csharp_reference as ref
    sys.path.insert(0, str(ref.ROOT))
    import dev

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logs", required=True, type=Path)
    parser.add_argument("--mono-archive", type=Path, default=ref.ZIP)
    args = parser.parse_args()
    ref.LOGS = args.logs.resolve()
    ref.LOGS.mkdir(parents=True, exist_ok=True)
    report = {"probes": {}, "provenance": ref.provenance(args.mono_archive)}
    with tempfile.TemporaryDirectory() as work:
        # Use the same physical project path for MSBuild and Godot on macOS (/var -> /private/var).
        ref.WORK = Path(work).resolve()
        mono, report["editor"] = ref.unpack(args.mono_archive, report["provenance"])
        project, _ = ref.prepare_project(mono)
        env = ref.dotnet_env()
        for name, command in [
            ("build", [ref.DOTNET, "build", project / "CSharpReference.csproj", "-c", "Debug"]),
            ("import", [mono, "--headless", "--disable-crash-handler", "--path", project, "--import", "--quit-after", "120"]),
        ]:
            code, _, _ = ref.run(list(map(str, command)), ref.LOGS / f"{name}.log", cwd=project, env=env)
            report[name] = code
            if code:
                raise SystemExit(f"{name} failed with {code}")
        start = ref.kotlin_runtime_hashes(dev)
        report["input"] = start
        shared = [row for row in ref.PROBES if row[0].endswith("_meta_probe")]
        if not shared:
            raise RuntimeError("No shared metadata probes")
        for scene, _, prefix, frames in shared + [("Main", None, "PHASE1", 1200),
                                                  ("phase1b", None, "PHASE1B", 1200),
                                                  ("threaded_load", None, "THREADED", 1200)]:
            flags = ["--headless", "--disable-crash-handler", "--quit-after", str(frames), f"res://scene/{scene}.tscn"]
            code, out, _ = ref.run([str(dev.ENGINE), "--verbose", "--path", str(dev.PROJECT), *flags],
                                    ref.LOGS / f"{scene}.log", env=env, timeout=180)
            stats = shutdown_stats(out)
            result = "PHASE1_OK" if scene == "Main" else f"{prefix}_RESULT failures=0"
            lines = ref.prefixed(out, prefix)
            expected = ref.LOCK["godot_release"].replace("-", ".") + ".official." + ref.LOCK["engine_commit"][:9]
            errors = re.findall(r"^(?:SCRIPT |USER )?ERROR:.*$", out, re.M)
            # The existing phase1b diagnostic intentionally probes an unregistered class and
            # reports the engine's re-registration limitation separately from memory cleanup.
            row_errors = [
                "ERROR: Cannot get class 'NativeNode2D'.",
                "ERROR: Class 'NativeNode2D' can only be instantiated by editor.",
                "ERROR: Class type: 'NativeNode2D' is not instantiable.",
            ]
            if scene == "phase1b" and errors == row_errors and "PHASE1B_B7_DONE" in lines:
                report["phase1b_diagnostics"] = errors
                errors = []
            ok = (code == 0 and stats["passed"] and expected in out and lines.count(result) == 1
                  and lines[-1:] == [result] and not errors and "leaked at exit" not in out)
            row = {"exit": code, "shutdown": stats}
            if scene == "threaded_load":
                ok = ok and bool(re.search(r"load_off=[1-9]\d*", out)) and "instances_alive=0" in out
            if scene.endswith("_meta_probe"):
                cs, other, _ = ref.run([str(mono), "--path", str(project), *flags],
                                       ref.LOGS / f"cs-{scene}.log", env=env, timeout=180)
                traces = ref.prefixed(other, prefix)
                mismatch = ref.unexpected_trace_difference(scene, traces, lines)
                row.update(csharp_exit=cs, mismatch=mismatch, identical=lines == traces)
                diagnostics = re.findall(r"^(?:SCRIPT |USER )?ERROR:.*$", other, re.M)
                expected_diagnostics = []
                if scene == "method_meta_probe":
                    # Object.call on C# explicitly refuses both forms (see csharp_reference).
                    expected_diagnostics = [
                        f"SCRIPT ERROR: Invalid call. Nonexistent function '{method} (via call)' "
                        "in base 'Node2D (MethodMetaStore.cs)'."
                        for method in ("kotlin_default", "kotlin_vararg")
                    ]
                    ok = (ok and "METHOD_META_OMITTED call=<null> twin=8" in traces
                          and "METHOD_META_VARARG_CALL positional=<null>" in traces
                          and "METHOD_META_OMITTED call=8 twin=8" in lines
                          and "METHOD_META_VARARG_CALL positional=6" in lines)
                row["csharp_diagnostics"] = diagnostics
                ok = (ok and cs == 0 and traces.count(result) == 1 and traces[-1:] == [result]
                      and mismatch is None and diagnostics == expected_diagnostics)
            row["passed"] = bool(ok)
            report["probes"][scene] = row
            print(scene, row["passed"], flush=True)
        report["reload"] = check_reload(ref, dev, env)
        print("editor reload", report["reload"], flush=True)
        report["passed"] = (report["reload"]["passed"] and start == ref.kotlin_runtime_hashes(dev)
                            and start["built_library_sha256"] == start["deployed_library_sha256"]
                            and all(p["passed"] for p in report["probes"].values()))
        (ref.LOGS / "result.json").write_text(json.dumps(report, indent=2) + "\n")
        return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
