from pathlib import Path
import subprocess
import tempfile

script = Path(__file__).resolve()
host_path = Path('binding/compiler-tools/editor-completion/host.py')
repo = next(path for path in (script.parent / 'repo', *script.parents) if (path / host_path).is_file())
host = repo / host_path
prefix = ('package test.project\nimport proof.arguments.*\nimport proof.generics.*\n'
          'import proof.generics.LexicalItem as ChosenItem\n')
normal = 'fun inspect(box: proof.generics.Outer<Int>.Inner<GenericBox<ChosenItem?>>, enabled: Boolean): Int = when (enabled) { true -> box.tag(3); false -> 0 }\n'
with tempfile.TemporaryDirectory(prefix='godot-r141-type-direct-') as scratch:
    work = Path(scratch).resolve()
    sources = work / 'project/scripts'
    sources.mkdir(parents=True)
    (sources / 'Types.kt').write_text('package proof.generics\nclass GenericBox<T>(val value:T)\n'
        'class Outer<T> { inner class Inner<U> { fun tag(value: Int): Int = value } }\n')
    (sources / 'Lexical.kt').write_text('package proof.generics\nclass LexicalItem\n')
    (sources / 'debug_store.kt').write_text('')
    for index in range(260):
        (sources / f'Filler{index:03}.kt').write_text(f'package proof.arguments\nfun filler{index:03}() = 1\n')
    cases = [(leaf, normal, kind, file) for leaf, kind, file in (
        ('ChosenItem', '0', 'Lexical.kt'), ('Outer', '0', 'Types.kt'), ('Inner', '0', 'Types.kt'), ('tag', '1', 'Types.kt'))]
    cases += [('tag', normal.replace('Inner<GenericBox<ChosenItem?>>','Inner<GenericBox<ChosenItem?>, String>'), None, None)]
    for leaf, body, kind, file in cases:
        source = work / 'buffer.kt'
        result = work / 'answer'
        text = prefix + body
        source.write_text(text)
        offset = len(text[:text.rindex(leaf)].encode('utf-16-le')) // 2
        run = subprocess.run([host,source,result,sources.parent,f'--lookup={offset}:{offset+len(leaf)}','res://scripts/debug_store.kt'],
                             timeout=25,capture_output=True,text=True)
        rows = result.read_text().splitlines()
        assert run.returncode == 0, run.stderr
        if kind is not None:
            assert [kind, leaf] == rows[1].split()[:2] and rows[2].endswith('res://scripts/' + file), rows
        else:
            assert not rows, rows
        print(leaf, 'expected='+str(file), 'process_exit='+str(run.returncode), 'result='+(' '.join(rows[:3])), flush=True)
