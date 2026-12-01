#!/usr/bin/env python3
"""Run the public map values equality-removal ownership probe without a graphical display."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--out', type=Path, required=True)
p.add_argument('--modes', default=','.join(str(i) for i in range(9)))
a = p.parse_args()
modes = [int(i) for i in a.modes.split(',')]
a.out.mkdir(parents=True, exist_ok=True)
engine = ROOT / 'tools/Godot.app/Contents/MacOS/Godot'
env = dict(os.environ)
runs = []
for mode in modes:
    try:
        result = subprocess.run([engine, '--headless', '--disable-crash-handler', '--path', ROOT / 'test-project',
                             '--script', Path(__file__).with_name('probe.gd'), '--', str(mode)],
                            env=env, capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired as failure:
        result = subprocess.CompletedProcess([], 124, (failure.stdout or b'').decode(), (failure.stderr or b'').decode())
    raw = result.stdout + result.stderr
    case_counts = {key: int(value) for line in raw.splitlines() if 'script counters:' in line
                   for key, value in re.findall(r'(\w+)=(-?\d+)', line)}
    (a.out / f'case-{mode}.log').write_text(raw)
    (a.out / f'case-{mode}.json').write_text(json.dumps({'mode': mode, 'exit': result.returncode,
        'counters': case_counts}, indent=2) + '\n')
    runs.append(result)
output = ''.join(f'CASE {mode} EXIT {r.returncode}\n' + r.stdout + r.stderr for mode, r in zip(modes, runs))
(a.out / 'probe.log').write_text(output)
witnesses = [line for line in output.splitlines() if line.startswith('OWNED_VALUES_REMOVE_EQUALITY ')]
counts = {}
for line in output.splitlines():
    if '[godot-kotlin] script counters:' in line:
        for key, value in re.findall(r'(\w+)=(-?\d+)', line):
            counts[key] = counts.get(key, 0) + int(value)
valid = (all(r.returncode == 0 for r in runs) and len(witnesses) == len(modes)
         and not any('ERROR:' in line or 'leaked at exit' in line for line in output.splitlines())
         and counts.get('owned_live') == 0 and counts.get('prop_container_unheld') == 0
         and counts.get('prop_reconcile_take') == 0 and counts.get('prop_reconcile_drop') == 0)
data = {'passed': valid, 'headless': True, 'modes': modes, 'exits': [r.returncode for r in runs],
        'engine': subprocess.check_output([engine, '--version'], text=True).strip(),
        'witnesses': witnesses, 'counters': counts,
        'library_sha256': hashlib.sha256((ROOT / 'test-project/addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib').read_bytes()).hexdigest(),
        'log_sha256': hashlib.sha256((a.out / 'probe.log').read_bytes()).hexdigest()}
(a.out / 'result.json').write_text(json.dumps(data, indent=2) + '\n')
print('OWNED_VALUES_REMOVE_EQUALITY_RESULT', json.dumps({'passed': valid, 'modes': modes, 'exits': [r.returncode for r in runs], 'cases': len(witnesses)}))
raise SystemExit(not valid)
