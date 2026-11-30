#!/usr/bin/env python3
"""Compare portable PCK and ZIP exports using the pinned official .NET editor."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile
from zipfile import ZipFile

import csharp_reference as ref
import custom_export_platform as portable


def verify(archive, dest):
    ref.WORK.mkdir(parents=True, exist_ok=True)
    provenance = ref.provenance(archive)
    binary, editor = ref.unpack(archive, provenance)
    project = ref.WORK / 'data-project'
    project.mkdir(exist_ok=True)
    scripts = project / 'scripts'
    scripts.mkdir(exist_ok=True)
    shutil.copy2(ref.SOURCE / 'CSharpReference.csproj', project)
    shutil.copy2(ref.SOURCE / 'scripts/PortableDataExportReference.cs', scripts)
    nupkgs = binary.parent.parent / 'Resources/GodotSharp/Tools/nupkgs'
    (project / 'nuget.config').write_text(
        '<configuration><packageSources><clear/>' +
        f'<add key="GodotSharp" value="{nupkgs}" />' +
        '</packageSources></configuration>\n')
    (project / 'payload.tscn').write_text(portable.SCENE)
    (project / 'payload.gd').write_text(portable.PAYLOAD_SCRIPT)
    addon = project / 'addons/custom_platform'
    addon.mkdir(exist_ok=True, parents=True)
    (addon / 'plugin.cfg').write_text('[plugin]\nname="Portable data reference"\nscript="probe.gd"\n')
    (addon / 'probe.gd').write_text('''@tool
extends EditorPlugin
var platform: EditorExportPlatformExtension

func _enter_tree() -> void:
    platform = load("res://scripts/PortableDataExportReference.cs").new()
    add_export_platform(platform)

func _exit_tree() -> void:
    if platform:
        remove_export_platform(platform)
        platform = null
''')
    (project / 'project.godot').write_text(portable.PROJECT_CONFIG + '\n[dotnet]\nproject/assembly_name="CSharpReference"\n[editor_plugins]\nenabled=PackedStringArray("res://addons/custom_platform/plugin.cfg")\n')
    def preset(feature):
        (project / 'export_presets.cfg').write_text(f'''[preset.0]
name="{portable.PLATFORM}"
platform="{portable.PLATFORM}"
export_filter="scenes"
export_files=PackedStringArray("res://payload.tscn")
include_filter=""
exclude_filter=""
export_path=""
custom_features="{feature}"

[preset.0.options]
probe/reserved=false
''')

    preset('kotlin_pack')
    env = ref.dotnet_env()
    dest.mkdir(parents=True, exist_ok=True)
    runtime = ref.WORK / 'runtime'
    runtime.mkdir(exist_ok=True)
    records = []
    def run(name, args, cwd):
        log = dest / f'csharp-{name}.log'
        code, output, seconds = ref.run(args, log, cwd=cwd, env=env, timeout=180)
        records.append({'command': args, 'exit': code, 'seconds': seconds, 'log': log.name})
        return code, output

    code, output = run('build', [str(ref.DOTNET), 'build', str(project/'CSharpReference.csproj'), '-c', 'Debug'], project)
    assert code == 0, output
    code, output = run('import', [str(binary), '--headless', '--editor', '--path', str(project), '--import', '--quit-after', '150'], project)
    assert code == 0, output
    portable.clean(output, "C# editor preparation")
    cases = {}
    for valid in (True, False):
        preset('kotlin_pack' if valid else '')
        for kind,suffix in (('pack','.pck'),('zip','.zip')):
            label = ('valid' if valid else 'invalid') + '-' + kind
            path = ref.WORK/f'{label}{suffix}'
            path.unlink(missing_ok=True)
            code, output = run(label, [str(binary), '--headless', '--path', str(project), '--export-pack', portable.PLATFORM, str(path)], project)
            expected = f'CSHARP_DATA_EXPORT {kind} {0 if valid else 31}'
            assert expected in output and 'CSHARP_DATA_EXPORT initialized' in output and 'CSHARP_DATA_EXPORT cleaned' in output, output
            if not valid:
                assert code != 0 and not path.exists(), output
                cases[label] = {'exit': code, 'artifact': False, 'callback': expected}
                continue
            assert code == 0 and path.is_file(), output
            if kind == 'zip':
                with ZipFile(path) as package:
                    assert package.testzip() is None and 'project.binary' in package.namelist()
            else:
                assert path.read_bytes()[:4] == b'GDPC'
            runtime_code, runtime_output = run(label+'-runtime', [str(binary), '--headless', '--main-pack', str(path), '--quit-after', '300'], runtime)
            marker = portable.PAYLOAD + ' kotlin_platform=false kotlin_pack=true extension_loaded=false'
            assert runtime_code == 0 and marker in runtime_output, runtime_output
            cases[label] = {'exit': code, 'artifact': True, 'bytes': path.stat().st_size, 'sha256': ref.sha256(path),
                            'runtime_exit': runtime_code, 'marker': marker, 'callback': expected}
    preset('kotlin_pack')
    patch_logs = dest / "patches"
    patch_logs.mkdir(exist_ok=True)
    patches = portable.verify_patch_exports(binary, project, patch_logs, ref.WORK, csharp_env=env)
    (dest / "csharp-result.json").write_text(json.dumps({
        "provenance": provenance, "editor": editor, "steps": records, "cases": cases, "patches": patches,
    }, indent=2) + "\n")
    print('Official .NET portable PCK and ZIP export comparison passed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ref.ZIP)
    parser.add_argument("--logs", type=Path, default=ref.LOGS)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-csharp-portable-export-") as scratch:
        ref.WORK = Path(scratch).resolve()
        verify(args.archive.resolve(), args.logs.resolve())


if __name__ == "__main__":
    main()
