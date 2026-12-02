from pathlib import Path
import os
import subprocess
import tempfile

script = Path(__file__).resolve()
build_stamp = Path('binding/build/konan.txt')
repo = next(path for path in (script.parent / 'repo', *script.parents) if (path / build_stamp).is_file())
konan = Path((repo / build_stamp).read_text().strip())
java = '/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home/bin/java'
classpath = os.pathsep.join(map(str, [repo / 'binding/build/compiler-tools/godot-editor-completion.jar',
    konan / 'konan/lib/kotlin-native-compiler-embeddable.jar']))
source = '''package workflow
fun describe(): String {
    val cycle: String = "😃 outer"
    for (cycle in 0..<3) {
        val step: Int = cycle
    }
    do {
        val cycle: String = "inner"
    } while (cycle == "")
    return cycle
}
'''
lines = source.splitlines(keepends=True)
with tempfile.TemporaryDirectory(prefix='godot-r140-shape-') as directory:
    path = Path(directory) / 'buffer.kt'
    path.write_text(source)
    for label, index, expected in [('iteration_binding', 4, 4), ('do_condition_binding', 8, 8), ('restored_outer', 9, 3)]:
        leaf = 'cycle'
        start = len((''.join(lines[:index]) + lines[index][:lines[index].rindex(leaf)]).encode('utf-16-le')) // 2
        result = subprocess.run([java, '-Djava.awt.headless=true', '-cp', classpath, 'godot.completion.SourceLookupShape',
                                 path, str(start), str(start + len(leaf))], capture_output=True, text=True, check=True)
        lines_out = result.stdout.splitlines()
        lexical = [line.split('\t') for line in lines_out if line.startswith('LEXICAL\t')]
        assert len(lexical) == 1 and int(lexical[0][1]) == expected, result.stdout
        operators = {line.partition('\t')[2] for line in lines_out if line.startswith('NAME\t')}
        assert {'iterator', 'hasNext', 'next', 'rangeUntil'} <= operators, result.stdout
        print(f'{label} declaration_line={expected} exact_utf16={start}:{start+len(leaf)} operator_seeds=present', flush=True)
