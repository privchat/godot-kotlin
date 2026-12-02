from pathlib import Path
import subprocess
import tempfile

script = Path(__file__).resolve()
host_path = Path('binding/compiler-tools/editor-completion/host.py')
repo = next(path for path in (script.parent / 'repo', *script.parents) if (path / host_path).is_file())
host = repo / host_path
prefix = ('package test.project\nimport proof.arguments.*\nimport proof.contextual.*\n'
          'import proof.contextual.ContextCall as ChosenContextCall\n')
explicit = 'fun inspect(step: context(ContextEnv) (Int) -> Output, env: ContextEnv): Output = step(env, 3)\n'
ambient = 'context(_: ContextEnv) fun inspect(step: context(ContextEnv) (Int) -> Output): Output = step(3)\n'
extension = ('context(_: ContextEnv) fun inspect(step: context(ContextEnv) Target.(Int) -> Output, target: Target): Output'
             ' = target.step(3)\n')
renamed = 'context(_: ContextEnv) fun inspect(step: ChosenContextCall): Output = step(3)\n'
cases = [
    ('context_leaf', explicit, 'ContextEnv', 0, '0', 'Types.kt'),
    ('explicit_invoke', explicit, 'step', 1, '4', 'buffer.kt'),
    ('anonymous_invoke', ambient, 'step', 1, '4', 'buffer.kt'),
    ('extension_invoke', extension, 'step', 1, '4', 'buffer.kt'),
    ('renamed_type', renamed, 'ChosenContextCall', 0, '0', 'Types.kt'),
    ('renamed_invoke', renamed, 'step', 1, '4', 'buffer.kt'),
    ('suspended_invoke', ambient.replace('fun inspect(step: context','suspend fun inspect(step: suspend context'),
     'step', 1, '4', 'buffer.kt'),
    ('ambiguous_providers', ambient.replace('_: ContextEnv', '_: Left, _: Right'), 'step', 1, None, None),
    ('missing_provider', ambient.removeprefix('context(_: ContextEnv) '), 'step', 1, None, None),
]
passed = True
with tempfile.TemporaryDirectory(prefix='godot-r144-direct-') as scratch:
    work = Path(scratch).resolve()
    sources = work / 'project/scripts'
    sources.mkdir(parents=True)
    (sources / 'Types.kt').write_text('''package proof.contextual
open class ContextEnv
class Left : ContextEnv()
class Right : ContextEnv()
class Target
class Output
typealias ContextCall = context(ContextEnv) (Int) -> Output
''')
    (sources / 'debug_store.kt').write_text('')
    for index in range(260):
        (sources / f'Filler{index:03}.kt').write_text(f'package proof.arguments\nfun filler{index:03}() = 1\n')
    for label, body, leaf, occurrence, kind, file in cases:
        source = work / 'buffer.kt'
        result = work / 'answer'
        source.write_text(prefix + body)
        start = -1
        for _ in range(occurrence + 1):
            start = body.index(leaf, start + 1)
        offset = len((prefix + body[:start]).encode('utf-16-le')) // 2
        run = subprocess.run([host,source,result,sources.parent,f'--lookup={offset}:{offset+len(leaf)}','res://scripts/debug_store.kt'],
                             timeout=25,capture_output=True,text=True)
        rows = result.read_text().splitlines()
        correct = run.returncode == 0 and ((not rows) if kind is None else len(rows) >= 2 and
                  [kind, leaf] == rows[1].split()[:2] and (file in rows[1] if file == 'buffer.kt' else rows[2].endswith('res://scripts/' + file)))
        passed &= correct
        print(label, 'expected='+str(file), 'correct='+str(correct), 'result='+(' '.join(rows[:3])), flush=True)
assert passed
