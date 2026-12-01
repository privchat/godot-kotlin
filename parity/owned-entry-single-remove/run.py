#!/usr/bin/env python3
"""Run the public map-view ownership probe without a graphical display."""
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
a = p.parse_args()
a.out.mkdir(parents=True, exist_ok=True)
engine = ROOT / 'tools/Godot.app/Contents/MacOS/Godot'
env = dict(os.environ)
result = subprocess.run([engine, '--headless', '--disable-crash-handler', '--path', ROOT / 'test-project',
                         '--script', Path(__file__).with_name('probe.gd')],
                        env=env, capture_output=True, text=True, timeout=60)
output = result.stdout + result.stderr
(a.out / 'probe.log').write_text(output)
witnesses = [line for line in output.splitlines() if line.startswith('OWNED_ENTRY_SINGLE_REMOVE ')]
counters = next((line for line in output.splitlines() if '[godot-kotlin] script counters:' in line), '')
counts = {key: int(value) for key, value in re.findall(r'(\w+)=(\d+)', counters)}
valid = (result.returncode == 0 and len(witnesses) == 29
         and not any('ERROR:' in line or 'leaked at exit' in line for line in output.splitlines())
         and counts.get('owned_live') == 0 and counts.get('prop_container_unheld') == 0
         and counts.get('prop_reconcile_take') == 0 and counts.get('prop_reconcile_drop') == 0)
data = {'passed': valid, 'headless': True, 'exit': result.returncode,
        'engine': subprocess.check_output([engine, '--version'], text=True).strip(),
        'witnesses': witnesses, 'counters': counts,
        'library_sha256': hashlib.sha256((ROOT / 'test-project/addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib').read_bytes()).hexdigest(),
        'log_sha256': hashlib.sha256((a.out / 'probe.log').read_bytes()).hexdigest()}
(a.out / 'result.json').write_text(json.dumps(data, indent=2) + '\n')
print('OWNED_ENTRY_SINGLE_REMOVE_RESULT', json.dumps({'passed': valid, 'exit': result.returncode, 'cases': len(witnesses)}))
raise SystemExit(not valid)
