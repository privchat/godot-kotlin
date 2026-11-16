#!/usr/bin/env python3
"""P5-334 — per-name reconciliation of the full headless check against the archived P5-333 run.

Reads the two archived check logs, splits deploy-digest lines from content lines, and asserts the measured
delta of this batch: exactly one added probe name (animation-probe), nothing lost, the scene-uid census line
103 -> 104, the marker census 103/100 -> 104/101, and the deploy digest counters keeping their per-flavor
counts (the debug dylib digest moves e084a521e70babb8 -> f91306ca71eabe7d with its 18 occurrences).
"""
import re
import sys
from collections import Counter

ARC = 'logs/qoder-parity/'
OLD = ARC + 'p5333-check.log'
NEW = ARC + 'p5334-check.log'
DIGEST = re.compile(r'^Build and deployment verified: ([0-9a-f]{16})$')


def lines(path):
    return open(path, encoding='utf-8').read().splitlines()


def marker_name(line):
    m = re.match(r'^([-\w .]+?): passed', line)
    return m.group(1) if m else None


old_all, new_all = lines(OLD), lines(NEW)
old_d = [l for l in old_all if DIGEST.match(l)]
new_d = [l for l in new_all if DIGEST.match(l)]
old_c = [l for l in old_all if not DIGEST.match(l)]
new_c = [l for l in new_all if not DIGEST.match(l)]

print('lines p5334 %d p5333 %d' % (len(new_all), len(old_all)))
removed = [l for l in old_all if l not in new_all]
added = [l for l in new_all if l not in old_all]
print('removed %d added %d' % (len(removed), len(added)))
old_scenes = [l for l in old_c if l.startswith('verify-scene-uids:')]
new_scenes = [l for l in new_c if l.startswith('verify-scene-uids:')]
old_marker_lines = [l for l in old_c if ': passed' in l]
new_marker_lines = [l for l in new_c if ': passed' in l]
removed_not_deploy = [l for l in removed if not DIGEST.match(l)]
added_not_deploy = [l for l in added if not DIGEST.match(l)]
print('--- removed NOT deploy ---')
for l in removed_not_deploy:
    print(repr(l))
print('--- added NOT deploy ---')
for l in added_not_deploy:
    print(repr(l))
print('--- deploy digests removed ---', Counter(m.group(1) for m in map(DIGEST.match, old_d)))
print('--- deploy digests added ---', Counter(m.group(1) for m in map(DIGEST.match, new_d)))
pos_same = sum(1 for a, b in zip(new_all, old_all) if a == b)
print('pos_same', pos_same)

old_names = [n for n in map(marker_name, old_marker_lines) if n]
new_names = [n for n in map(marker_name, new_marker_lines) if n]
print('passed %d %d distinct %d %d' % (len(new_names), len(old_names),
                                       len(set(new_names)), len(set(old_names))))
added_names = sorted(set(new_names) - set(old_names))
lost_names = sorted(set(old_names) - set(new_names))
print('added names', added_names, 'lost', lost_names)
cross = len(set(new_names) & set(old_names))
print('cross', cross)
print("# measured ': passed' marker shapes (the endswith reading undercounts by the annotated ones)")
print('p5334 lines %d markers %d endswith %d distinct %d' %
      (len(new_all), len(new_marker_lines),
       sum(1 for l in new_marker_lines if l.endswith(': passed')), len(set(new_names))))
for l in new_marker_lines:
    if not l.endswith(': passed'):
        print('  annotated:', l[:120])
print('p5333 lines %d markers %d endswith %d distinct %d' %
      (len(old_all), len(old_marker_lines),
       sum(1 for l in old_marker_lines if l.endswith(': passed')), len(set(old_names))))
for l in old_marker_lines:
    if not l.endswith(': passed'):
        print('  annotated:', l[:120])

problems = []
if lost_names:
    problems.append('marker names lost: %r' % lost_names)
if added_names != ['animation-probe']:
    problems.append('added marker names != [animation-probe]: %r' % added_names)
if len(set(new_names)) != 101 or len(new_marker_lines) != 104:
    problems.append('p5334 marker census %d/%d != 104/101' % (len(new_marker_lines), len(set(new_names))))
if len(set(old_names)) != 100 or len(old_marker_lines) != 103:
    problems.append('p5333 reference census %d/%d != 103/100' % (len(old_marker_lines), len(set(old_names))))
if cross != 100:
    problems.append('cross %d != 100' % cross)
if len(old_scenes) != 1 or len(new_scenes) != 1:
    problems.append('scene-uid census lines %d/%d != 1/1' % (len(old_scenes), len(new_scenes)))
if new_scenes and not new_scenes[0].startswith('verify-scene-uids: 104 committed scenes'):
    problems.append('scene-uid census did not advance to 104: %r' % new_scenes[0][:80])
if old_scenes and not old_scenes[0].startswith('verify-scene-uids: 103 committed scenes'):
    problems.append('p5333 reference scene-uid census is not 103: %r' % old_scenes[0][:80])
cd_r, cd_a = Counter(m.group(1) for m in map(DIGEST.match, old_d)), Counter(m.group(1) for m in map(DIGEST.match, new_d))
if sum(cd_r.values()) != 21 or sum(cd_a.values()) != 21:
    problems.append('deploy digest totals %d/%d != 21/21' % (sum(cd_r.values()), sum(cd_a.values())))
if cd_a.get('f91306ca71eabe7d', 0) != 18:
    problems.append('added debug digest count %d != 18 (f91306ca71eabe7d)' % cd_a.get('f91306ca71eabe7d', 0))
if cd_r.get('e084a521e70babb8', 0) != 18:
    problems.append('removed debug digest count %d != 18 (e084a521e70babb8)' % cd_r.get('e084a521e70babb8', 0))
if removed_not_deploy != old_scenes:
    problems.append('removed NOT deploy is not exactly the old scene-uid line')
if added_not_deploy != ['animation-probe: passed'] + new_scenes:
    problems.append('added NOT deploy is not exactly [animation-probe: passed, new scene-uid line]')

print('MARKERS_RC=%d' % (1 if problems else 0))
for p in problems:
    print('MARKERS_PROBLEM:', p)
sys.exit(1 if problems else 0)
