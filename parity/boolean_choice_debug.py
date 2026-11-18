"""Exercise continuation locals through Boolean-valued if/when guards in the real debugger."""
from pathlib import Path
import argparse
import os
import re
import subprocess


def verify(root: Path, *, red=False):
    source = (root / 'test-project/scripts/boolean_choice_store.kt').read_text().splitlines()
    anchors = ('ifScalar(count + calls + delta),', 'whenScalar(count + calls + delta),',
               'opaqueScalar(count + calls + delta),')
    sites = [next(i + 1 for i, line in enumerate(source) if line.strip() == anchor) for anchor in anchors]
    command = [str(root / 'tools/Godot.app/Contents/MacOS/Godot'), '--headless', '-d', '-b',
               ','.join(f'res://scripts/boolean_choice_store.kt:{line}' for line in sites),
               '--path', str(root / 'test-project'), 'res://scene/boolean_choice_probe.tscn']
    env = os.environ.copy()
    env['GODOT_KOTLIN_PROBE'] = 'boolean_choice_probe'
    result = subprocess.run(command, env=env, input='lv\nc\n' * 12, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, timeout=120, cwd=root)
    output = result.stdout
    log = root / 'logs/development/boolean-choice-debug.log'
    log.write_text(output)
    stops = re.findall(r'^\*Frame 0 - (.*)$', output, re.M)
    snapshots = re.findall(r'^Enter "help" for assistance\.\ndebug> (.*?)\ndebug>', output, re.M | re.S)
    expected_stops = [f"res://scripts/boolean_choice_store.kt:{line} in function 'kotlin_choice'"
                      for _ in range(4) for line in sites]
    assert result.returncode == 0, f'exit {result.returncode}, see {log}'
    assert 'BOOLEAN_CHOICE_RESULT failures=0' in output and 'BOOLEAN_CHOICE_FAIL' not in output, log
    assert not re.search(r'ERROR:|handle_crash', output), log
    assert stops == expected_stops, f'{stops}, see {log}'
    assert len(snapshots) == 12, log
    assert 'PROBE_CLEANUP scene=boolean_choice_probe failures=0' in output, log
    expected = []
    for n in range(4):
        first_count = 13 if n == 2 else 11
        second_count = 17 if n == 3 else 19
        third_count = 23 if n == 3 else 29
        first = 2 * first_count + 8
        second = 2 * second_count + 9
        trace = 'LR' if n % 2 == 0 else 'RR'
        expected.extend([
            f"n: {n}\ncalls: {0 if red else 1}\ncount: {first_count}\ndelta: {2 if red else 7}",
            f"n: {n}\ncalls: {1 if red else 2}\nfirst: {first}\ncount: {second_count}\ndelta: {2 if red else 7}",
            # The opaque guard retains the statement snapshot while its original operand
            # calls preserve the LR/RR witness. Only provably pure choices gain live locals.
            f"n: {n}\ncalls: 2\nfirst: {first}\nsecond: {second}\ntrace: {trace}\ncount: {third_count}\ndelta: 2",
        ])
    if snapshots != expected:
        mismatches = [(i, got, want) for i, (got, want) in enumerate(zip(snapshots, expected)) if got != want]
        raise RuntimeError(f'Boolean choice locals differ at {mismatches[:2]}, see {log}')
    print(f'BOOLEAN_CHOICE_DEBUG {"red" if red else "green"} exit=0 stops={len(stops)} log={log}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--red', action='store_true')
    args = parser.parse_args()
    verify(args.root.resolve(), red=args.red)
