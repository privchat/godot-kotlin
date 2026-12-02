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
fun describe(enabled: Boolean): String {
    val caption: String = "😃 outer"
    if (enabled) {
        val caption: String = caption
        return caption
    }
    return caption
}
'''
lines = source.splitlines(keepends=True)
with tempfile.TemporaryDirectory(prefix='godot-r138-shape-') as directory:
    path = Path(directory) / 'buffer.kt'
    path.write_text(source)
    for label, index, expected in [('initializer_uses_outer', 4, 3), ('inner_branch', 5, 5), ('outer_restored', 7, 3)]:
        start = len((''.join(lines[:index]) + lines[index][:lines[index].rindex('caption')]).encode('utf-16-le')) // 2
        result = subprocess.run([java, '-Djava.awt.headless=true', '-cp', classpath, 'godot.completion.SourceLookupShape',
                                 path, str(start), str(start + len('caption'))], capture_output=True, text=True, check=True)
        lexical = [line.split('\t') for line in result.stdout.splitlines() if line.startswith('LEXICAL\t')]
        assert len(lexical) == 1 and int(lexical[0][1]) == expected, result.stdout
        print(f'{label} declaration_line={expected} exact_utf16={start}:{start+len("caption")}', flush=True)
    safe = ('package workflow\nfun describeSafe(item: String?, enabled: Boolean): Int = '
            'if (enabled) { item?.length ?: 0 } else 0\n')
    path.write_text(safe)
    start = len(safe[:safe.index('length')].encode('utf-16-le')) // 2
    result = subprocess.run([java, '-Djava.awt.headless=true', '-cp', classpath, 'godot.completion.SourceLookupShape',
                             path, str(start), str(start + len('length'))], capture_output=True, text=True, check=True)
    output = result.stdout.splitlines()
    assert output[0].endswith('\tread\tlength\tlexical\t') and 'NAME\tlength' in output
    print(f'safe_property actual_selector=true exact_utf16={start}:{start+len("length")}', flush=True)
