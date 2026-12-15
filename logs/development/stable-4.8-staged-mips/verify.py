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

    for folder in ('staged-original', 'staged-fixed', 'staged-metal'):
        backend = 'metal' if folder == 'staged-metal' else 'vulkan'
        runs = json.loads(read(folder + '/runs.json'))
        for mode in ('official', 'disabled', 'safe', 'separate'):
            enabled = mode in ('safe', 'separate')
            pair = []
            for language in ('kotlin', 'csharp'):
                key = language + '-' + mode
                data = read(folder + '/' + key + '.log')
                assert runs[key]['exit'] == 0
                rows = verify(data, enabled, mode == 'separate', folder == 'staged-original', backend)
                if enabled and language == 'kotlin':
                    verify_staged(data, rows)
                pair.append(rows)
            assert pair[0] == pair[1]
        print(folder, 'passed')

    for backend in ('vulkan', 'metal'):
        prefix = 'packs-' + backend + '/'
        products = json.loads(read(prefix + 'products.json'))
        assert products['debug']['library_uuid'] != products['release']['library_uuid']
        assert products['debug']['pck_sha256'] == products['release']['pck_sha256']
        for variant in ('debug', 'release'):
            check(read(prefix + variant + '-disabled.log'), variant, 'disabled', backend)
            for mode in ('safe', 'separate'):
                pending_rows(read(prefix + variant + '-pending-' + mode + '.log'), variant, backend)
                data = read(prefix + variant + '-' + mode + '.log')
                verify_staged(data, check(data, variant, mode, backend))
                cs = read(prefix + 'cs-' + mode + '.log')
                assert compute_rows(data, True, backend) == compute_rows(cs, False, backend)
                assert language_snapshots(data) == language_snapshots(cs)
                assert exit_rows(data) == exit_rows(cs)
            print(backend, variant, 'passed')
    for suffix in ('', '-release'):
        output = read('staged-export-macos' + suffix + '.log')
        assert sum(line.endswith(': passed') for line in output.splitlines()) == 65
        assert '65 probe scenes from the packed PCK' in output
