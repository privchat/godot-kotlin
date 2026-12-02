from pathlib import Path
import subprocess
import tempfile

script = Path(__file__).resolve()
host_path = Path('binding/compiler-tools/editor-completion/host.py')
repo = next(path for path in (script.parent / 'repo', *script.parents) if (path / host_path).is_file())
host = repo / host_path
prefix = ('package test.project\nimport proof.arguments.*\nimport proof.callbacks.*\n'
          'import proof.callbacks.Deferred as ChosenCallback\n')
cases = [
    ('receiver_leaf', 'fun inspect(step: Subject.(Int) -> Other): Int = 0\n', 'Subject', 0, '0', 'Types.kt'),
    ('param_leaf', 'fun inspect(step: (arg: Subject) -> Other): Int = 0\n', 'Subject', 0, '0', 'Types.kt'),
    ('result_leaf', 'fun inspect(step: ((Subject) -> Other)?): Int = 0\n', 'Other', 0, '0', 'Types.kt'),
    ('alias_leaf', 'fun inspect(step: ChosenCallback): Int = 0\n', 'ChosenCallback', 0, '0', 'Types.kt'),
    ('direct', 'fun inspect(step: (Subject) -> Other, item: Subject): Other = step(item)\n', 'step', 1, '4', 'buffer.kt'),
    ('qualified', 'fun inspect(step: Subject.(Int) -> Other, item: Subject): Other = item.step(3)\n', 'step', 1, '4', 'buffer.kt'),
    ('null_guard', 'fun inspect(step: ((Subject) -> Other)?, item: Subject): Other? = if (step != null) step(item) else null\n', 'step', 2, '4', 'buffer.kt'),
    ('alias_call', 'fun inspect(step: ChosenCallback, item: Subject): Other = step(item, 3)\n', 'step', 1, '4', 'buffer.kt'),
    ('overload', 'fun inspect(step: Subject.(Int) -> Other): Int = choose(step)\n', 'choose', 0, '1', 'Exact.kt'),
    ('bad_call', 'fun inspect(step: (Subject) -> Other): Other = step(3)\n', 'step', 1, None, None),
]
passed = True
with tempfile.TemporaryDirectory(prefix='godot-r142-function-direct-') as scratch:
    work = Path(scratch).resolve()
    sources = work / 'project/scripts'
    sources.mkdir(parents=True)
    (sources / 'Types.kt').write_text('package proof.callbacks\nclass Subject\nclass Other\n'
                                     'typealias Deferred = Subject.(Int) -> Other\n')
    (sources / 'Exact.kt').write_text('package proof.callbacks\nfun choose(step: Subject.(Int) -> Other): Int = 1\n')
    (sources / 'Broad.kt').write_text('package proof.callbacks\nfun choose(step: Any): Int = 0\n')
    (sources / 'debug_store.kt').write_text('')
    for index in range(260):
        (sources / f'Filler{index:03}.kt').write_text(f'package proof.arguments\nfun filler{index:03}() = 1\n')
    for label, body, leaf, occurrence, kind, file in cases:
        source = work / 'buffer.kt'
        result = work / 'answer'
        text = prefix + body
        source.write_text(text)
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
