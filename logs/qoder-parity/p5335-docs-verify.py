# P5-335 docs verifier: every number the batch documents cite is re-derived from the archived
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
r16 = cells(rows['1.6'])
assert len(r16) == 7 and r16[3].strip() == '完整'
assert '[C#实测]' in r16[4] and 'P5-335' in r16[4] and '9 行共享格' in r16[4]
assert 'physics_probe' in r16[4] and 'physics_virtuals_probe' in r16[4]
V['signoff_16_evidence_chars'] = len(r16[4])
r81 = cells(rows['8.1'])
V['signoff_81_cells'] = len(r81)
assert 'P5-334' in rows['8.1'] and '**104** passed' in rows['8.1']
assert 'P5-335' in rows['8.1'] and '**105** passed' in rows['8.1']
assert '二十六驱动' in rows['8.1'] and '263 行' in rows['8.1']
assert '二十七驱动' in rows['8.1'] and '272 行' in rows['8.1']
assert '**17 行**' in rows['8.1'] and '余 **70 行**' in rows['8.1']
assert '**18 行**' in rows['8.1'] and '余 **64 个能力行**' in rows['8.1']
assert '合计 **19 行**、余 **69 行**' in rows['8.1']
assert 'uid://phys5335' in rows['8.1'] and 'bad1f1855e90cad9' in rows['8.1']
assert 'physics-probe' in rows['8.1']
V['signoff_81_chars'] = len(rows['8.1'])
V['signoff_81_p5335_hits'] = rows['8.1'].count('P5-335')
bad = [k for k, l in rows.items() if len(cells(l)) != 7]
V['signoff_malformed'] = bad
assert not bad, bad
sp = (R / 'docs/macos_signoff.py').read_text(encoding='utf-8')
assert sp.count('第二十六驱动 animation（P5-334') == 1
assert sp.count('第二十七驱动 physics（P5-335') == 1
assert sp.count('、threaded、input、animation、physics 二十七个') == 1
assert sp.count('40 个 C# 脚本类＋KFormat.cs 共 41 个 .cs') == 1
assert sp.count('40 个 C# 脚本类＋`KFormat.cs` 格式助手，共 41 个 `.cs`') == 1
assert sp.count('24 个 CS0618 警告站点') >= 2
assert '2 条 CS0618 警告（P5-333 起' not in sp
assert sp.count('覆盖这二十七个驱动') == 1
assert sp.count('P5-330/P5-331/P5-333/P5-334/P5-335 扩面') == 1
assert sp.count("'1.6'") >= 1 and 'P5-335 — matrix 1.6' in sp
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
    if 31 <= i <= 167 and re.match(r'^\| (\d+\.\d+) ', l):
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
assert len(measured) == 18 and len(cap) - len(measured) == 64
assert len(idx3) == 19 and 88 - len(idx3) == 69
assert '1.5' in measured and '1.6' in measured and '1.8' in measured
assert set(measured) == {'1.3', '1.4', '1.5', '1.6', '1.8', '1.9', '1.10', '1.12', '1.14',
                         '2.8', '2.9', '2.11', '2.14', '6.1', '6.2', '6.3', '6.5', '6.11'}
assert len(elsewhere) == 6 and set(e[0] for e in elsewhere) == {'1.13', '2.5', '2.6', '3.2', '3.3', '3.5'}
diff = [k for k in range(489) if ML[k] != head[k]]
V['matrix_changed_lines'] = [k + 1 for k in diff]
assert diff == [42], diff
p16 = cells(ML[42])
V['matrix_16_p3_chars'] = len(p16[3])
V['matrix_16_p6_chars'] = len(p16[6])
V['matrix_16_line_chars'] = len(ML[42])
assert p16[3].strip().startswith('**[C#实测]**')
assert 'physics_probe' in p16[3] and '9 个同名同序入口' in p16[3] and '9 行共享格' in p16[3]
assert '951 generated ＋ 108 skipped' in p16[3] and '719 个 Kotlin fun 名 == 719 个 C# 引擎方法名' in p16[3]
assert '34 条引擎声明信号' in p16[3] and '16 个嵌套枚举三形状' in p16[3] and 'CCDMode' in p16[3]
assert 'PHYS_FAIL' in p16[3] and 'p5335-*' in p16[3]
assert 'physics-probe' in p16[6] and 'P5-335' in p16[6]

# --- 3. TODO / COMPLETED --------------------------------------------------------------------------------
T = (R / 'TODO.md').read_text(encoding='utf-8')
TL = T.splitlines()
V['todo_lines'] = len(TL)
assert len(TL) == 44
anchor = '。"追平 C#"的判据不能停在文档推断'
assert TL[33].count(anchor) == 1
assert TL[33].count('P5-333') == 4
assert TL[33].count('P5-334') == 2
assert TL[33].count('P5-335') == 1
assert '**103** passed' in TL[33] and '**104** passed' in TL[33] and '**105** passed' in TL[33]
assert '**17 行**、余 **65 个能力行**' in TL[33]
assert '合计 **18 行**、余 **70 行**' in TL[33]
assert '**18 行**、余 **64 个能力行**' in TL[33]
assert '合计 **19 行**、余 **69 行**' in TL[33]
assert '152 项具名检查' in TL[33] and '16 行共享格' in TL[33] and 'animation_probe' in TL[33]
assert '9 行共享格' in TL[33] and 'physics_probe' in TL[33]
assert '**105** 个已提交场景' in TL[33] and 'uid://phys5335' in TL[33]
assert 'physics-probe: passed' in TL[33]
V['todo_l34_chars'] = len(TL[33])
unchecked = [l for l in TL if l.startswith('- [ ]')]
V['todo_unchecked'] = len(unchecked)
assert any('真实 C# 对照的覆盖面（8.1 与全矩阵）' in l for l in unchecked), 'row 8.1 must stay open'
C = (R / 'docs/COMPLETED_CAPABILITIES.md').read_text(encoding='utf-8')
CL = C.splitlines()
V['completed_lines'] = len(CL)
assert len(CL) == 842
s = CL[15]
assert s.count('二十八个共享探针，272 条行为输出一致') == 1
assert s.count('／input 17／animation 16／physics 9）；') == 1
assert s.count('**矩阵口径就地更正**') == 1
assert s.count('**18 行**、余 **64 个能力行**') == 1
assert s.count('合计 19 行、余 69 行') == 1
assert s.count('P5-333') == 4
assert s.count('P5-334') == 2
assert s.count('P5-335') >= 1
assert s.count('physics_probe') >= 1 and s.count('9 行共享格') >= 1
V['completed_l16_chars'] = len(s)

# --- 4. the coverage report archive ---------------------------------------------------------------------
live = (R / 'logs/development/api-coverage.json').read_bytes()
arc = (A / 'p5335-coverage-after.json').read_bytes()
prev = (A / 'p5334-coverage-after.json').read_bytes()
assert live == arc == prev
V['coverage_bytes'] = len(arc)
V['coverage_sha256'] = sha(arc)
rep = json.loads(arc)
V['hand_written'] = rep['handWrittenHashesChecked']
V['totals'] = rep['totals']
assert V['hand_written'] == 43

# --- 5. the driver sources and their mirrors -------------------------------------------------------------
ks = (R / 'binding/src/scripts/kotlin/physics_store.kt').read_bytes()
km = (R / 'test-project/scripts/physics_store.kt').read_bytes()
ko = (A / 'p5335-physics_store.kt').read_bytes()
assert ks == km == ko, 'the Kotlin store, its deployed mirror and the archived original must agree'
V['kotlin_store_bytes'] = len(ks)
V['kotlin_store_sha'] = sha(ks)[:16]
cs = (R / 'parity/csharp-reference/scripts/PhysicsStore.cs').read_bytes()
co = (A / 'p5335-PhysicsStore.cs').read_bytes()
work = pathlib.Path('/Users/brian/projects/MMORPG/godot-kotlin-csharp-work')
cw = None
for p in work.rglob('PhysicsStore.cs'):
    cw = p.read_bytes()
    V['csharp_work_copy'] = str(p)
    break
assert cs == co and cw == cs, 'the C# store, the archived original and the work copy must agree'
V['csharp_store_bytes'] = len(cs)
V['csharp_store_sha'] = sha(cs)[:16]
kt_text = ks.decode('utf-8')
cs_text = cs.decode('utf-8')
kn = re.findall(r'fun (kotlin_\w+)\(', kt_text)
cn = re.findall(r'public (?:string|void) (kotlin_\w+)\(', cs_text)
V['kotlin_entry_points'] = len(kn)
V['csharp_entry_points'] = len(cn)
V['void_methods'] = sorted(set(re.findall(r'public void (kotlin_\w+)\(', cs_text)))
assert V['kotlin_entry_points'] == 9 and V['csharp_entry_points'] == 9
assert set(kn) == set(cn) and V['void_methods'] == []
assert kn == ['kotlin_state', 'kotlin_signal_object', 'kotlin_signal_object_3d', 'kotlin_signals_2d',
              'kotlin_signals_3d', 'kotlin_slide', 'kotlin_accessors', 'kotlin_material', 'kotlin_enum']
scn = (R / 'test-project/scene/physics_probe.tscn').read_text(encoding='utf-8')
assert 'uid://phys5335' in scn and 'unique_id=1755335001' in scn

# --- 6. the harness archive census + negative controls ---------------------------------------------------
h = json.loads((A / 'p5335-csharp-reference.json').read_bytes())
V['harness_probes'] = len(h['probes'])
V['harness_driver_copies'] = len(h['driver_copies'])
V['harness_passed'] = h['passed']
same = sum(len(p['same_lines']) for p in h['probes'])
V['harness_total_same'] = same
V['harness_zero_diff'] = len([p for p in h['probes']
                              if not p['csharp_only_lines'] and not p['kotlin_only_lines']])
ph = [p for p in h['probes'] if p['scene'] == 'physics_probe']
assert len(ph) == 1
V['phys_same_lines'] = len(ph[0]['same_lines'])
V['phys_csharp_only'] = len(ph[0]['csharp_only_lines'])
V['phys_kotlin_only'] = len(ph[0]['kotlin_only_lines'])
V['phys_csharp_exit'] = ph[0]['csharp_exit']
V['phys_csharp_result'] = ph[0]['csharp_result']
assert V['phys_same_lines'] == 9 and V['phys_csharp_only'] == 0 and V['phys_kotlin_only'] == 0
assert V['phys_csharp_exit'] == 0 and V['phys_csharp_result'] == 'PHYS_RESULT failures=0'
assert same == 272 and V['harness_probes'] == 27
assert V['harness_zero_diff'] == 15
per = [len(p['same_lines']) for p in h['probes']]
V['harness_per_driver'] = per
assert sum(per) == same
copies = [c for c in h['driver_copies'] if c.get('file') == 'physics_probe.gd']
V['phys_driver_copy'] = copies
assert len(copies) == 1 and copies[0]['script_paths_swapped'] == 2
bstep = h['steps'][0]
V['build_step'] = {k: bstep[k] for k in ('step', 'exit', 'warnings', 'errors', 'assembly_sha256')}
assert bstep['step'] == 'dotnet build -c Debug' and bstep['exit'] == 0
assert bstep['errors'] == 0 and bstep['warnings'] == 48
assert bstep['assembly_sha256'].startswith('34dba13b8897c10d')
assert h['steps'][1]['step'] == 'godot --headless --import' and h['steps'][1]['exit'] == 0
V['harness_steps'] = [s['step'] for s in h['steps']]
# the build log re-derives the 24-site / 48-line warning accounting
bl = (R / 'logs/development/csharp-reference-build.log').read_text(encoding='utf-8', errors='replace')
wl = [l for l in bl.splitlines() if ': warning ' in l]
V['build_warning_lines'] = len(wl)
wc = collections.Counter(l.split('(', 1)[0].split('/')[-1] for l in wl)
V['build_warning_files'] = dict(wc)
assert len(wl) == 48 and wc == collections.Counter({'AnimationStore.cs': 44, 'InputStore.cs': 4})
assert re.findall(r'(\d+) Warning', bl) == ['24']
# Kotlin negative then restore
kt = (A / 'p5335-kt-neg-run.log').read_text(encoding='utf-8')
fails = [l for l in kt.splitlines() if l.startswith('PHYS_FAIL')]
V['kt_neg_fails'] = len(fails)
assert len(fails) == 2
for l in fails:
    assert 'vyzero_=true' in l.split('got ', 1)[1].split(' want ', 1)[0]
    assert 'vyzero=true' in l.split(' want ', 1)[1]
    got, want = l.split('got ', 1)[1].split(' want ', 1)
    assert got.replace('vyzero_', 'vyzero') == want
assert 'PHYS_RESULT failures=2' in kt and 'table_hits=9' in kt
kr = (A / 'p5335-kt-restore-run.log').read_text(encoding='utf-8')
assert 'PHYS_RESULT failures=0' in kr and 'PHYS_FAIL' not in kr
assert 'PHYS_SLIDE floor=true wall=false count=1 collider=StaticBody2D up=true vyzero=true' in kr
# C# negative then restore (the archived green rerun IS the restore proof)
cn = (A / 'p5335-cs-neg-run.log').read_text(encoding='utf-8')
assert cn.count('CSHARP_REFERENCE FAILED') == 1
assert 'physics_probe: C# exit 1 PHYS_RESULT failures=2 | Kotlin passed | same 6, C#-only 5, Kotlin-only 3' in cn
gr = (A / 'p5335-csharp-reference.log').read_text(encoding='utf-8')
assert gr.count('CSHARP_REFERENCE passed') == 1
assert 'physics_probe: C# exit 0 PHYS_RESULT failures=0 | Kotlin passed | same 9, C#-only 0, Kotlin-only 0' in gr
inv = json.loads((A / 'p5335-inventory.log').read_text(encoding='utf-8')
                 .rsplit('INVENTORY_RC=0', 1)[0].strip())
V['inventory_family'] = inv['family']
V['inventory_generated'] = inv['kotlin_status']['generated']
V['inventory_skipped'] = len(inv['kotlin_skipped'])
V['inventory_decl_funs'] = inv['kotlin_decl_funs']
V['inventory_signals'] = inv['signals_total']
V['inventory_enums'] = len(inv['enums'])
V['inventory_parity_misses'] = len(inv['parity_misses'])
assert inv['family'] == 29 and inv['kotlin_status']['generated'] == 951
assert len(inv['kotlin_skipped']) == 108 and inv['kotlin_decl_funs'] == 719
assert inv['signals_total'] == 34 and len(inv['enums']) == 16
assert inv['enum_suffix_count'] == 11 and len(inv['enum_renamed_nosuffix']) == 1
assert len(inv['parity_misses']) == 0
skc = collections.Counter(x.split('.')[0] for x in inv['kotlin_skipped'])
V['inventory_skip_breakdown'] = dict(skc)
assert skc == collections.Counter({'PhysicsDirectBodyState3DExtension': 50,
                                   'PhysicsDirectBodyState2DExtension': 48,
                                   'CollisionObject2D': 5, 'CollisionObject3D': 3,
                                   'RigidBody2D': 1, 'RigidBody3D': 1})

# --- 7. the gate logs -----------------------------------------------------------------------------------
for name, key in (('p5335-check.log', 'CHECK_RC'), ('p5335-uids.log', 'UIDS_RC'),
                  ('p5335-coverage.log', 'COVERAGE_RC')):
    t = (A / name).read_text(encoding='utf-8')
    rc = re.findall(r'^' + key + r'=(-?\d+)$', t, re.M)
    assert rc and int(rc[-1]) == 0, (name, rc)
    V[key] = int(rc[-1])
    V[name + '_bytes'] = len(t.encode('utf-8'))
ck = (A / 'p5335-check.log').read_text(encoding='utf-8')
V['check_lines'] = len(ck.splitlines())
assert V['check_lines'] == 179, V['check_lines']
assert ck.count('physics-probe: passed') == 1
assert ck.count('animation-probe: passed') == 1
assert 'verify-scene-uids: 105 committed scenes' in ck
ud = (A / 'p5335-uids.log').read_text(encoding='utf-8')
assert 'verify-scene-uids: 105 committed scenes' in ud
cv = (A / 'p5335-coverage.log').read_text(encoding='utf-8')
V['caught'] = len(re.findall(r': caught', cv))
assert V['caught'] == 52, V['caught']
def fam_of(prefix):
    parts = prefix.split('/')
    return 'report' if len(parts) == 2 else parts[1]


fam = collections.Counter(fam_of(l.split(':', 1)[0].strip())
                          for l in cv.splitlines() if ': caught' in l)
V['caught_families'] = len(fam)
V['caught_family_sizes'] = sorted(fam.values())
assert sorted(fam.values()) == [5, 6, 7, 7, 8, 8, 11] and sum(fam.values()) == 52
assert fam['report'] == 5 and fam['owner-mount'] == 11 and fam['typed-array-element'] == 8

print(json.dumps(V, ensure_ascii=False, indent=1, default=str))
