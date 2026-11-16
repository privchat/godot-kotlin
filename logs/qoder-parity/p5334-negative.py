#!/usr/bin/env python3
"""P5-334 (matrix 1.5 动画) — named checks over the archived two-sided negative cycle and the C# harness run.

Reads ONLY archives under logs/qoder-parity/p5334-* plus the two live source files and the C# work copy, so it
re-runs without rebuilding anything. Every check is named; a false check is a failure, not a skip.

The mutation on both sides is the same one: kotlin_resource sets the track key value to Vector2(15.0, 31.0)
instead of (15.0, 30.0) at the TrackSetKeyValue site, while the read-back comparison keeps the literal
(15.0, 30.0). It is a pure constant offset on a value the store hands to the engine, it compiles in both
languages, it leaves no engine state behind, and the cell compares exactly (Vector2 equality, no tolerance can
absorb it). The intended failure surface is keyval=false with every other field true — measured, not predicted.

Archive shape note (measured, not assumed): every archive ends with exit-marker line(s) appended by the
wrapper that produced it — the green archives carry one, the neg/restore archives carry two identical copies
(the live-log wrapper and the archive command each appended one). Engine-log content is therefore asserted as
"archive lines minus blank lines minus exit-marker lines" applied to BOTH sides of every equality.

Failure-surface note (measured, not predicted): the mutation surfaces only in the FAIL line's got-section
(keyval=false) against the unchanged want-section (keyval=true); the RESOURCE line — the engine's own view of
the resource — is byte-identical between green and neg, proving the mutated value never reached engine state.
The measured red/green delta is exactly: removed {ANIM_RESULT failures=0}, added {ANIM_FAIL ..., ANIM_RESULT
failures=1}, everything else untouched.

Green-build evidence note: the original green build's console text was not archived (the chained copy was
skipped when a digest grep failed — build.log never contains the deployment digest, which lives in
deployment.json — and logs/development/build.log was later overwritten by the neg and restore builds). The
green digest is therefore carried by three measured anchors instead: the restore build re-deploys the
byte-identical green source with digest f91306ca71eabe7d..., the live deployment.json records that dylib sha,
and its scripts entry for animation_store.kt equals the sha256 of the restored binding source.

Also recorded here: the beta2 mono icall for Animation.MethodTrackGetParams SIGSEGVs (signal 11, run-2 crash
dump: NativeCalls.cs:1056 <- Animation.cs:809 <- AnimationStore.cs:490), so the green store reads the same
MethodBind through the Variant call channel that GDScript proves works in the same process.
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

checks = {}


def check(name, condition, detail=''):
    checks[name] = {'ok': bool(condition), 'detail': str(detail)}


def read(name):
    return (ARC / name).read_text(encoding='utf-8')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def anim_lines(text):
    return [l for l in text.splitlines() if l.startswith('ANIM_')]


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


def engine_lines(text, marker_re):
    """Archive lines minus blank lines minus exit-marker lines (applied to BOTH sides of an equality)."""
    return [l for l in text.splitlines() if l.strip() and not re.fullmatch(marker_re, l.strip())]


def markers(text, marker_re):
    return [l.strip() for l in text.splitlines() if re.fullmatch(marker_re, l.strip())]


def only_addition(green, red):
    """The red run may add the target FAIL and change the mutated cell + RESULT; nothing else may move."""
    keep = ('ANIM_RESOURCE', 'ANIM_RESULT', 'ANIM_FAIL')
    g = [l for l in anim_lines(green) if not l.startswith(keep)]
    r = [l for l in anim_lines(red) if not l.startswith(keep)]
    removed = [l for l in anim_lines(green) if l not in anim_lines(red)]
    added = [l for l in anim_lines(red) if l not in anim_lines(green)]
    return g == r, removed, added


def prune(doc):
    """Timing fields are not a byte-stable property of the harness JSON; everything else must be identical."""
    if isinstance(doc, dict):
        return {k: prune(v) for k, v in doc.items() if k not in ('seconds', 'csharp_seconds')}
    if isinstance(doc, list):
        return [prune(v) for v in doc]
    return doc


# ---------------------------------------------------------------- archives exist
NAMES = ['p5334-inventory.py', 'p5334-inventory.log', 'p5334-csharp-face.cs', 'p5334-csharp-face.json',
         'p5334-csharp-face.log', 'p5334-csharp-reference.json', 'p5334-csharp-reference.log',
         'p5334-csharp-animation.log', 'p5334-AnimationStore-original.cs', 'p5334-animation_store-original.kt',
         'p5334-kt-green.log', 'p5334-kt-neg-build.log', 'p5334-kt-neg-run.log',
         'p5334-kt-restore-build.log', 'p5334-kt-restore-run.log', 'p5334-cs-neg-build.log',
         'p5334-cs-neg-run.log', 'p5334-cs-restore-build.log', 'p5334-cs-restore-run.log']
for n in NAMES:
    check('archive_present:' + n, (ARC / n).is_file() and (ARC / n).stat().st_size > 0,
          (ARC / n).stat().st_size if (ARC / n).exists() else 'missing')

check('inventory_written', 'P5334_INVENTORY classes=33 members=580 generated=570' in read('p5334-inventory.log'))
check('face_rc_zero', 'FACE_RC=0' in read('p5334-csharp-face.log'))
check('harness_passed_marker', 'CSHARP_REFERENCE passed ->' in read('p5334-csharp-reference.log'))

# ---------------------------------------------------------------- C# negative
cs_neg_build = read('p5334-cs-neg-build.log')
cs_neg = read('p5334-cs-neg-run.log')
cs_green = read('p5334-csharp-animation.log')
cs_rest_build = read('p5334-cs-restore-build.log')
cs_rest = read('p5334-cs-restore-run.log')

check('cs_neg_build_exit0', exit_of(cs_neg_build) == 0, exit_of(cs_neg_build))
check('cs_neg_build_zero_errors', re.search(r'^\s*0 Error\(s\)$', cs_neg_build, re.M) is not None)
check('cs_neg_build_succeeded', 'Build succeeded.' in cs_neg_build)
check('cs_neg_run_exit1', exit_of(cs_neg) == 1, exit_of(cs_neg))
check('cs_neg_engine_started', 'Godot Engine v4.8.beta2.mono.official.cafc17a19' in cs_neg)
check('cs_neg_begin_printed', 'ANIM_BEGIN godot=4.8-beta2 (official)' in cs_neg)
cs_neg_fails = [l for l in cs_neg.splitlines() if l.startswith('ANIM_FAIL')]
check('cs_neg_exactly_one_fail', len(cs_neg_fails) == 1, len(cs_neg_fails))
check('cs_neg_fail_names_resource', bool(cs_neg_fails) and
      "the Animation resource surface differs from the engine's own" in cs_neg_fails[0])
check('cs_neg_fail_keyval_false_in_got', bool(cs_neg_fails) and
      'keyval=false' in cs_neg_fails[0].split(' want ')[0] and
      cs_neg_fails[0].split(' want ')[0].count('keyval=false') == 1)
check('cs_neg_fail_keyval_true_in_want', bool(cs_neg_fails) and len(cs_neg_fails[0].split(' want ')) == 2 and
      'keyval=true' in cs_neg_fails[0].split(' want ')[1])
res_line_g = [l for l in cs_green.splitlines() if l.startswith('ANIM_RESOURCE ')]
res_line_n = [l for l in cs_neg.splitlines() if l.startswith('ANIM_RESOURCE ')]
check('cs_neg_resource_line_unchanged_from_green', len(res_line_n) == 1 and res_line_n == res_line_g,
      'the engine-view RESOURCE line is byte-identical between green and neg; the mutation shows only in FAIL got')
check('cs_neg_result_failures1', 'ANIM_RESULT failures=1' in cs_neg)
check('cs_neg_anim_line_count_17', len(anim_lines(cs_neg)) == 17, len(anim_lines(cs_neg)))
check('cs_neg_crash_free', crash_free(cs_neg))
check('cs_neg_zero_engine_errors', engine_errors(cs_neg) == [], engine_errors(cs_neg))
check('cs_neg_exit_markers_identical_1', sorted(set(markers(cs_neg, r'\[exit -?\d+\]'))) == ['[exit 1]'],
      markers(cs_neg, r'\[exit -?\d+\]'))
ok, removed, added = only_addition(cs_green, cs_neg)
check('cs_neg_only_addition', ok, 'untouched=%d' % len([l for l in anim_lines(cs_neg)
                                                        if not l.startswith(('ANIM_RESOURCE', 'ANIM_RESULT', 'ANIM_FAIL'))]))
check('cs_neg_removed_exactly_one', removed == ['ANIM_RESULT failures=0'], removed)
check('cs_neg_added_exactly_two', len(added) == 2 and
      sum(1 for l in added if l.startswith('ANIM_FAIL')) == 1 and
      sum(1 for l in added if l.startswith('ANIM_RESULT')) == 1, added)

# ---------------------------------------------------------------- C# restore
check('cs_restore_build_exit0', exit_of(cs_rest_build) == 0, exit_of(cs_rest_build))
check('cs_restore_build_zero_errors', re.search(r'^\s*0 Error\(s\)$', cs_rest_build, re.M) is not None)
check('cs_restore_run_exit0', exit_of(cs_rest) == 0, exit_of(cs_rest))
check('cs_restore_result_failures0', 'ANIM_RESULT failures=0' in cs_rest)
check('cs_restore_zero_fail', not any(l.startswith('ANIM_FAIL') for l in cs_rest.splitlines()))
check('cs_restore_engine_lines_equal_green',
      engine_lines(cs_rest, r'\[exit -?\d+\]') == engine_lines(cs_green, r'\[exit -?\d+\]'),
      'archive minus blank lines minus exit markers == the green engine log, line for line (both sides filtered)')
check('cs_restore_exit_markers_identical_0', sorted(set(markers(cs_rest, r'\[exit -?\d+\]'))) == ['[exit 0]'],
      markers(cs_rest, r'\[exit -?\d+\]'))
check('cs_restore_prefix_sha', sha(cs_rest.encode()[:len(cs_green.encode())]) == sha(cs_green.encode()),
      sha(cs_green.encode())[:16])

# ---------------------------------------------------------------- Kotlin negative
kt_green = read('p5334-kt-green.log')
kt_neg_build = read('p5334-kt-neg-build.log')
kt_neg = read('p5334-kt-neg-run.log')
kt_rest_build = read('p5334-kt-restore-build.log')
kt_rest = read('p5334-kt-restore-run.log')

GREEN_DIGEST = 'f91306ca71eabe7d'
GREEN_DEPLOY_SHA = 'f91306ca71eabe7dd0a667eb83ff49da3e698bcb27421d2509a98dc88c99f2ba'
neg_digest = re.search(r'Build and deployment verified: ([0-9a-f]{16})', kt_neg_build)
green_digest = re.search(r'Build and deployment verified: ([0-9a-f]{16})', kt_rest_build)
check('kt_restore_build_carries_green_digest', green_digest is not None and green_digest.group(1) == GREEN_DIGEST,
      green_digest.group(1) if green_digest else '')
check('kt_neg_build_rc0', 'NEG_BUILD_RC=0' in kt_neg_build)
check('kt_neg_build_digest_present', neg_digest is not None, neg_digest.group(1) if neg_digest else '')
check('kt_neg_digest_differs_from_green',
      neg_digest is not None and green_digest is not None and neg_digest.group(1) != green_digest.group(1),
      '%s vs %s' % (neg_digest.group(1) if neg_digest else '?', green_digest.group(1) if green_digest else '?'))
check('kt_neg_exit1', dev_exit(kt_neg) == 1, dev_exit(kt_neg))
check('kt_neg_engine_started', 'Godot Engine v4.8.beta2.official.cafc17a19' in kt_neg)
check('kt_neg_begin_printed', 'ANIM_BEGIN godot=4.8-beta2 (official)' in kt_neg)
kt_neg_fails = [l for l in kt_neg.splitlines() if l.startswith('ANIM_FAIL')]
check('kt_neg_exactly_one_fail', len(kt_neg_fails) == 1, len(kt_neg_fails))
check('kt_neg_fail_text_matches_cs', bool(kt_neg_fails) and bool(cs_neg_fails) and
      kt_neg_fails[0] == cs_neg_fails[0], 'both sides print the byte-identical assertion line')
check('kt_neg_keyval_false_in_got', bool(kt_neg_fails) and
      'keyval=false' in kt_neg_fails[0].split(' want ')[0] and
      kt_neg_fails[0].split(' want ')[0].count('keyval=false') == 1)
kt_res_line_g = [l for l in kt_green.splitlines() if l.startswith('ANIM_RESOURCE ')]
kt_res_line_n = [l for l in kt_neg.splitlines() if l.startswith('ANIM_RESOURCE ')]
check('kt_neg_resource_line_unchanged_from_green', len(kt_res_line_n) == 1 and kt_res_line_n == kt_res_line_g,
      'the engine-view RESOURCE line is byte-identical between green and neg; the mutation shows only in FAIL got')
check('kt_neg_result_failures1', 'ANIM_RESULT failures=1' in kt_neg)
check('kt_neg_anim_line_count_17', len(anim_lines(kt_neg)) == 17, len(anim_lines(kt_neg)))
check('kt_neg_crash_free', crash_free(kt_neg))
check('kt_neg_zero_engine_errors', engine_errors(kt_neg) == [], engine_errors(kt_neg))
check('kt_neg_dev_markers_identical_1', sorted(set(markers(kt_neg, r'DEVELOPMENT_EXIT_CODE=-?\d+'))) ==
      ['DEVELOPMENT_EXIT_CODE=1'], markers(kt_neg, r'DEVELOPMENT_EXIT_CODE=-?\d+'))
ok, removed, added = only_addition(kt_green, kt_neg)
check('kt_neg_only_addition', ok, 'untouched=%d' % len([l for l in anim_lines(kt_neg)
                                                        if not l.startswith(('ANIM_RESOURCE', 'ANIM_RESULT', 'ANIM_FAIL'))]))
check('kt_neg_removed_exactly_one', removed == ['ANIM_RESULT failures=0'], removed)
check('kt_neg_added_exactly_two', len(added) == 2 and
      sum(1 for l in added if l.startswith('ANIM_FAIL')) == 1 and
      sum(1 for l in added if l.startswith('ANIM_RESULT')) == 1, added)
check('kt_green_anim_line_count_16', len(anim_lines(kt_green)) == 16, len(anim_lines(kt_green)))
gl, nl = ledger(kt_green), ledger(kt_neg)
check('kt_green_ledger_present', gl is not None and all(v is not None for v in gl.values()), gl)
check('kt_neg_ledger_present', nl is not None and all(v is not None for v in nl.values()), nl)
check('kt_neg_ledger_all_zero', nl is not None and all(v == 0 for v in nl.values()), nl)
check('kt_neg_ledger_equals_green', gl == nl, '%s vs %s' % (gl, nl))

# ---------------------------------------------------------------- Kotlin restore
check('kt_restore_build_rc0', 'RESTORE_BUILD_RC=0' in kt_rest_build)
check('kt_restore_exit0', dev_exit(kt_rest) == 0, dev_exit(kt_rest))
check('kt_restore_result_failures0', 'ANIM_RESULT failures=0' in kt_rest)
check('kt_restore_zero_fail', not any(l.startswith('ANIM_FAIL') for l in kt_rest.splitlines()))
check('kt_restore_engine_lines_equal_green',
      engine_lines(kt_rest, r'DEVELOPMENT_EXIT_CODE=-?\d+') == engine_lines(kt_green, r'DEVELOPMENT_EXIT_CODE=-?\d+'),
      'archive minus blank lines minus exit markers == the green engine log, line for line (both sides filtered)')
check('kt_restore_dev_markers_identical_0', sorted(set(markers(kt_rest, r'DEVELOPMENT_EXIT_CODE=-?\d+'))) ==
      ['DEVELOPMENT_EXIT_CODE=0'], markers(kt_rest, r'DEVELOPMENT_EXIT_CODE=-?\d+'))
check('kt_restore_prefix_sha', sha(kt_rest.encode()[:len(kt_green.encode())]) == sha(kt_green.encode()),
      sha(kt_green.encode())[:16])
rl = ledger(kt_rest)
check('kt_restore_ledger_equals_green', rl == gl, rl)

# ---------------------------------------------------------------- sources restored
kt_src = ROOT / 'binding' / 'src' / 'scripts' / 'kotlin' / 'animation_store.kt'
kt_mirror = ROOT / 'test-project' / 'scripts' / 'animation_store.kt'
kt_orig = ARC / 'p5334-animation_store-original.kt'
cs_src = ROOT / 'parity' / 'csharp-reference' / 'scripts' / 'AnimationStore.cs'
cs_orig = ARC / 'p5334-AnimationStore-original.cs'
cs_work = WORK / 'project' / 'scripts' / 'AnimationStore.cs'
check('kt_source_matches_original', kt_src.read_bytes() == kt_orig.read_bytes(), kt_src.stat().st_size)
check('kt_mirror_matches_source', kt_mirror.read_bytes() == kt_src.read_bytes(), kt_mirror.stat().st_size)
check('cs_source_matches_original', cs_src.read_bytes() == cs_orig.read_bytes(), cs_src.stat().st_size)
check('cs_work_matches_source', cs_work.is_file() and cs_work.read_bytes() == cs_src.read_bytes(),
      cs_work.stat().st_size if cs_work.exists() else 'missing')
check('kt_original_set_site_30', kt_orig.read_text().count('trackSetKeyValue(1L, 1L, Vector2(15.0, 30.0))') == 1)
check('kt_original_no_31', kt_orig.read_text().count('Vector2(15.0, 31.0)') == 0)
check('cs_original_set_site_30', cs_orig.read_text().count('TrackSetKeyValue(1, 1, new Vector2(15f, 30f));') == 1)
check('cs_original_no_31', cs_orig.read_text().count('Vector2(15f, 31f)') == 0)
check('kt_original_get_params_channel', kt_orig.read_text().count('a.methodTrackGetParams(mt, 0L)') == 1)
check('cs_original_variant_channel',
      'a.Call("method_track_get_params", mt, 0).AsGodotArray()' in cs_orig.read_text() and
      cs_orig.read_text().count('a.MethodTrackGetParams(mt, 0)') == 0)

# ---------------------------------------------------------------- live green deployment state
dep = json.loads((ROOT / 'logs' / 'development' / 'deployment.json').read_text(encoding='utf-8'))
check('live_deployment_dylib_digest_is_green', dep.get('dylib_sha256') == GREEN_DEPLOY_SHA,
      dep.get('dylib_sha256'))
check('live_deployment_animation_store_sha_matches_source',
      dep.get('scripts', {}).get('animation_store.kt') == sha(kt_src.read_bytes()),
      'deployed scripts entry == sha256 of the restored binding source')
check('mirror_deployment_animation_store_sha_matches_source',
      dep.get('scripts', {}).get('animation_store.kt') == sha(kt_mirror.read_bytes()),
      'the test-project mirror deploys the same bytes')

# ---------------------------------------------------------------- harness
j = json.loads((ARC / 'p5334-csharp-reference.json').read_text(encoding='utf-8'))
check('harness_passed', j['passed'] is True)
check('harness_26_probes', len(j['probes']) == 26, len(j['probes']))
check('harness_all_csharp_passed', all(p['csharp_passed'] for p in j['probes']))
check('harness_all_kotlin_passed', all(p['kotlin_passed'] for p in j['probes']))
check('harness_no_kotlin_error', all(p['kotlin_error'] is None for p in j['probes']))
ap = [p for p in j['probes'] if p['scene'] == 'animation_probe']
check('harness_animation_probe_present', len(ap) == 1)
ap = ap[0] if ap else {}
check('anim_csharp_exit0', ap.get('csharp_exit') == 0, ap.get('csharp_exit'))
check('anim_csharp_result', ap.get('csharp_result') == 'ANIM_RESULT failures=0', ap.get('csharp_result'))
check('anim_same_16', len(ap.get('same_lines', [])) == 16, len(ap.get('same_lines', [])))
check('anim_csharp_only_0', ap.get('csharp_only_lines') == [])
check('anim_kotlin_only_0', ap.get('kotlin_only_lines') == [])
check('anim_csharp_zero_engine_errors', ap.get('csharp_engine_error_lines') == [])
check('anim_same_lines_equal_kt_green', sorted(ap.get('same_lines', [])) == sorted(anim_lines(kt_green)),
      'harness membership == the Kotlin green run')
total = sum(len(p['same_lines']) for p in j['probes'])
check('harness_total_same_263', total == 263, total)
check('harness_total_double_path', total == 247 + 16, '247 prior (p5333) + 16 animation = %d' % total)
zero = [p['scene'] for p in j['probes'] if not p['csharp_only_lines'] and not p['kotlin_only_lines']]
check('harness_zero_diff_14', len(zero) == 14, len(zero))
check('harness_animation_is_zero_diff', 'animation_probe' in zero)
check('harness_driver_copies_27', len(j['driver_copies']) == 27, len(j['driver_copies']))
check('harness_animation_driver_copy',
      any(d['file'] == 'animation_probe.gd' for d in j['driver_copies']),
      [d['file'] for d in j['driver_copies'] if d['file'] == 'animation_probe.gd'])
check('harness_nuget_offline', j['nuget_restored_from_editor_nupkgs'] ==
      ['godot.net.sdk', 'godot.sourcegenerators', 'godotsharp', 'godotsharpeditor'],
      j['nuget_restored_from_editor_nupkgs'])
build = [s for s in j['steps'] if s['step'] == 'dotnet build -c Debug']
check('harness_build_step_one', len(build) == 1, len(build))
build = build[0] if build else {}
check('harness_build_exit0', build.get('exit') == 0, build.get('exit'))
check('harness_build_zero_errors', build.get('errors') == 0, build.get('errors'))
check('harness_build_warnings_48', build.get('warnings') == 48, build.get('warnings'))
check('harness_assembly_sha', build.get('assembly_sha256') ==
      '749e0a9cac7af01051755c603b500f0c1441b94dea9bb33cb013d59405767fed', build.get('assembly_sha256'))
imports = [s for s in j['steps'] if 'import' in s['step']]
check('harness_import_one_step_exit0', len(imports) == 1 and imports[0]['exit'] == 0,
      [(s['exit'], s.get('known_engine_exit_crash')) for s in imports])
check('harness_editor_version', j['editor']['version'] == '4.8.beta2.mono.official.cafc17a19')
check('harness_editor_codesign0', j['editor']['codesign_verify_exit'] == 0)
check('harness_editor_team', j['editor']['team'] == '6K46PWY5DM')
check('harness_dotnet_sdk', j['dotnet_sdk']['version'] == '10.0.403', j['dotnet_sdk'])
live = ROOT / 'logs' / 'development' / 'csharp-reference.json'
check('harness_json_live_present', live.is_file(), '%d B' % live.stat().st_size if live.exists() else 'missing')
if live.is_file():
    lj = json.loads(live.read_text(encoding='utf-8'))
    check('harness_json_live_passed', lj['passed'] is True)
    check('harness_json_equal_ignoring_seconds', prune(lj) == prune(j),
          'timing fields seconds/csharp_seconds are the only measured variance')
    lb = [s for s in lj['steps'] if s['step'] == 'dotnet build -c Debug']
    if lb:
        check('harness_json_live_assembly_equals_archive',
              lb[0].get('assembly_sha256') == build.get('assembly_sha256'), lb[0].get('assembly_sha256'))
    lanim = [p for p in lj['probes'] if p['scene'] == 'animation_probe']
    check('harness_json_live_anim_same_16', bool(lanim) and len(lanim[0]['same_lines']) == 16,
          len(lanim[0]['same_lines']) if lanim else 'missing')

# ---------------------------------------------------------------- registrations
dev = (ROOT / 'dev.py').read_text(encoding='utf-8')
check('dev_probe_registered', '"animation_probe": "ANIM_RESULT failures=0"' in dev)
check('dev_release_error_lines_zero', '"animation_probe": 0,' in dev)
check('dev_run_scene_registered', 'run_scene("animation_probe", "animation-probe"' in dev)
harness_src = (ROOT / 'parity' / 'csharp_reference.py').read_text(encoding='utf-8')
check('harness_script_registered', '"animation_store": "AnimationStore"' in harness_src)
check('harness_probe_registered', '("animation_probe", "animation-probe", "ANIM_", 600)' in harness_src)
tscn = ROOT / 'test-project' / 'scene' / 'animation_probe.tscn'
gd = (ROOT / 'test-project' / 'scene' / 'animation_probe.gd').read_text(encoding='utf-8')
check('driver_expectation_cites_engine_source',
      all(s in gd for s in ('animation.cpp:4020', 'animation_player.cpp:758/771/776',
                            'animation_blend_space_2d.cpp:75', 'animation_node_extension.cpp:48-77')),
      'citations as measured in the driver header and comments')
check('driver_fail_mechanism', 'ANIM_FAIL ' in gd and 'ANIM_RESULT failures=' in gd,
      'on mismatch the driver prints a named FAIL line and the result line carries failures=N')
check('driver_store_path_is_kt', 'res://scripts/animation_store.kt' in gd,
      'the harness swaps this one constant to AnimationStore.cs; no cell embeds an absolute id')
check('scene_tscn_present', tscn.is_file(), tscn.stat().st_size if tscn.exists() else 'missing')
check('scene_uid_unique', tscn.is_file() and tscn.read_text().count('uid://anim5334') == 1)
staged = subprocess.run(['git', 'diff', '--cached', '--name-only'], cwd=ROOT, capture_output=True, text=True)
check('scene_tscn_staged', 'test-project/scene/animation_probe.tscn' in staged.stdout.split(),
      staged.stdout.strip()[:200])

# ---------------------------------------------------------------- inventory denominators
inv = read('p5334-inventory.log')
for needle in ('classes=33', 'members=580', 'generated=570', 'skipped=10', 'typed_arrays=6', 'packed=4',
               'compat=41', 'extra_overloads=15', 'enum_types=27', 'enum_suffixes=10', 'virtuals=10', 'cells=16'):
    check('inventory_' + needle.replace('=', '_'), needle in inv)

ok_count = sum(1 for c in checks.values() if c['ok'])
bad = [k for k, c in checks.items() if not c['ok']]
report = {'batch': 'P5-334', 'matrix_row': '1.5', 'checks': checks,
          'total': len(checks), 'ok': ok_count, 'all_ok': not bad, 'failed': bad}
(ARC / 'p5334-negative.json').write_text(json.dumps(report, ensure_ascii=False, indent=1) + '\n',
                                         encoding='utf-8')
print('NEGATIVE_CHECKS %d/%d all_ok=%s' % (ok_count, len(checks), not bad))
for k in bad:
    print('CHECK_FAIL %s :: %s' % (k, checks[k]['detail']))
sys.exit(0 if not bad else 1)
