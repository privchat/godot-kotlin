import json
import sys
import zipfile
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / 'parity/texture-async-mip-readback'))
from headless_metal import verify

with zipfile.ZipFile(here / 'logs.zip') as archive:
    inputs = []
    for folder in ('first', 'unfixed-baseline'):
        metadata = json.loads(archive.read(folder + '/inputs.json'))
        metadata.pop('csharp/.godot/mono/temp/bin/Debug/CSharpReference.dll')
        inputs.append(metadata)
        runs = json.loads(archive.read(folder + '/runs.json'))
        for mode in ('official', 'disabled', 'safe', 'separate'):
            pair = []
            for language in ('kotlin', 'csharp'):
                key = language + '-' + mode
                data = archive.read(folder + '/' + key + '.log')
                assert runs[key]['exit'] == 0 and runs[key]['sha256'] == runs[language + ('-official' if mode == 'official' else '-disabled')]['sha256']
                rows = verify(data.decode(), mode in ('safe', 'separate'), mode == 'separate',
                              folder == 'unfixed-baseline', 'vulkan')
                pair.append(rows)
            assert pair[0] == pair[1]
            print(folder, mode, len(rows), sum(' async=false ' in row for row in rows))
    assert inputs[0] == inputs[1]
