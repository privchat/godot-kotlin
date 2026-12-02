from pathlib import Path
import argparse
import atexit
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import tempfile

fixtures = Path(__file__).resolve().parent
repo = fixtures.parents[2]
parser = argparse.ArgumentParser(description='Exercise compiled Kotlin reload and Git Pull in one editor session.')
parser.add_argument('--before-build', type=Path, required=True)
parser.add_argument('--after-build', type=Path, required=True)
parser.add_argument('--evidence', type=Path, required=True)
args = parser.parse_args()
sys.path.insert(0, str(repo / 'parity'))
sys.path.insert(0, str(repo))
from editor_vcs import prepare, git
from linked_pull_recovery import journal_files

old_build = args.before_build.resolve(strict=True)
new_build = args.after_build.resolve(strict=True)
addon = Path('test-project/addons/godot-kotlin')
lib = Path('bin/debug/libgodot_kotlin_binding.dylib')
source = Path('binding/src/scripts/kotlin/break_store.kt')
engine = old_build / 'tools/Godot.app/Contents/MacOS/Godot'
author = ('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs(build):
    deployment = json.loads((build / 'logs/development/deployment.json').read_text())
    library = build / addon / lib
    script = build / source
    assert digest(library) == deployment['dylib_sha256'] and digest(script) == deployment['scripts'][source.name]
    return script, library


old_src, old_lib = inputs(old_build)
new_src, new_lib = inputs(new_build)
assert digest(old_src) != digest(new_src) and digest(old_lib) != digest(new_lib)
project_root = Path(tempfile.mkdtemp(prefix='godot-kt-rebuilt-pull-')).resolve()
atexit.register(shutil.rmtree, project_root)
primary = project_root / 'primary'
primary.mkdir()
(project_root / 'home').mkdir()
tracked = Path('scripts/break_store.kt')
(primary / tracked.parent).mkdir()
shutil.copyfile(old_src, primary / tracked)
(primary / 'reader.gd').write_text('extends Node\n# unrelated reader\n')
git(primary, 'init', '-qb', 'main')
git(primary, 'add', '--all')
git(primary, *author, 'commit', '-qm', 'base')
old = git(primary, 'rev-parse', 'HEAD').strip()
linked = project_root / 'linked'
git(primary, 'worktree', 'add', '-qb', 'checked-out', str(linked), old)
shutil.copyfile(new_src, primary / tracked)
git(primary, *author, 'commit', '-qam', 'incoming after native rebuild')
new = git(primary, 'rev-parse', 'HEAD').strip()
git(primary, 'update-ref', 'refs/remotes/origin/linked', new)
prepare(linked, old_build / addon, False)
linked_addon = linked / 'addons/godot-kotlin'
library = linked_addon / lib
hot = library.parent / 'hot'
hot.mkdir()
library.rename(hot / 'before.dylib')
shutil.copyfile(new_lib, hot / 'after.dylib')
library.symlink_to('hot/before.dylib')
(linked / 'project.godot').write_text('config_version=5\n[application]\nconfig/name="Rebuilt Kotlin Pull Witness"\n'
                                     '[editor_plugins]\nenabled=PackedStringArray('
                                     '"res://addons/probe/plugin.cfg")\n')
shutil.copytree(repo / 'editor-addons/kotlin-buffer-diff', linked / 'addons/kotlin-buffer-diff')
shutil.copyfile(fixtures / 'probe.gd', linked / 'addons/probe/probe.gd')
(linked / 'facts.json').write_text(json.dumps({'old_sha': digest(old_src), 'new_sha': digest(new_src), 'library': str(library), 'require_hint': True}))
tools = project_root / 'trusted-tools'
tools.mkdir()
for name in ('linked_pull_apply.py', 'linked_pull_recovery.py'):
    shutil.copyfile(repo / name, tools / name)
stamp = int(time.time()) - 60
os.utime(linked / tracked, times=(stamp, stamp))
os.utime(linked / 'reader.gd', times=(stamp, stamp))
primary_index = (primary / '.git/index').read_bytes()
refs = git(primary, 'show-ref')
admin = Path(git(linked, 'rev-parse', '--absolute-git-dir').strip())
linked_old_index = (admin / 'index').read_bytes()
options = {key: value for key, value in os.environ.items() if not key.startswith('GODOT_KOTLIN_VCS_')}
options.update(HOME=str(project_root / 'home'), GODOT_KOTLIN_EDITOR_LAUNCHER='1',
               GODOT_KOTLIN_LINKED_PULL_PYTHON=str(Path(sys.executable).resolve()),
               GODOT_KOTLIN_LINKED_PULL_TOOL=str(tools / 'linked_pull_apply.py'),
               GODOT_KOTLIN_VCS_WRITABLE_ROOT=str(linked), GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT=str(linked))
result = subprocess.run([str(engine), '--headless', '--path', str(linked), '--editor', '--max-fps', '45'],
                        env=options, cwd=linked, capture_output=True, text=True, timeout=70)
print(result.stdout, end='')
print(result.stderr, end='')
head = git(linked, 'rev-parse', 'HEAD').strip()
assert (primary / '.git/index').read_bytes() == primary_index
assert git(primary, 'show-ref') == (refs.replace(f'{old} refs/heads/checked-out', f'{new} refs/heads/checked-out') if head == new else refs)
assert (linked / 'reader.gd').read_bytes() == (primary / 'reader.gd').read_bytes()
if result.returncode == 0:
    assert head == new and digest(linked / tracked) == digest(new_src)
    assert git(linked, 'diff', '--quiet', '--', str(tracked)) == ''
    assert git(linked, 'diff', '--cached', '--quiet', '--', str(tracked)) == ''
    archive = admin / 'kotlin-pull-completed'
    records = json.loads((archive / 'manifest.json').read_text())
    [retained] = [(archive / slot).read_bytes() for path, slot, _ in journal_files(records) if path == tracked.as_posix()]
    assert retained == old_src.read_bytes()
    assert not any(line.startswith(('ERROR:', 'SCRIPT ERROR:')) for line in
                   (result.stdout + result.stderr).splitlines())
report = {'head': 'incoming' if head == new else 'original', 'kotlin_disk_sha256': digest(linked / tracked),
          'index_unchanged': (admin / 'index').read_bytes() == linked_old_index,
          'before': {'commit': git(old_build, 'rev-parse', 'HEAD').strip(), 'lib_sha256': digest(old_lib), 'source_sha256': digest(old_src)},
          'after': {'commit': git(new_build, 'rev-parse', 'HEAD').strip(), 'lib_sha256': digest(new_lib), 'source_sha256': digest(new_src)},
          'engine': digest(engine), 'exit': result.returncode}
args.evidence.write_text(json.dumps(report, indent=2) + '\n')
print('KT_REBUILT_PULL_GIT', json.dumps(report), flush=True)
raise SystemExit(result.returncode)
