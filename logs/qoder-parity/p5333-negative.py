#!/usr/bin/env python3
"""P5-333 (matrix 1.8 输入) — named checks over the archived two-sided negative cycle and the C# harness run.

Reads ONLY archives under logs/qoder-parity/p5333-* plus the two live source files and the C# work copy, so it
re-runs without rebuilding anything. Every check is named; a false check is a failure, not a skip.

The mutation on both sides is the same one: kotlin_midi sets midi.channel = 2 instead of 1. It is a pure
constant offset on a value the driver hands in, it compiles in both languages, it leaves no engine state behind,
and the cell compares exactly (no tolerance can absorb it). InputEventMIDI::as_text includes the channel, so the
intended failure surface is channel=false text=false chan=false — measured, not predicted.
"""
import hashlib
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
ARC = ROOT / 'logs' / 'qoder-parity'
WORK = pathlib.Path('/Users/brian/projects/MMORPG/godot-kotlin-csharp-work')
PEER = pathlib.Path('/Users/brian/projects/MMORPG/godot')

checks = {}


def check(name, condition, detail=''):
    checks[name] = {'ok': bool(condition), 'detail': str(detail)}


def read(name):
    return (ARC / name).read_text(encoding='utf-8')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def lines(text, prefix='INPUT_'):
    return [l for l in text.splitlines() if l.startswith(prefix)]


def exit_of(text):
    m = re.findall(r'^\[exit (-?\d+)\]$', text, re.M)
    return int(m[-1]) if m else None


def dev_exit(text):
    m = re.findall(r'DEVELOPMENT_EXIT_CODE=(-?\d+)', text)
    return int(m[-1]) if m else None


CRASH = ('handle_crash', 'SIGSEGV', 'ScopedGlobalMutexLock', 'Segmentation fault')


def crash_free(text):
    return not any(s in text for s in CRASH)


def engine_errors(text):
    return [l for l in text.splitlines() if l.startswith('ERROR:') or l.startswith('SCRIPT ERROR:')]


def ledger(text):
    row = [l for l in text.splitlines() if l.startswith('[godot-kotlin] script counters:')]
    if len(row) != 1:
        return None
    keys = ('instances_alive', 'script_refs_held', 'pending_release', 'owned_live', 'conn_live',
            'conn_handout_live', 'cb_held_live', 'boundary', 'err_invalid_argument')
    out = {}
    for k in keys:
        m = re.search(r'(?<![A-Za-z_])' + k + r'=(-?\d+)', row[0])
        out[k] = int(m.group(1)) if m else None
    return out


def criterion(text):
    """The 15 INPUT_ lines the mutation must not touch: 17 total minus MIDI and RESULT (FAIL is red-only)."""
    return [l for l in lines(text)
            if not l.startswith(('INPUT_MIDI', 'INPUT_RESULT', 'INPUT_FAIL'))]


def only_addition(green, red):
    """The red run may add the target FAIL and change the mutated cell + RESULT; nothing else may move."""
    g, r = criterion(green), criterion(red)
    removed = [l for l in lines(green) if l not in lines(red)]
    added = [l for l in lines(red) if l not in lines(green)]
    return g == r, removed, added


# ---------------------------------------------------------------- archives exist
NAMES = ['p5333-inventory.py', 'p5333-inventory.log', 'p5333-csharp-face.cs', 'p5333-csharp-face.json',
         'p5333-csharp-face.log', 'p5333-csharp-reference.json', 'p5333-csharp-reference.log',
         'p5333-csharp-input.log', 'p5333-InputStore-original.cs', 'p5333-input-store-original.kt',
         'p5333-cs-neg-build.log', 'p5333-cs-neg-run.log', 'p5333-cs-restore-build.log',
         'p5333-cs-restore-run.log', 'p5333-kt-green.log', 'p5333-kt-red-actiontype.log',
         'p5333-kt-neg-build.log', 'p5333-kt-neg-run.log', 'p5333-kt-restore-build.log',
         'p5333-kt-restore-run.log']
for n in NAMES:
    check('archive_present:' + n, (ARC / n).is_file() and (ARC / n).stat().st_size > 0,
          (ARC / n).stat().st_size if (ARC / n).exists() else 'missing')

check('inventory_rc_zero', 'INVENTORY_RC=0' in read('p5333-inventory.log'))
check('face_rc_zero', 'FACE_RC=0' in read('p5333-csharp-face.log'))
check('harness_rc_zero', 'CSHARP_RC=0' in read('p5333-csharp-reference.log'))

# ---------------------------------------------------------------- C# negative
cs_neg_build = read('p5333-cs-neg-build.log')
cs_neg = read('p5333-cs-neg-run.log')
cs_green = read('p5333-csharp-input.log')
cs_rest_build = read('p5333-cs-restore-build.log')
cs_rest = read('p5333-cs-restore-run.log')

check('cs_neg_build_exit0', exit_of(cs_neg_build) == 0, exit_of(cs_neg_build))
check('cs_neg_build_zero_errors', re.search(r'^\s*0 Error\(s\)$', cs_neg_build, re.M) is not None)
check('cs_neg_build_succeeded', 'Build succeeded.' in cs_neg_build)
check('cs_neg_run_exit1', exit_of(cs_neg) == 1, exit_of(cs_neg))
check('cs_neg_engine_started', 'Godot Engine v4.8.beta2.mono.official.cafc17a19' in cs_neg)
check('cs_neg_begin_printed', 'INPUT_BEGIN godot=4.8-beta2 (official)' in cs_neg)
cs_neg_fails = [l for l in cs_neg.splitlines() if l.startswith('INPUT_FAIL')]
check('cs_neg_exactly_one_fail', len(cs_neg_fails) == 1, len(cs_neg_fails))
check('cs_neg_fail_names_midi', bool(cs_neg_fails) and 'the MIDI surface differs' in cs_neg_fails[0],
      cs_neg_fails[0] if cs_neg_fails else '')
for field in ('channel=false', 'text=false', 'chan=false'):
    check('cs_neg_fail_' + field.split('=')[0], bool(cs_neg_fails) and field in cs_neg_fails[0])
check('cs_neg_fail_other_fields_true',
      bool(cs_neg_fails) and all(f in cs_neg_fails[0] for f in
                                 ('message=true', 'pitch=true', 'velocity=true', 'instrument=true',
                                  'pressure=true', 'cnumber=true', 'cvalue=true')))
check('cs_neg_result_failures1', 'INPUT_RESULT failures=1' in cs_neg)
check('cs_neg_all_17_criteria', len(lines(cs_neg)) == 18, len(lines(cs_neg)))  # 17 + the FAIL line
check('cs_neg_mutation_visible', 'INPUT_MIDI message=true channel=false' in cs_neg)
check('cs_neg_crash_free', crash_free(cs_neg))
check('cs_neg_zero_engine_errors', engine_errors(cs_neg) == [], engine_errors(cs_neg))
ok, removed, added = only_addition(cs_green, cs_neg)
check('cs_neg_only_addition', ok, 'untouched=%d' % len(criterion(cs_neg)))
check('cs_neg_removed_exactly_two', len(removed) == 2 and
      all(l.startswith(('INPUT_MIDI', 'INPUT_RESULT')) for l in removed), removed)
check('cs_neg_added_exactly_three', len(added) == 3 and
      sum(1 for l in added if l.startswith('INPUT_FAIL')) == 1 and
      sum(1 for l in added if l.startswith('INPUT_MIDI')) == 1 and
      sum(1 for l in added if l.startswith('INPUT_RESULT')) == 1, added)
check('cs_neg_untouched_15_lines', len(criterion(cs_neg)) == 15, len(criterion(cs_neg)))

# ---------------------------------------------------------------- C# restore
check('cs_restore_build_exit0', exit_of(cs_rest_build) == 0, exit_of(cs_rest_build))
check('cs_restore_build_zero_errors', re.search(r'^\s*0 Error\(s\)$', cs_rest_build, re.M) is not None)
check('cs_restore_run_exit0', exit_of(cs_rest) == 0, exit_of(cs_rest))
check('cs_restore_result_failures0', 'INPUT_RESULT failures=0' in cs_rest)
check('cs_restore_zero_fail', not any(l.startswith('INPUT_FAIL') for l in cs_rest.splitlines()))
check('cs_restore_byte_identical_to_green', cs_rest.encode() == cs_green.encode(),
      '%d vs %d B' % (len(cs_rest.encode()), len(cs_green.encode())))
check('cs_restore_sha', sha(cs_rest.encode()) == sha(cs_green.encode()), sha(cs_rest.encode())[:16])

# ---------------------------------------------------------------- C# [Obsolete] language difference
OBS = "warning CS0618: 'InputEventJoypadButton.Pressure' is obsolete"
for tag, text in (('neg', cs_neg_build), ('restore', cs_rest_build)):
    hits = [l for l in text.splitlines() if OBS in l]
    check('cs_%s_build_cs0618_lines' % tag, len(hits) == 4, len(hits))
    locs = sorted(set(re.findall(r'InputStore\.cs\((\d+),(\d+)\): warning CS0618', text)))
    check('cs_%s_build_cs0618_two_sites' % tag, locs == [('232', '9'), ('239', '48')], locs)
    check('cs_%s_build_cs0618_message' % tag,
          all("This property is never set by the engine and is always '0'." in l for l in hits))
check('cs_neg_build_msbuild_summary_2_warnings',
      re.search(r'^\s*2 Warning\(s\)$', cs_neg_build, re.M) is not None,
      'MSBuild counts unique warnings; the harness counts ": warning " LINES (parity/csharp_reference.py:495)')
check('cs_neg_build_warning_lines_4', len(re.findall(r': warning ', cs_neg_build)) == 4,
      len(re.findall(r': warning ', cs_neg_build)))
check('cs_neg_build_4_lines_are_2_sites_twice',
      len(re.findall(r': warning ', cs_neg_build)) ==
      2 * len(set(re.findall(r'InputStore\.cs\((\d+),(\d+)\): warning CS0618', cs_neg_build))),
      'each site is echoed once during CoreCompile and once in the end-of-build summary')
gen = PEER / 'modules' / 'mono' / 'editor' / 'bindings_generator.cpp'
check('peer_generator_present', gen.is_file(), gen.stat().st_size if gen.exists() else 'missing')
if gen.is_file():
    body = gen.read_text(encoding='utf-8', errors='replace')
    check('peer_generator_no_obsolete_string', body.count('never set by the engine') == 0,
          'hits=%d denominator=%d B' % (body.count('never set by the engine'), len(body.encode())))
xml = WORK / 'editor' / 'Godot_mono.app' / 'Contents' / 'Resources' / 'GodotSharp' / 'GodotSharp.xml'
if not xml.is_file():
    cands = list((WORK / 'editor').rglob('GodotSharp.xml'))
    xml = cands[0] if cands else xml
check('godotsharp_xml_present', xml.is_file(), str(xml))
if xml.is_file():
    xb = xml.read_bytes()
    check('godotsharp_xml_no_obsolete_string', xb.count(b'never set by the engine') == 0,
          'hits=%d denominator=%d B' % (xb.count(b'never set by the engine'), len(xb)))

# ---------------------------------------------------------------- Kotlin negative
kt_green = read('p5333-kt-green.log')
kt_neg_build = read('p5333-kt-neg-build.log')
kt_neg = read('p5333-kt-neg-run.log')
kt_rest_build = read('p5333-kt-restore-build.log')
kt_rest = read('p5333-kt-restore-run.log')

check('kt_neg_build_rc0', 'NEG_BUILD_RC=0' in kt_neg_build)
neg_digest = re.search(r'Build and deployment verified: ([0-9a-f]{16})', kt_neg_build)
green_digest = re.search(r'Build and deployment verified: ([0-9a-f]{16})', kt_rest_build)
check('kt_neg_build_digest_present', neg_digest is not None, neg_digest.group(1) if neg_digest else '')
check('kt_neg_digest_differs_from_green',
      neg_digest is not None and green_digest is not None and neg_digest.group(1) != green_digest.group(1),
      '%s vs %s' % (neg_digest.group(1) if neg_digest else '?', green_digest.group(1) if green_digest else '?'))
check('kt_neg_exit1', dev_exit(kt_neg) == 1, dev_exit(kt_neg))
check('kt_neg_engine_started', 'Godot Engine v4.8.beta2.official.cafc17a19' in kt_neg)
check('kt_neg_begin_printed', 'INPUT_BEGIN godot=4.8-beta2 (official)' in kt_neg)
kt_neg_fails = [l for l in kt_neg.splitlines() if l.startswith('INPUT_FAIL')]
check('kt_neg_exactly_one_fail', len(kt_neg_fails) == 1, len(kt_neg_fails))
check('kt_neg_fail_names_midi', bool(kt_neg_fails) and 'the MIDI surface differs' in kt_neg_fails[0],
      kt_neg_fails[0] if kt_neg_fails else '')
for field in ('channel=false', 'text=false', 'chan=false'):
    check('kt_neg_fail_' + field.split('=')[0], bool(kt_neg_fails) and field in kt_neg_fails[0])
check('kt_neg_fail_other_fields_true',
      bool(kt_neg_fails) and all(f in kt_neg_fails[0] for f in
                                 ('message=true', 'pitch=true', 'velocity=true', 'instrument=true',
                                  'pressure=true', 'cnumber=true', 'cvalue=true')))
check('kt_neg_fail_text_matches_cs', bool(kt_neg_fails) and bool(cs_neg_fails) and
      kt_neg_fails[0] == cs_neg_fails[0], 'both sides print the identical assertion text')
check('kt_neg_result_failures1', 'INPUT_RESULT failures=1' in kt_neg)
check('kt_neg_all_17_criteria', len(lines(kt_neg)) == 18, len(lines(kt_neg)))
check('kt_neg_mutation_visible', 'INPUT_MIDI message=true channel=false' in kt_neg)
check('kt_neg_crash_free', crash_free(kt_neg))
check('kt_neg_zero_engine_errors', engine_errors(kt_neg) == [], engine_errors(kt_neg))
ok, removed, added = only_addition(kt_green, kt_neg)
check('kt_neg_only_addition', ok, 'untouched=%d' % len(criterion(kt_neg)))
check('kt_neg_removed_exactly_two', len(removed) == 2 and
      all(l.startswith(('INPUT_MIDI', 'INPUT_RESULT')) for l in removed), removed)
check('kt_neg_added_exactly_three', len(added) == 3 and
      sum(1 for l in added if l.startswith('INPUT_FAIL')) == 1 and
      sum(1 for l in added if l.startswith('INPUT_MIDI')) == 1 and
      sum(1 for l in added if l.startswith('INPUT_RESULT')) == 1, added)
check('kt_neg_untouched_15_lines', len(criterion(kt_neg)) == 15, len(criterion(kt_neg)))
gl, nl = ledger(kt_green), ledger(kt_neg)
check('kt_green_ledger_present', gl is not None and all(v is not None for v in gl.values()), gl)
check('kt_neg_ledger_present', nl is not None and all(v is not None for v in nl.values()), nl)
check('kt_neg_ledger_all_zero', nl is not None and all(v == 0 for v in nl.values()), nl)
check('kt_neg_ledger_equals_green', gl == nl, '%s vs %s' % (gl, nl))

# ---------------------------------------------------------------- Kotlin restore
check('kt_restore_build_rc0', 'RESTORE_BUILD_RC=0' in kt_rest_build)
check('kt_restore_digest_equals_green_build',
      green_digest is not None and green_digest.group(1) == 'e084a521e70babb8',
      green_digest.group(1) if green_digest else '')
check('kt_restore_passed_marker', 'input-probe: passed' in kt_rest or 'INPUT_RESULT failures=0' in kt_rest)
check('kt_restore_result_failures0', 'INPUT_RESULT failures=0' in kt_rest)
check('kt_restore_zero_fail', not any(l.startswith('INPUT_FAIL') for l in kt_rest.splitlines()))
check('kt_restore_byte_identical_to_green', kt_rest.encode() == kt_green.encode(),
      '%d vs %d B' % (len(kt_rest.encode()), len(kt_green.encode())))
check('kt_restore_sha', sha(kt_rest.encode()) == sha(kt_green.encode()), sha(kt_rest.encode())[:16])
check('kt_restore_exit0', dev_exit(kt_rest) == 0, dev_exit(kt_rest))
rl = ledger(kt_rest)
check('kt_restore_ledger_equals_green', rl == gl, rl)

# ---------------------------------------------------------------- the earlier expectation red is archived
kt_red = read('p5333-kt-red-actiontype.log')
check('kt_red_actiontype_archived', 'INPUT_RESULT failures=1' in kt_red)
red_fails = [l for l in kt_red.splitlines() if l.startswith('INPUT_FAIL')]
check('kt_red_actiontype_one_fail', len(red_fails) == 1, len(red_fails))
check('kt_red_actiontype_names_key', bool(red_fails) and 'InputEventKey surface' in red_fails[0],
      red_fails[0] if red_fails else '')
check('kt_red_fail_prints_engine_answer_true', bool(red_fails) and 'actiontype=true' in red_fails[0],
      'the store prints the raw engine value; the WRONG side was the driver expectation, not the store')
check('kt_green_actiontype_true', 'actiontype=true' in kt_green)
red_key = [l for l in kt_red.splitlines() if l.startswith('INPUT_KEY ')]
green_key = [l for l in kt_green.splitlines() if l.startswith('INPUT_KEY ')]
check('kt_red_key_line_equals_green', len(red_key) == 1 and red_key == green_key,
      'the store was never edited for this red — only input_probe.gd\'s expectation was corrected')
ok_r, removed_r, added_r = only_addition(kt_green, kt_red)
check('kt_red_only_expectation_changed', ok_r, 'untouched=%d' % len(criterion(kt_red)))
check('kt_red_removed_exactly_result', len(removed_r) == 1 and removed_r[0] == 'INPUT_RESULT failures=0',
      removed_r)
check('kt_red_added_fail_and_result', len(added_r) == 2 and
      sum(1 for l in added_r if l.startswith('INPUT_FAIL')) == 1 and
      'INPUT_RESULT failures=1' in added_r, added_r)
check('kt_red_exit1', dev_exit(kt_red) == 1, dev_exit(kt_red))
check('kt_red_crash_free', crash_free(kt_red))

# ---------------------------------------------------------------- sources restored
kt_src = ROOT / 'binding' / 'src' / 'scripts' / 'kotlin' / 'input_store.kt'
kt_mirror = ROOT / 'test-project' / 'scripts' / 'input_store.kt'
kt_orig = ARC / 'p5333-input-store-original.kt'
cs_src = ROOT / 'parity' / 'csharp-reference' / 'scripts' / 'InputStore.cs'
cs_orig = ARC / 'p5333-InputStore-original.cs'
cs_work = WORK / 'project' / 'scripts' / 'InputStore.cs'
check('kt_source_matches_original', kt_src.read_bytes() == kt_orig.read_bytes(), kt_src.stat().st_size)
check('kt_mirror_matches_source', kt_mirror.read_bytes() == kt_src.read_bytes(), kt_mirror.stat().st_size)
check('cs_source_matches_original', cs_src.read_bytes() == cs_orig.read_bytes(), cs_src.stat().st_size)
check('cs_work_matches_source', cs_work.is_file() and cs_work.read_bytes() == cs_src.read_bytes(),
      cs_work.stat().st_size if cs_work.exists() else 'missing')
check('kt_original_channel_1', kt_orig.read_text().count('midi.channel = 1L') == 1)
check('kt_original_no_channel_2', kt_orig.read_text().count('midi.channel = 2L') == 0)
check('cs_original_channel_1', cs_orig.read_text().count('midi.Channel = 1;') == 1)
check('cs_original_no_channel_2', cs_orig.read_text().count('midi.Channel = 2;') == 0)
check('kt_width_cell_untouched', kt_src.read_text().count('midi.channel = 7L') == 1)

# ---------------------------------------------------------------- harness
j = json.loads((ARC / 'p5333-csharp-reference.json').read_text(encoding='utf-8'))
check('harness_passed', j['passed'] is True)
check('harness_25_probes', len(j['probes']) == 25, len(j['probes']))
check('harness_all_csharp_passed', all(p['csharp_passed'] for p in j['probes']))
check('harness_all_kotlin_passed', all(p['kotlin_passed'] for p in j['probes']))
check('harness_no_kotlin_error', all(p['kotlin_error'] is None for p in j['probes']))
ip = [p for p in j['probes'] if p['scene'] == 'input_probe']
check('harness_input_probe_present', len(ip) == 1)
ip = ip[0]
check('input_csharp_exit0', ip['csharp_exit'] == 0, ip['csharp_exit'])
check('input_csharp_result', ip['csharp_result'] == 'INPUT_RESULT failures=0', ip['csharp_result'])
check('input_same_17', len(ip['same_lines']) == 17, len(ip['same_lines']))
check('input_csharp_only_0', ip['csharp_only_lines'] == [], ip['csharp_only_lines'])
check('input_kotlin_only_0', ip['kotlin_only_lines'] == [], ip['kotlin_only_lines'])
check('input_csharp_zero_engine_errors', ip['csharp_engine_error_lines'] == [], ip['csharp_engine_error_lines'])
check('input_same_lines_equal_kt_green',
      sorted(ip['same_lines']) == sorted(lines(kt_green)), 'harness membership == the Kotlin green run')
total = sum(len(p['same_lines']) for p in j['probes'])
check('harness_total_same_247', total == 247, total)
per = [len(p['same_lines']) for p in j['probes']]
check('harness_total_double_path', sum(per) == 230 + 17, '230 prior + 17 input = %d' % sum(per))
zero = [p['scene'] for p in j['probes'] if not p['csharp_only_lines'] and not p['kotlin_only_lines']]
check('harness_zero_diff_13', len(zero) == 13, len(zero))
check('harness_input_is_zero_diff', 'input_probe' in zero)
check('harness_driver_copies_26', len(j['driver_copies']) == 26, len(j['driver_copies']))
check('harness_input_driver_copy',
      any(d['file'] == 'input_probe.gd' for d in j['driver_copies']),
      [d for d in j['driver_copies'] if d['file'] == 'input_probe.gd'])
check('harness_nuget_offline', j['nuget_restored_from_editor_nupkgs'] ==
      ['godot.net.sdk', 'godot.sourcegenerators', 'godotsharp', 'godotsharpeditor'],
      j['nuget_restored_from_editor_nupkgs'])
build = [s for s in j['steps'] if s['step'] == 'dotnet build -c Debug']
check('harness_build_step_one', len(build) == 1)
build = build[0]
check('harness_build_exit0', build['exit'] == 0, build['exit'])
check('harness_build_zero_errors', build['errors'] == 0, build['errors'])
check('harness_build_warnings4', build['warnings'] == 4, build['warnings'])
check('harness_assembly_sha', build['assembly_sha256'] ==
      'd2958c7362a1d9607ecdd8a3003f803331319752aaea809c8b4a8234decc55cb', build['assembly_sha256'])
imports = [s for s in j['steps'] if 'import' in s['step']]
check('harness_import_two_steps', len(imports) == 2, len(imports))
check('harness_import_angle_crash_recorded',
      imports[0]['exit'] == -6 and imports[0].get('known_engine_exit_crash') is True, imports[0])
check('harness_import_retry_exit0', imports[1]['exit'] == 0, imports[1])
check('harness_editor_version', j['editor']['version'] == '4.8.beta2.mono.official.cafc17a19')
check('harness_editor_codesign0', j['editor']['codesign_verify_exit'] == 0)
check('harness_editor_team', j['editor']['team'] == '6K46PWY5DM')
check('harness_dotnet_sdk', j['dotnet_sdk']['version'] == '10.0.403', j['dotnet_sdk'])
live = ROOT / 'logs' / 'development' / 'csharp-reference.json'
check('harness_json_archived_byte_identical',
      live.is_file() and live.read_bytes() == (ARC / 'p5333-csharp-reference.json').read_bytes(),
      '%d B' % live.stat().st_size if live.exists() else 'missing')

# ---------------------------------------------------------------- registrations
dev = (ROOT / 'dev.py').read_text(encoding='utf-8')
check('dev_probe_registered', '"input_probe": "INPUT_RESULT failures=0"' in dev)
check('dev_release_error_lines_zero', '"input_probe": 0,' in dev)
check('dev_run_scene_registered', 'run_scene("input_probe", "input-probe"' in dev)
check('dev_no_expected_errors_entry',
      re.search(r'expected_errors\s*=\s*\{[^}]*input_probe', dev, re.S) is None)
harness_src = (ROOT / 'parity' / 'csharp_reference.py').read_text(encoding='utf-8')
check('harness_script_registered', '"input_store": "InputStore"' in harness_src)
check('harness_probe_registered', '("input_probe", "input-probe", "INPUT_", 600)' in harness_src)
tscn = ROOT / 'test-project' / 'scene' / 'input_probe.tscn'
gd = (ROOT / 'test-project' / 'scene' / 'input_probe.gd').read_text(encoding='utf-8')
check('driver_expectation_cites_engine_source', 'input_event.h:193' in gd and 'input_event.cpp:111-113' in gd)
check('driver_expectation_actiontype_true', 'actiontype=true' in gd)
check('driver_expectation_hasevent_true', 'hasevent=true' in gd)
check('driver_hands_engine_ids_in', 'Input.get_instance_id()' in gd and 'InputMap.get_instance_id()' in gd)
check('driver_store_path_is_kt', 'res://scripts/input_store.kt' in gd,
      'the harness swaps this one constant to InputStore.cs; no cell embeds an absolute id')
check('scene_tscn_present', tscn.is_file(), tscn.stat().st_size if tscn.exists() else 'missing')
check('scene_uid_unique', tscn.read_text().count('uid://input5333') == 1)
staged = subprocess.run(['git', 'diff', '--cached', '--name-only'], cwd=ROOT, capture_output=True, text=True)
check('scene_tscn_staged', 'test-project/scene/input_probe.tscn' in staged.stdout.split(),
      staged.stdout.strip()[:200])

# ---------------------------------------------------------------- inventory denominators
inv = read('p5333-inventory.log')
for needle in ('19', '313', '102', '235', '300'):
    check('inventory_mentions_' + needle, needle in inv)
check('inventory_15_cells', 'cells=15' in inv or '15 cells' in inv or 'CELLS 15' in inv,
      [l for l in inv.splitlines() if 'cell' in l.lower()][:3])

ok_count = sum(1 for c in checks.values() if c['ok'])
bad = [k for k, c in checks.items() if not c['ok']]
report = {'batch': 'P5-333', 'matrix_row': '1.8', 'checks': checks,
          'total': len(checks), 'ok': ok_count, 'all_ok': not bad, 'failed': bad}
(ARC / 'p5333-negative.json').write_text(json.dumps(report, ensure_ascii=False, indent=1) + '\n',
                                         encoding='utf-8')
print('NEGATIVE_CHECKS %d/%d all_ok=%s' % (ok_count, len(checks), not bad))
for k in bad:
    print('CHECK_FAIL %s :: %s' % (k, checks[k]['detail']))
sys.exit(0 if not bad else 1)