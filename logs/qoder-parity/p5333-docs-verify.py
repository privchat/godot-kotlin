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
r18 = cells(rows['1.8'])
assert len(r18) == 7 and r18[3].strip() == '完整'
assert '[C#实测]' in r18[4] and 'P5-333' in r18[4] and '172 项具名检查' in r18[4]
V['signoff_18_evidence_chars'] = len(r18[4])
r81 = cells(rows['8.1'])
V['signoff_81_cells'] = len(r81)
assert 'P5-333' in rows['8.1'] and '**103** passed' in rows['8.1']
assert '二十五驱动' in rows['8.1'] and '247 行' in rows['8.1']
assert '**16 行**' in rows['8.1'] and '余 **71 行**' in rows['8.1']
V['signoff_81_chars'] = len(rows['8.1'])
V['signoff_81_p5333_hits'] = rows['8.1'].count('P5-333')
# every row must keep the five-column shape (7 split cells)
bad = [k for k, l in rows.items() if len(cells(l)) != 7]
V['signoff_malformed'] = bad
assert not bad, bad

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
assert len(measured) == 16 and len(cap) - len(measured) == 66
assert len(idx3) == 17 and 88 - len(idx3) == 71
assert '1.8' in measured
assert len(elsewhere) == 6
diff = [k for k in range(489) if ML[k] != head[k]]
V['matrix_changed_lines'] = [k + 1 for k in diff]
assert diff == [44], diff
p18 = cells(ML[44])
V['matrix_18_p3_chars'] = len(p18[3])
V['matrix_18_p6_chars'] = len(p18[6])
V['matrix_18_line_chars'] = len(ML[44])
assert p18[3].strip().startswith('**[C#实测]**')

# --- 3. TODO / COMPLETED --------------------------------------------------------------------------------
T = (R / 'TODO.md').read_text(encoding='utf-8')
TL = T.splitlines()
V['todo_lines'] = len(TL)
assert len(TL) == 44
anchor = '。"追平 C#"的判据不能停在文档推断'
assert TL[33].count(anchor) == 1
assert TL[33].count('P5-333') == 1
assert '**103** passed' in TL[33] and '**16 行**、余 **66 个能力行**' in TL[33]
V['todo_l34_chars'] = len(TL[33])
unchecked = [l for l in TL if l.startswith('- [ ]')]
V['todo_unchecked'] = len(unchecked)
assert any('真实 C# 对照的覆盖面（8.1 与全矩阵）' in l for l in unchecked), 'row 8.1 must stay open'
C = (R / 'docs/COMPLETED_CAPABILITIES.md').read_text(encoding='utf-8')
CL = C.splitlines()
V['completed_lines'] = len(CL)
assert len(CL) == 842
s = CL[15]
assert s.count('二十五个共享探针，247 条行为输出一致') == 1
assert s.count('／threaded 13／input 17）；') == 1
assert s.count('二十三个共享探针，217 条') == 0
assert s.count('**矩阵口径就地更正**') == 1
assert s.count('**16 行**、余 **66 个能力行**') == 1
assert s.count('合计 17 行、余 71 行') == 1
assert s.count('P5-333') == 1
V['completed_l16_chars'] = len(s)

# --- 4. the coverage report archive ---------------------------------------------------------------------
live = (R / 'logs/development/api-coverage.json').read_bytes()
arc = (A / 'p5333-coverage-after.json').read_bytes()
prev = (A / 'p5332-coverage-after.json').read_bytes()
assert live == arc == prev
V['coverage_bytes'] = len(arc)
V['coverage_sha256'] = sha(arc)
rep = json.loads(arc)
V['hand_written'] = rep['handWrittenHashesChecked']
V['totals'] = rep['totals']

# --- 5. the driver sources and their mirrors -------------------------------------------------------------
ks = (R / 'binding/src/scripts/kotlin/input_store.kt').read_bytes()
km = (R / 'test-project/scripts/input_store.kt').read_bytes()
ko = (A / 'p5333-input-store-original.kt').read_bytes()
assert ks == km == ko, 'the Kotlin store, its deployed mirror and the archived original must agree'
V['kotlin_store_bytes'] = len(ks)
V['kotlin_store_sha'] = sha(ks)[:16]
cs = (R / 'parity/csharp-reference/scripts/InputStore.cs').read_bytes()
co = (A / 'p5333-InputStore-original.cs').read_bytes()
work = pathlib.Path('/Users/brian/projects/MMORPG/godot-kotlin-csharp-work')
cw = None
for p in work.rglob('InputStore.cs'):
    cw = p.read_bytes()
    V['csharp_work_copy'] = str(p)
    break
assert cs == co and cw == cs, 'the C# store, the archived original and the work copy must agree'
V['csharp_store_bytes'] = len(cs)
V['csharp_store_sha'] = sha(cs)[:16]
V['kotlin_entry_points'] = len(re.findall(r'fun (kotlin_\w+)\(', ks.decode('utf-8')))
V['csharp_entry_points'] = len(re.findall(r'public string (kotlin_\w+)\(', cs.decode('utf-8')))
assert V['kotlin_entry_points'] == V['csharp_entry_points'] == 17

# --- 6. the harness archive census ----------------------------------------------------------------------
h = json.loads((A / 'p5333-csharp-reference.json').read_bytes())
V['harness_probes'] = len(h['probes'])
V['harness_driver_copies'] = len(h['driver_copies'])
V['harness_passed'] = h['passed']
same = sum(len(p['same_lines']) for p in h['probes'])
V['harness_total_same'] = same
V['harness_zero_diff'] = len([p for p in h['probes']
                              if not p['csharp_only_lines'] and not p['kotlin_only_lines']])
inp = [p for p in h['probes'] if p['scene'] == 'input_probe']
assert len(inp) == 1
V['input_same_lines'] = len(inp[0]['same_lines'])
V['input_csharp_only'] = len(inp[0]['csharp_only_lines'])
V['input_kotlin_only'] = len(inp[0]['kotlin_only_lines'])
V['input_csharp_exit'] = inp[0]['csharp_exit']
assert V['input_same_lines'] == 17 and V['input_csharp_only'] == 0 and V['input_kotlin_only'] == 0
assert same == 247 and V['harness_probes'] == 25
per = [len(p['same_lines']) for p in h['probes']]
V['harness_per_driver'] = per
assert sum(per) == same
neg = json.loads((A / 'p5333-negative.json').read_bytes())
ch = neg['checks']
V['negative_checks'] = len(ch)
V['negative_ok'] = len([k for k, v in ch.items() if v['ok'] is True])
V['negative_all_ok'] = neg['all_ok']
V['negative_failed'] = neg['failed']
assert V['negative_checks'] == 172 and V['negative_ok'] == 172
assert neg['total'] == 172 and neg['ok'] == 172 and neg['all_ok'] is True and neg['failed'] == []

# --- 7. the gate logs -----------------------------------------------------------------------------------
for name, key in (('p5333-check.log', 'CHECK_RC'), ('p5333-uids.log', 'UIDS_RC'),
                  ('p5333-coverage.log', 'COVERAGE_RC')):
    t = (A / name).read_text(encoding='utf-8')
    rc = re.findall(r'^' + key + r'=(-?\d+)$', t, re.M)
    assert rc and int(rc[-1]) == 0, (name, rc)
    V[key] = int(rc[-1])
    V[name + '_bytes'] = len(t.encode('utf-8'))
cv = (A / 'p5333-coverage.log').read_text(encoding='utf-8')
V['caught'] = len(re.findall(r': caught', cv))
assert V['caught'] == 52

print(json.dumps(V, ensure_ascii=False, indent=1, default=str))
print('P5333_DOCS_VERIFY_OK')