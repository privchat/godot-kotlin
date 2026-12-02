"""Verify when the ordinary PSI witness is admitted. This does not invoke Kotlin."""
from pathlib import Path
import runpy
import tempfile

host_path = Path('binding/compiler-tools/editor-completion/host.py')
script = Path(__file__).resolve()
roots = (script.parent / 'repo', *script.parents)
root = next(root for root in roots if (root / host_path).is_file())
host = runpy.run_path(str(root / host_path))
with tempfile.TemporaryDirectory(prefix='godot-r137-budget-') as scratch:
    work = Path(scratch).resolve()
    ordinary = 'package test.project\nfun lookup(value: String): Int = value.length\n'
    buffer = work / 'buffer.kt'
    buffer.write_text(ordinary)
    offset = ordinary.index('length')

    for label, files, tail, expected in [('small', 1, 0, 0), ('file_limit', 260, 0, 1),
                                         ('byte_limit', 2, 1200 * 1024, 1)]:
        project = work / label
        source_path = project / 'scripts'
        source_path.mkdir(parents=True)
        for i in range(files):
            (source_path / f'Filler{i}.kt').write_text(f'package test.project\nfun filler{i}() = 1\n'
                                                       + ('// ' + 'x' * tail if tail else ''))
        selected = work / f'copy-{label}'
        selected.mkdir()
        requests = []

        def request():
            requests.append(True)

        _files, complete, _jump = host['project_sources'](
            project, [], selected, [buffer], caret=('length',), lookup=f'{offset}:{offset+6}',
            ordinary_lookup_shape=request)
        print(f'{label} complete={complete} ordinary_psi_requests={len(requests)}', flush=True)
        assert len(requests) == expected

    scope_functions = host['project_sources'].__globals__
    witness = host['LookupShape']('read', 'length', None, (),
        host['LambdaDependencies']({'String'}, set(), set(), set()), set(), lexical=True)
    addressed = []

    def incomplete_witness(*args):
        addressed.append('psi')
        return False

    def legacy_must_not_authorize(*args, **kwargs):
        addressed.append('legacy')
        return True

    scope_functions['psi_jump_scope_proven'] = incomplete_witness
    scope_functions['jump_scope_proven'] = legacy_must_not_authorize
    strict = work / 'copy-strict'
    strict.mkdir()
    _files, complete, jump = host['project_sources'](
        work / 'file_limit', [], strict, [buffer], caret=('length',), lookup=f'{offset}:{offset+6}',
        ordinary_lookup_shape=lambda: witness)
    print(f'incomplete_witness complete={complete} jump={jump} traced={addressed}', flush=True)
    assert not complete and not jump and addressed == ['psi']
