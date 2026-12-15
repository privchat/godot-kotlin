from pathlib import Path
from zipfile import ZipFile
import json
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / 'parity/texture-async-mip-readback'))
from headless_metal import verify

with ZipFile(here / 'logs.zip') as z:
    assert z.testzip() is None
    assert b'Never signaled fence' in z.read('first.log')
    red = z.read('minimal/kotlin-separate.log')
    assert b'finalize' in red and b'2 ObjectDB instances were leaked' in red
    inputs = []
    for group in ('negative', 'final'):
        files = json.loads(z.read(group + '/inputs.json'))
        inputs.append({k: v for k, v in files.items() if not k.endswith('.dll')})
        runs = json.loads(z.read(group + '/runs.json'))
        reference = None
        for lang in ('kotlin', 'csharp'):
            for mode in ('official', 'disabled', 'safe', 'separate'):
                key = lang + '-' + mode
                run = runs[key]
                assert run['exit'] == 0 and '--headless' in run['args']
                text = z.read(group + '/' + key + '.log').decode()
                assert '6b1d9928d' in text and ('stable.official' in text or 'stable.mono.official' in text) == (mode == 'official')
                enabled = mode in ('safe', 'separate')
                rows = verify(text, enabled, mode == 'separate', group == 'negative')
                if enabled:
                    assert run['args'][run['args'].index('--render-thread') + 1] == mode
                    if reference is None:
                        reference = rows
                    assert rows == reference
        assert len(reference) == 7
    assert inputs[0] == inputs[1]
print("Verified 28 Metal transfers, 28 controls without mip fix, 8 dummy runs and two shutdown failures.")
