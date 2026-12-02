from pathlib import Path
import subprocess
import tempfile

script = Path(__file__).resolve()
host_path = Path('binding/compiler-tools/editor-completion/host.py')
repo = next(path for path in (script.parent / 'repo', *script.parents) if (path / host_path).is_file())
host = repo / host_path
prefix = 'package test.project\nimport proof.arguments.*\nimport proof.scoped.*\n'
context = 'context(service: ScopedService)\nfun inspect(): Int = service.rank(3)\n'
suspend = 'suspend fun inspect(service: ScopedService): Int = service.suspendRank(3)\n'
bound = 'context(service: ScopedService)\nsuspend fun inspect(): Int = chooseDeferred(3)\n'
callback = 'suspend fun inspect(step: suspend (ScopedService) -> ScopedOutput, value: ScopedService): ScopedOutput = step(value)\n'
shadowed = ("context(service: ScopedService)\nfun inspect(flag: Boolean): Int {\n"
            "    if (flag) {\n        val service: ScopedShadow = ScopedShadow()\n"
            "        return service.rank(3)\n    }\n    return service.rank(3)\n}\n")
cases = [
    ('named_receiver', context, 'rank', 0, '1', 'ScopedServices.kt'),
    ('named_slot', context, 'service', 1, '4', 'buffer.kt'),
    ('named_type', context, 'ScopedService', 0, '0', 'ScopedServices.kt'),
    ('suspend_member', suspend, 'suspendRank', 0, '1', 'ScopedServices.kt'),
    ('both_effects', bound, 'chooseDeferred', 0, '1', 'ZDeferredExact.kt'),
    ('suspend_invoke', callback, 'step', 1, '4', 'buffer.kt'),
    ('suspend_type', callback, 'ScopedOutput', 0, '0', 'ScopedServices.kt'),
    ('context_shadowed_inside', shadowed, 'rank', 0, '1', 'ScopedShadow.kt'),
    ('context_restored_after', shadowed, 'rank', 1, '1', 'ScopedServices.kt'),
    ('ambiguous_scope', bound.replace('service: ScopedService','first: ScopedLeft, second: ScopedRight'),
     'chooseDeferred', 0, None, None),
    ('outside_suspend', suspend.replace('suspend fun inspect', 'fun inspect'), 'suspendRank', 0, None, None),
]
passed = True
with tempfile.TemporaryDirectory(prefix='godot-r143-direct-') as scratch:
    work = Path(scratch).resolve()
    sources = work / 'project/scripts'
    sources.mkdir(parents=True)
    (sources / 'ScopedServices.kt').write_text('''package proof.scoped
open class ScopedService {
    fun rank(value: Int): Int = value
    suspend fun suspendRank(value: Int): Int = value
}
class ScopedOutput
class ScopedLeft : ScopedService()
class ScopedRight : ScopedService()
''')
    (sources / 'ZDeferredExact.kt').write_text('package proof.scoped\ncontext(service: ScopedService)\nsuspend fun chooseDeferred(value: Int): Int = value\n')
    (sources / 'ADeferrredBroad.kt').write_text('package proof.scoped\ncontext(service: ScopedService)\nsuspend fun chooseDeferred(value: Any): Int = 0\n')
    (sources / 'ScopedShadow.kt').write_text('package proof.scoped\nclass ScopedShadow { fun rank(value: Int): Int = 7 }\n')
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
