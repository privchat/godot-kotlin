# P5-334 docs verifier: every number the batch documents cite is re-derived from the archived
# evidence, not trusted from the writer. Run AFTER the gates, the signoff regeneration and the
# TODO/COMPLETED/matrix edits, BEFORE the commit.
import collections, hashlib, json, pathlib, re, subprocess, sys

R = pathlib.Path('/Users/brian/projects/MMORPG/godot-kotlin')
A = R / 'logs/qoder-parity'
V = {}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def cells(line):
    return re.split(r'(?<!\\)\|', line)


# --- 1. the regenerated signoff table -------------------------------------------------------------------
S = (R / 'docs/MACOS_SIGNOFF.md').read_text(encoding='utf-8')
SL = S.splitlines()
rows = {}
for l in SL:
    m = re.match(r'^\| (\d+\.\d+) \|', l)
    if m:
        rows[m.group(1)] = l
V['signoff_rows'] = len(rows)
assert len(rows) == 88, len(rows)
stat = collections.Counter(cells(l)[3].strip() for l in rows.values())
full = {k: stat.get(k, 0) for k in ('完整', '部分', '阻塞', '范围外')}
V['signoff_status'] = full
V['signoff_status_keys'] = sorted(stat)
assert set(stat) <= set(full), stat
assert full == {'完整': 74, '部分': 9, '阻塞': 0, '范围外': 5}, full
r15 = cells(rows['1.5'])
assert len(r15) == 7 and r15[3].strip() == '完整'
assert '[C#实测]' in r15[4] and 'P5-334' in r15[4] and '152 项具名检查' in r15[4]
V['signoff_15_evidence_chars'] = len(r15[4])
r81 = cells(rows['8.1'])
V['signoff_81_cells'] = len(r81)
assert 'P5-334' in rows['8.1'] and '**104** passed' in rows['8.1']
assert '二十六驱动' in rows['8.1'] and '263 行' in rows['8.1']
assert '**17 行**' in rows['8.1'] and '余 **70 行**' in rows['8.1']
V['signoff_81_chars'] = len(rows['8.1'])
V['signoff_81_p5334_hits'] = rows['8.1'].count('P5-334')
bad = [k for k, l in rows.items() if len(cells(l)) != 7]
V['signoff_malformed'] = bad
assert not bad, bad
sp = (R / 'docs/macos_signoff.py').read_text(encoding='utf-8')
assert sp.count('第二十六驱动 animation（P5-334') == 1
assert sp.count('、threaded、input、animation 二十六个') == 1
assert sp.count('39 个 C# 脚本类＋KFormat.cs 共 40 个 .cs') == 1
assert sp.count('39 个 C# 脚本类＋`KFormat.cs` 格式助手，共 40 个 `.cs`') == 1
assert sp.count('24 个 CS0618 警告站点') >= 2
assert '2 条 CS0618 警告（P5-333 起' not in sp
assert sp.count('覆盖这二十六个驱动') == 1
assert sp.count('P5-330/P5-331/P5-333/P5-334 扩面') == 1
assert sp.count("'1.5'") >= 1 and 'P5-334 — matrix 1.5' in sp
V['signoff_py_chars'] = len(sp)

# --- 2. the matrix census, re-derived independently of the writer ---------------------------------------
M = (R / 'docs/CSHARP_PARITY_MATRIX.md').read_text(encoding='utf-8')
ML = M.splitlines()
V['matrix_lines'] = len(ML)
assert len(ML) == 489
main = [(i, l) for i, l in enumerate(ML) if 31 <= i <= 167 and re.match(r'^\| \d+\.\d+ ', l)]
V['matrix_main_rows'] = len(main)
assert len(main) == 88
well, meta, malformed = [], [], []
for i, l in main:
    rid = re.match(r'^\| (\d+\.\d+) ', l).group(1)
    p = cells(l)
    if rid.startswith('8.'):
        meta.append(rid)
        assert len(p) == 5, (rid, len(p))
    elif len(p) == 8:
        well.append(rid)
    else:
        malformed.append(rid)
V['matrix_well'] = len(well)
V['matrix_meta'] = len(meta)
V['matrix_malformed'] = malformed
assert len(well) == 72 and len(meta) == 6 and len(malformed) == 10
head = subprocess.run(['git', 'show', 'HEAD:docs/CSHARP_PARITY_MATRIX.md'], cwd=R, text=True,
                      capture_output=True, check=True).stdout.splitlines()
hmal = []
for i, l in enumerate(head):
    if 31 <= i <= 167 and re.match(r'^\| \d+\.\d+ ', l):
        rid = re.match(r'^\| (\d+\.\d+) ', l).group(1)
        if not rid.startswith('8.') and len(cells(l)) != 8:
            hmal.append(rid)
assert malformed == hmal, (malformed, hmal)
cap = [rid for rid in well + malformed]
V['matrix_capability'] = len(cap)
assert len(cap) == 82
measured = []
idx3 = []
elsewhere = []
for i, l in main:
    rid = re.match(r'^\| (\d+\.\d+) ', l).group(1)
    p = cells(l)
    if '[C#实测]' in p[3]:
        idx3.append(rid)
        if not rid.startswith('8.'):
            measured.append(rid)
    elif any('[C#实测]' in c for c in p):
        elsewhere.append((rid, [k for k, c in enumerate(p) if '[C#实测]' in c]))
V['matrix_measured_capability'] = sorted(measured)
V['matrix_measured_count'] = len(measured)
V['matrix_remaining_capability'] = len(cap) - len(measured)
V['matrix_idx3_count'] = len(idx3)
V['matrix_idx3_remaining'] = 88 - len(idx3)
V['matrix_marker_elsewhere'] = elsewhere
assert len(measured) == 17 and len(cap) - len(measured) == 65
assert len(idx3) == 18 and 88 - len(idx3) == 70
assert '1.5' in measured and '1.8' in measured
assert len(elsewhere) == 6
diff = [k for k in range(489) if ML[k] != head[k]]
V['matrix_changed_lines'] = [k + 1 for k in diff]
assert diff == [41], diff
p15 = cells(ML[41])
V['matrix_15_p3_chars'] = len(p15[3])
V['matrix_15_p6_chars'] = len(p15[6])
V['matrix_15_line_chars'] = len(ML[41])
assert p15[3].strip().startswith('**[C#实测]**')
assert 'animation_probe' in p15[3] and '16 行共享格' in p15[3]
assert '570 已生成、10 跳过' in p15[3] and 'GDVIRTUAL_BIND' in p15[3]
assert 'typedarray::StringName' in p15[3] and '152 项具名检查' in p15[3]
assert 'ANIM_FAIL' in p15[3] and 'f91306ca71eabe7d' in p15[3]
assert 'animation-probe' in p15[6] and 'P5-334' in p15[6]

# --- 3. TODO / COMPLETED --------------------------------------------------------------------------------
T = (R / 'TODO.md').read_text(encoding='utf-8')
TL = T.splitlines()
V['todo_lines'] = len(TL)
assert len(TL) == 44
anchor = '。"追平 C#"的判据不能停在文档推断'
assert TL[33].count(anchor) == 1
assert TL[33].count('P5-333') == 3
assert TL[33].count('P5-334') == 1
assert '**103** passed' in TL[33] and '**104** passed' in TL[33]
assert '**17 行**、余 **65 个能力行**' in TL[33]
assert '合计 **18 行**、余 **70 行**' in TL[33]
assert '152 项具名检查' in TL[33] and '16 行共享格' in TL[33] and 'animation_probe' in TL[33]
V['todo_l34_chars'] = len(TL[33])
unchecked = [l for l in TL if l.startswith('- [ ]')]
V['todo_unchecked'] = len(unchecked)
assert any('真实 C# 对照的覆盖面（8.1 与全矩阵）' in l for l in unchecked), 'row 8.1 must stay open'
C = (R / 'docs/COMPLETED_CAPABILITIES.md').read_text(encoding='utf-8')
CL = C.splitlines()
V['completed_lines'] = len(CL)
assert len(CL) == 842
s = CL[15]
assert s.count('二十七个共享探针，263 条行为输出一致') == 1
assert s.count('／threaded 13／input 17／animation 16）；') == 1
assert s.count('**矩阵口径就地更正**') == 1
assert s.count('**17 行**、余 **65 个能力行**') == 1
assert s.count('合计 18 行、余 70 行') == 1
assert s.count('P5-333') == 3
assert s.count('P5-334') >= 1
assert s.count('animation_probe') >= 1 and s.count('152 项具名检查') >= 1
V['completed_l16_chars'] = len(s)

# --- 4. the coverage report archive ---------------------------------------------------------------------
live = (R / 'logs/development/api-coverage.json').read_bytes()
arc = (A / 'p5334-coverage-after.json').read_bytes()
prev = (A / 'p5333-coverage-after.json').read_bytes()
assert live == arc == prev
V['coverage_bytes'] = len(arc)
V['coverage_sha256'] = sha(arc)
rep = json.loads(arc)
V['hand_written'] = rep['handWrittenHashesChecked']
V['totals'] = rep['totals']

# --- 5. the driver sources and their mirrors -------------------------------------------------------------
ks = (R / 'binding/src/scripts/kotlin/animation_store.kt').read_bytes()
km = (R / 'test-project/scripts/animation_store.kt').read_bytes()
ko = (A / 'p5334-animation_store-original.kt').read_bytes()
assert ks == km == ko, 'the Kotlin store, its deployed mirror and the archived original must agree'
V['kotlin_store_bytes'] = len(ks)
V['kotlin_store_sha'] = sha(ks)[:16]
cs = (R / 'parity/csharp-reference/scripts/AnimationStore.cs').read_bytes()
co = (A / 'p5334-AnimationStore-original.cs').read_bytes()
work = pathlib.Path('/Users/brian/projects/MMORPG/godot-kotlin-csharp-work')
cw = None
for p in work.rglob('AnimationStore.cs'):
    cw = p.read_bytes()
    V['csharp_work_copy'] = str(p)
    break
assert cs == co and cw == cs, 'the C# store, the archived original and the work copy must agree'
V['csharp_store_bytes'] = len(cs)
V['csharp_store_sha'] = sha(cs)[:16]
V['kotlin_entry_points'] = len(re.findall(r'fun (kotlin_\w+)\(', ks.decode('utf-8')))
V['csharp_entry_points'] = len(re.findall(r'public string (kotlin_\w+)\(', cs.decode('utf-8')))
kn = set(re.findall(r'fun (kotlin_\w+)\(', ks.decode('utf-8')))
cn = set(re.findall(r'public (?:string|void) (kotlin_\w+)\(', cs.decode('utf-8')))
V['kotlin_method_names'] = sorted(kn)
V['csharp_method_names'] = sorted(cn)
V['void_methods'] = sorted(set(re.findall(r'public void (kotlin_\w+)\(', cs.decode('utf-8'))))
assert V['kotlin_entry_points'] == 17 and V['csharp_entry_points'] == 16
assert kn == cn == {n for n in kn}, (sorted(kn - cn), sorted(cn - kn))
assert len(cn) == 17 and V['void_methods'] == ['kotlin_anim_target']

# --- 6. the harness archive census ----------------------------------------------------------------------
h = json.loads((A / 'p5334-csharp-reference.json').read_bytes())
V['harness_probes'] = len(h['probes'])
V['harness_driver_copies'] = len(h['driver_copies'])
V['harness_passed'] = h['passed']
same = sum(len(p['same_lines']) for p in h['probes'])
V['harness_total_same'] = same
V['harness_zero_diff'] = len([p for p in h['probes']
                              if not p['csharp_only_lines'] and not p['kotlin_only_lines']])
anm = [p for p in h['probes'] if p['scene'] == 'animation_probe']
assert len(anm) == 1
V['anim_same_lines'] = len(anm[0]['same_lines'])
V['anim_csharp_only'] = len(anm[0]['csharp_only_lines'])
V['anim_kotlin_only'] = len(anm[0]['kotlin_only_lines'])
V['anim_csharp_exit'] = anm[0]['csharp_exit']
assert V['anim_same_lines'] == 16 and V['anim_csharp_only'] == 0 and V['anim_kotlin_only'] == 0
assert V['anim_csharp_exit'] == 0
assert same == 263 and V['harness_probes'] == 26
assert V['harness_zero_diff'] == 14
per = [len(p['same_lines']) for p in h['probes']]
V['harness_per_driver'] = per
assert sum(per) == same
copies = [c for c in h['driver_copies'] if 'animation_probe' in c.get('file', '')]
V['anim_driver_copy'] = copies
assert len(copies) == 1 and copies[0]['script_paths_swapped'] == 2
neg = json.loads((A / 'p5334-negative.json').read_bytes())
ch = neg['checks']
V['negative_checks'] = len(ch)
V['negative_ok'] = len([k for k, v in ch.items() if v['ok'] is True])
V['negative_all_ok'] = neg['all_ok']
V['negative_failed'] = neg['failed']
assert V['negative_checks'] == 152 and V['negative_ok'] == 152
assert neg['total'] == 152 and neg['ok'] == 152 and neg['all_ok'] is True and neg['failed'] == []

# --- 7. the gate logs -----------------------------------------------------------------------------------
for name, key in (('p5334-check.log', 'CHECK_RC'), ('p5334-uids.log', 'UIDS_RC'),
                  ('p5334-coverage.log', 'COVERAGE_RC')):
    t = (A / name).read_text(encoding='utf-8')
    rc = re.findall(r'^' + key + r'=(-?\d+)$', t, re.M)
    assert rc and int(rc[-1]) == 0, (name, rc)
    V[key] = int(rc[-1])
    V[name + '_bytes'] = len(t.encode('utf-8'))
ck = (A / 'p5334-check.log').read_text(encoding='utf-8')
V['check_lines'] = len(ck.splitlines())
assert V['check_lines'] == 178, V['check_lines']
assert ck.count('animation-probe: passed') == 1
assert 'verify-scene-uids: 104 committed scenes' in ck
ud = (A / 'p5334-uids.log').read_text(encoding='utf-8')
assert 'verify-scene-uids: 104 committed scenes' in ud
cv = (A / 'p5334-coverage.log').read_text(encoding='utf-8')
V['caught'] = len(re.findall(r': caught', cv))
assert V['caught'] == 52, V['caught']
cd = (A / 'p5334-check-diff.log').read_text(encoding='utf-8')
assert 'MARKERS_RC=0' in cd
assert "added names ['animation-probe'] lost []" in cd

print(json.dumps(V, ensure_ascii=False, indent=1, default=str))
