import json
import sys
import zipfile
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / 'parity/texture-async-mip-readback'))
from headless_metal import verify, verify_staged
from export_metal import check, pending_rows, compute_rows, language_snapshots, exit_rows

with zipfile.ZipFile(here / 'logs.zip') as archive:
    def read(path):
        return archive.read(path).decode()

    for folder in ('plane-original3',):
        backend = 'vulkan'
        runs = json.loads(read(folder + '/runs.json'))
        for mode in ('official', 'disabled', 'safe', 'separate'):
            enabled = mode in ('safe', 'separate')
            pair = []
            for language in ('kotlin', 'csharp'):
                key = language + '-' + mode
                data = read(folder + '/' + key + '.log')
                assert runs[key]['exit'] == 0
                rows = verify(data, enabled, mode == 'separate', True, backend, archived=False)
                if enabled and language == 'kotlin':
                    verify_staged(data, rows)
                pair.append(rows)
            assert pair[0] == pair[1]
        print(folder, 'passed')

    for backend in ('vulkan', 'metal'):
        prefix = 'plane-' + backend + '/'
        products = json.loads(read(prefix + 'products.json'))
        assert products['debug']['library_uuid'] != products['release']['library_uuid']
        assert products['debug']['pck_sha256'] == products['release']['pck_sha256']
        for variant in ('debug', 'release'):
            check(read(prefix + variant + '-disabled.log'), variant, 'disabled', backend)
            for mode in ('safe', 'separate'):
                pending_rows(read(prefix + variant + '-pending-' + mode + '.log'), variant, backend)
                data = read(prefix + variant + '-' + mode + '.log')
                verify_staged(data, check(data, variant, mode, backend, archived=False))
                cs = read(prefix + 'cs-' + mode + '.log')
                assert compute_rows(data, True, backend) == compute_rows(cs, False, backend)
                assert language_snapshots(data) == language_snapshots(cs)
                assert exit_rows(data) == exit_rows(cs)
            print(backend, variant, 'passed')

    # Both failed exploratory runs stay separate from the 13-case acceptance.
    assert json.loads(read('plane-original/runs.json'))['kotlin-safe']['exit'] == 1
    assert 'TEXTURE_MIPS tiled bytes=176304 sync=true async=true' in read('plane-original/kotlin-safe.log')
    for language in ('kotlin', 'csharp'):
        sample = read('plane-original3/' + language + '-safe.log')
        for altered in (sample.replace('bytes=350548', 'bytes=350547'),
                        sample.replace('TEXTURE_MIPS pixel', 'TEXTURE_MIPS row'),
                        sample.replace('updated_sync=true', 'updated_sync=false', 1)):
            try:
                verify(altered, True, False, True, 'vulkan', archived=False)
            except ValueError:
                continue
            raise AssertionError('altered trace accepted')
