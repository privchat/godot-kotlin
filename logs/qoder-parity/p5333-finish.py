import ast, collections, hashlib, json, pathlib, re, subprocess, sys

ROOT = pathlib.Path('/Users/brian/projects/MMORPG/godot-kotlin')
A = ROOT / 'logs/qoder-parity'
M = {}


def measure(name, key):
    t = (A / name).read_text(encoding='utf-8')
    m = re.findall(r'^' + key + r'=(-?\d+)$', t, re.M)
    assert m, (name, key, 'no RC trailer')
    M[key] = int(m[-1])
    assert M[key] == 0, (name, M[key])
    return t


def sha(b):
    return hashlib.sha256(b).hexdigest()


# --- 1. the three gates ----------------------------------------------------------------------------------
ck = measure('p5333-check.log', 'CHECK_RC')
uk = measure('p5333-uids.log', 'UIDS_RC')
cv = measure('p5333-coverage.log', 'COVERAGE_RC')

# --- 2. check: passed count, distinct names, per-name reconciliation, line diff ---------------------------
def passed(t):
    return [l for l in t.splitlines() if ': passed' in l]


prev_ck = (A / 'p5332-check.log').read_text(encoding='utf-8')
p333, p332 = passed(ck), passed(prev_ck)
n333 = [l.split(':')[0] for l in p333]
n332 = [l.split(':')[0] for l in p332]
c333, c332 = collections.Counter(n333), collections.Counter(n332)
added = sorted((c333 - c332).elements())
lost = sorted((c332 - c333).elements())
cross = len(re.findall(r': passed', ck))
L333, L332 = ck.splitlines(), prev_ck.splitlines()
DEPLOY = 'Build and deployment verified: '
UIDS = 'verify-scene-uids: '
rem = list((collections.Counter(L332) - collections.Counter(L333)).elements())
addl = list((collections.Counter(L333) - collections.Counter(L332)).elements())
assert added == ['input-probe'] and lost == [], (added, lost)
assert cross == len(p333)
rem_other = [x for x in rem if not x.startswith(DEPLOY)]
add_other = [x for x in addl if not x.startswith(DEPLOY)]
assert len(rem_other) == 1 and rem_other[0].startswith(UIDS), rem_other
assert len(add_other) == 2 and 'input-probe: passed' in add_other, add_other
u_old = rem_other[0]
u_new = [x for x in add_other if x != 'input-probe: passed'][0]
mo = re.match(r'verify-scene-uids: (\d+) committed scenes', u_old)
mn = re.match(r'verify-scene-uids: (\d+) committed scenes', u_new)
assert mo and mn, (u_old, u_new)
assert u_old.replace(mo.group(1), '<n>', 1) == u_new.replace(mn.group(1), '<n>', 1)
M['uids_check_old'], M['uids_check_new'] = int(mo.group(1)), int(mn.group(1))
NEW = 'input-probe: passed'
assert L333.count(NEW) == 1
M['insert_at'] = L333.index(NEW) + 1


def norm(lines):
    out = []
    for l in lines:
        if l.startswith(DEPLOY):
            out.append(DEPLOY + '<digest>')
        elif l.startswith(UIDS):
            out.append(re.sub(r'^verify-scene-uids: \d+', 'verify-scene-uids: <n>', l))
        else:
            out.append(l)
    return out


a2 = [l for l in L333 if l != NEW]
assert len(a2) == len(L332), (len(a2), len(L332))
assert norm(a2) == norm(L332), 'the check log changed beyond the new probe, digests and scene count'
M['passed'] = len(p333)
M['distinct'] = len(c333)
M['passed_prev'] = len(p332)
M['distinct_prev'] = len(c332)
M['annotated'] = len([l for l in p333 if not l.endswith(': passed')])
M['check_lines'] = len(L333)
M['check_lines_prev'] = len(L332)
M['norm_identical'] = len(a2)
M['rem_total'] = len(rem)
M['add_total'] = len(addl)
M['deploy_rem'] = len(rem) - len(rem_other)
M['deploy_add'] = len(addl) - len(add_other)
M['digest'] = re.findall(r'^' + DEPLOY + r'([0-9a-f]+)$', ck, re.M)[0]
assert M['digest'] == 'e084a521e70babb8', M['digest']

# --- 3. uids: independent re-enumeration -----------------------------------------------------------------
m = re.search(r'verify-scene-uids: (\d+) committed scenes', uk)
assert m, uk[-400:]
M['scenes'] = int(m.group(1))
assert M['uids_check_new'] == M['scenes'], (M['uids_check_new'], M['scenes'])
tracked = subprocess.run(['git', 'ls-files', '*.tscn'], cwd=ROOT, text=True,
                         capture_output=True, check=True).stdout.split()
scenes = [ROOT / n for n in tracked if (ROOT / n).exists()]
uids, nodeids, nodelines = [], [], 0
for p in scenes:
    lines = p.read_text(encoding='utf-8').splitlines()
    header = next((l for l in lines if l.startswith('[gd_scene')), '')
    u = re.search(r'uid="(uid://[a-z0-9]+)"', header)
    assert u, p
    uids.append(u.group(1))
    for l in lines:
        if l.startswith('[node '):
            nodelines += 1
            nid = re.search(r'unique_id=([1-9]\d*)', l)
            assert nid, (p, l[:70])
            nodeids.append(int(nid.group(1)))
assert len(scenes) == M['scenes'], (len(scenes), M['scenes'])
assert len(set(uids)) == len(uids)
assert len(set(nodeids)) == len(nodeids)
assert uids.count('uid://input5333') == 1
assert nodeids.count(1755333321) == 1
M['uids_unique'] = len(set(uids))
M['node_lines'] = nodelines
M['node_ids_unique'] = len(set(nodeids))
assert M['scenes'] == len(scenes)

# --- 4. coverage: negatives, totals, report archive ------------------------------------------------------
M['caught'] = len(re.findall(r': caught', cv))
assert M['caught'] == 52, M['caught']
mt = re.search(r'verify-coverage: (\d+) member\(s\) listed one by one across (\d+) classes '
               r'\(input ([0-9a-f]+), generated ([0-9a-f]+)\)', cv)
assert mt, cv[:400]
M['members'], M['classes'] = int(mt.group(1)), int(mt.group(2))
M['manifest_input'], M['manifest'] = mt.group(3), mt.group(4)
ms = re.search(r'API_STATS=classes=(\d+) methods=(\d+) properties=(\d+) skipped=(\d+) manifest=([0-9a-f]+)', cv)
assert ms
M['api_stats'] = 'classes=%s methods=%s properties=%s skipped=%s manifest=%s' % ms.groups()
assert M['api_stats'] == 'classes=1058 methods=15700 properties=4264 skipped=1143 manifest=5da69a8ee7317238'
live = ROOT / 'logs/development/api-coverage.json'
raw = live.read_bytes()
arc = A / 'p5333-coverage-after.json'
assert not arc.exists(), 'archive already exists — refusing to overwrite evidence'
arc.write_bytes(raw)
prev = (A / 'p5332-coverage-after.json').read_bytes()
M['report_bytes'] = len(raw)
M['report_sha'] = sha(raw)[:16]
M['report_same_as_p5332'] = raw == prev
rep = json.loads(raw)
M['hand_written'] = rep['handWrittenHashesChecked']
M['totals'] = rep['totals']
assert M['totals'] == {'classes': 1058, 'membersListed': 21107, 'methodsTotal': 16837,
                       'methodsGenerated': 15700, 'methodsCoveredByProperty': 0, 'methodsSkipped': 1137,
                       'propertiesTotal': 4270, 'propertiesGenerated': 4264, 'propertiesSkipped': 6}, M['totals']
assert rep['manifest']['generated'].startswith(M['manifest'])

# --- 5. the measured sentences ---------------------------------------------------------------------------
reg = (
    '整份回归 `dev.py check --headless` **CHECK_RC=0**／**%d** passed（%d 个不同名，与 P5-332 的 %d／%d '
    '逐项名单对账 added=[input-probe]／lost=[]，另以 `: passed` 出现次数交叉核对同得 %d；'
    '**计数口径就地更正**：%d 条标记带尾注、不以 `: passed` 结尾，按 endswith 读会少算这 %d 条，'
    '留证 `p5333-check-diff.log`／`p5333-finish-expectbug.log`）、本轮 %d 行／上轮 %d 行，'
    '内容多重集差集 removed %d／added %d＝**%d 条部署摘要**〔Build and deployment verified〕'
    '＋1 条 `verify-scene-uids` 计数行（%d→%d，check 日志自己也跑该门禁）＋唯一一条新增 '
    '`input-probe: passed`（插在第 %d 行）；**双路核对**：去掉这一条新增行后两份各 %d 行，'
    '把部署摘要与场景计数归一化后 **%d 行按位逐字节相同**，即除新探针/摘要/场景数外零改动）、'
    '`verify-scene-uids` **UIDS_RC=0**／**%d** 个已提交场景（独立枚举复核 %d 个互异 uid、0 重复，'
    '%d 条 node 行全带 unique_id 且 %d 个互异，`uid://input5333` 与 `unique_id=1755333321` 各唯一；'
    'check 日志内同一行也报 %d，两份日志同值；部署摘要 %s，与绿跑构建同值）、'
    '`dev.py verify-coverage` **COVERAGE_RC=0**／'
    '**%d** 条负例全部 caught（6 族 47＋报告完整性 5，双路核对 6+7+8+7+8+11+5=52）、'
    'API_STATS `%s`、`handWrittenHashesChecked` **%d**（源码裁定：`mirroredHashes` 只扫 '
    '`src/nativeMain/kotlin`〔`binding/godot-api.gradle.kts:2284`〕，`input_store.kt` 在 `src/scripts/kotlin` 故不入分母）、'
    'totals 逐字未动（21107 成员／1058 类）、manifest `%s`；`api-coverage.json` **%d B（`%s…`）**，'
    '与归档 `p5332-coverage-after.json` %s'
) % (M['passed'], M['distinct'], M['passed_prev'], M['distinct_prev'], M['passed'],
     M['annotated'], M['annotated'], M['check_lines'], M['check_lines_prev'],
     M['rem_total'], M['add_total'], M['deploy_rem'], M['uids_check_old'], M['uids_check_new'],
     M['insert_at'], M['norm_identical'], M['norm_identical'],
     M['scenes'], M['uids_unique'], M['node_lines'],
     M['node_ids_unique'], M['uids_check_new'], M['digest'], M['caught'], M['api_stats'],
     M['hand_written'], M['manifest'], M['report_bytes'], M['report_sha'],
     '逐字节相同（本轮未动生成器）' if M['report_same_as_p5332'] else '不同（须逐字段对账）')
assert M['report_same_as_p5332'], 'the coverage report moved without a generator change — investigate'

core = (
    'P5-333：矩阵 **1.8 输入**的 C# 基线列由原文「全 + 事件类型化」的文档推断升为 **[C#实测]**——'
    '第二十五共享驱动 `input_probe`（`input_store.kt` 继承 `Control()`／`InputStore.cs` 继承 `Control`，'
    '宿主是 `CanvasLayer`「InputLayer」下的 `Control`，矩形在 INPUT_GUI 前恒为空、`mouse_filter=STOP`），'
    '17 个同名同序入口＝15 个判据格＋`kotlin_reset`＋`kotlin_state`，在锁定的官方 4.8-beta2 .NET 编辑器'
    '（`4.8.beta2.mono.official.cafc17a19`）实跑，**17 行共享格逐字相同**、C#-only 0／Kotlin-only 0、'
    '两侧 exit 0、`INPUT_RESULT failures=0`。十五格＝单例入口持引擎实例 id＋静态属性往返、'
    '`InputEventKey` 18 字段与四种 `as_text` 对同文件 GDScript 孪生逐字相等、修饰键位域与上转/下转、'
    '鼠标 20 字段（`accumulate` 最后跑）、手柄事件 8＋查询 7（`get_joy_name` 先跑以避开 '
    '`HashMap::operator[]` 插入默认条目引发的 ERR_FAIL，`core/input/input.cpp:627-630`／'
    '`core/templates/hash_map.h:572-580`／`input.cpp:2408-2416`）、`InputMap` 15 字段'
    '（`event_is_action` 因引擎把 device 0 归一到 16〔`input_map.cpp:203-215`〕而用第二次同形探针）、'
    '动作状态 8＋按键状态 3、十个枚举 300 常量只比整数、MIDI 8 字段＋`as_text`（含 channel）、'
    'meta 定宽用 float 精确值行为化实测、`parse_input_event`＋`flush_buffered_events` 送进 '
    '`_input`/`_unhandled_input`（`inputs=1 shortcuts=1 unhandledkeys=1 unhandled=1 key=75 keycasts=2 '
    'modcasts=2 midicasts=0`）、viewport 自己的拾取 `push_input(e, true)` 送进 `_gui_input`'
    '（`clicks=1 keycast=0 buttoncast=2`）、三个 emulate/ignore 布尔往返而 `mouse_mode`/光标只读'
    '（`display_server_headless.h:164-174` setter 空实现）。**分母重算**：输入族 19 类／'
    '**313 个成员（243 方法＋70 属性）／313 已生成／0 跳过**，逐类 P5333_DENOM 19 行与 '
    'P5333_TOTALS／P5333_EMIT_TOTALS 双路同得 313。**九条语言差异（记录，不影响判据）**：'
    '① 102 个标量槽 **98 异 4 同宽异拼写**（C# 由 meta 定宽，`bindings_generator.cpp:3697-3757`）；'
    '② int 元素类型化数组 C# `Array<int>` vs Kotlin `List<Long>`（元素绕过加宽，`:4095-4097`）——'
    '**就地更正此前批次误记的 `Array<long>`，历史批注不改写**；③ packed C# `int[]` vs Kotlin `List<Long>`'
    '（`INSERT_ARRAY`，`:4979`）；④ 300 常量里 **235 处拼写差异**（`Key.Key0` 但 `MidiMessage.NoteOn`、'
    '`Input.MouseModeEnum`、`InputEventMidi`／`MidiMessage`）；⑤ `InputEventJoypadButton.Pressure` 的 '
    '`[Obsolete]` 只在 C# 以**两条 CS0618** 出现（`InputStore.cs:232`／`:239`），标注烤进官方 GodotSharp.dll，'
    '本机 `modules/mono` 全文与随包 `GodotSharp.xml`（16828167 B）各 **0 命中**（分母即这两份全文），'
    'MSBuild 汇总 2 Warning(s) 而 harness 按 `: warning ` 行计数为 4（`parity/csharp_reference.py:495`），'
    '4＝2 站点×2 次出现已对账；⑥ 2 个 `Nullable<Vector2>` 默认参；⑦ `InputEvent.xformed_by` 返回 '
    'C# 非空／Kotlin `InputEvent?`（METADATA_OBJECT_IS_REQUIRED）；⑧ `action_get_events` Kotlin 带 owner '
    '参数且元素可空／C# 裸 `Array<InputEvent>`；⑨ **`InputMap.get_actions` Kotlin 仍擦除 `List<Any?>`／'
    'C# `Array<StringName>`——P5-332 (b) 的剩余缺口，本格以 `erased=true` 如实记录而非声称追平**。'
    '**双侧负对照**：`kotlin_midi` 的 `midi.channel = 1L`→`2L`（C# 源、Kotlin 源、部署镜像三处同改，'
    '`kotlin_width` 的 `channel = 7L` 故意不动），两侧 build exit 0／0 错误（Kotlin 摘要 '
    '`e084a521e70babb8`→`0aaf7d28feab94d7`，证明改动进了产物）、引擎照常启动打印 BEGIN、'
    '**恰好一条 `INPUT_FAIL` 点名 MIDI 面**（`channel=false text=false chan=false`，其余 7 字段仍 true）、'
    '`failures=1`、exit 1、18 行全印、零崩溃、零引擎 ERROR、九键账本全 0 且与绿跑相等、'
    '**两侧 FAIL 文本逐字节相同**、未动的 15 行判据格逐字节不变（removed 恰 2／added 恰 3）；'
    '还原后 C# 程序集回 `d2958c7362a1d960…`、C# 日志逐字节复绿（2276 B），Kotlin 源与镜像逐字节回到归档原件、'
    '摘要回 `e084a521e70babb8`、日志逐字节复绿（6591 B／39 行／`9e2e95496ac8f279…`），'
    '**172 项具名检查全 ok**（`NEG_RC=0`）。另有我自己的期望红与控制脚本红各一处已先归档后更正：'
    '`InputEventKey` 覆写 `is_action_type()` 恒 true（`core/input/input_event.h:193`，基类 '
    '`input_event.cpp:111-113` 才答 false），红档 FAIL 印的仍是 `actiontype=true`——store 从未被改、'
    '错的是 GDScript 期望；控制脚本首跑 155/159（未动行数照抄 14 而 input 是 15、'
    '把 MSBuild 的 2 与按行计数的 4 混为一谈、以及该条 actiontype 期望），'
    '留证 `p5333-negative-checkbug.{log,json}`。**覆盖面如实限定**：headless 无手柄/无 MIDI/无触摸，'
    '手柄与 MIDI 格量构造往返与空答/拒绝而非真实设备事件；`mouse_mode`/光标写入、'
    '`load_from_project_settings`（清空映射）、移动端触摸激活 Button 不在本格；'
    '五个输入虚方法的处理开关由**引擎**在 `NOTIFICATION_READY` 打开（`scene/main/node.cpp:255-270`），'
    '不是绑定打开；8 个带 compat 的方法只有 `Input.vibrate_handheld` 产生额外 C# 重载，'
    'compat MethodInfo 本身未读（需引擎实跑）。'
)
census = (
    '**矩阵口径就地更正**：主表 88 行＝82 能力行（六列）＋6 元行（三列、无基线列），'
    '能力行基线列已升 [C#实测] 的 **16 行**、余 **66 个能力行**；8.1 记号落在其证据列，'
    '按该列口径合计 17 行、余 71 行。'
)
ev81 = (
    'P5-333 真实 C# 实测对照由二十四驱动扩到 **二十五驱动**（新增 `input_probe`，矩阵 **1.8 输入**的 '
    'C# 基线列由原文「全 + 事件类型化」的文档推断升 **[C#实测]**）：**二十五驱动共 247 行**共享格逐字相同'
    '（230＋input 17＝247，逐驱动 8+7+10+6+4+7+6+7+10+7+11+9+15+12+11+12+11+10+7+8+11+14+14+13+17 '
    '双路核对同得 247；38 个 C# 脚本类＋KFormat.cs 共 39 个 .cs、driver_copies 26 条），'
    'C# 程序集 d2958c7362a1d960…、dotnet build -c Debug exit 0／0 错误／**2 条 CS0618 警告**'
    '（P5-333 起：`InputEventJoypadButton.Pressure` 的 `[Obsolete]`，`InputStore.cs:232`／`:239`；'
    'MSBuild 汇总「2 Warning(s)」而 harness 按 `: warning ` **行**计数为 4，4＝2 站点×2 次出现，'
    '此前各批为 0 警告），NuGet 只从编辑器自带 nupkgs 还原，--import 首跑 exit −6（已知 ANGLE 崩溃）后重试 exit 0；'
    '零语言差异的驱动由 12 增到 **13** 个（input 的 C#-only 0／Kotlin-only 0）。'
    '**input 的九条语言差异**（标量宽度 102 槽 98 异 4 同宽异拼写、int 元素 `Array<int>` vs `List<Long>`'
    '〔更正此前误记的 `Array<long>`〕、packed `int[]` vs `List<Long>`、枚举 235 处拼写差异、'
    '`Pressure` 的 `[Obsolete]` 两条 CS0618、2 个 `Nullable<Vector2>` 默认参、`xformed_by` 返回可空性、'
    '`action_get_events` 的 owner 参数与元素可空性、`get_actions` 仍擦除）已逐条源码归因或编译期诊断，'
    '其中 `[Obsolete]` 在本机 `modules/mono` 全文与随包 GodotSharp.xml（16828167 B）各 0 命中'
    '（分母即这两份全文），故只归因到编译期诊断、不声称在生成器源码里见到它。'
    '**双侧负对照**：`kotlin_midi` 的 channel 1→2 三处同改，两侧 build exit 0／0 错误、引擎照常启动、'
    '恰好一条 `INPUT_FAIL` 点名 MIDI 面、failures=1、exit 1、18 行全印、零崩溃零引擎 ERROR、'
    '九键账本全 0 且与绿跑相等、两侧 FAIL 文本逐字节相同、未动的 15 行判据格逐字节不变'
    '（removed 恰 2／added 恰 3）；还原后 C# 程序集回 d2958c7362a1d960…、C# 日志逐字节复绿（2276 B），'
    'Kotlin 源与镜像逐字节回到归档原件、摘要回 e084a521e70babb8、日志逐字节复绿'
    '（6591 B／39 行／9e2e95496ac8f279…），**172 项具名检查全 ok**（p5333-negative.json，NEG_RC=0）。'
    '另有我自己的期望红（`InputEventKey.is_action_type()` 恒 true，`input_event.h:193`）与'
    '控制脚本首跑 155/159 四处红，均先归档后更正（p5333-kt-red-actiontype.log／'
    'p5333-negative-checkbug.{log,json}）。' + reg + '。'
    '**矩阵口径**：主表 88 行＝82 能力行（六列）＋6 元行（三列、无基线列），能力行基线列已升 [C#实测] 的 '
    '**16 行**（1.3／1.4／1.8／1.9／1.10／1.12／1.14／2.8／2.9／2.11／2.14／6.1／6.2／6.3／6.5／6.11）、'
    '余 **66 个能力行**；8.1 记号落在其证据列，按该列口径合计 **17 行**、余 **71 行**'
    '（分母重算：主表 L32–L168 的 88 个 id 行＝72 个八格良构行＋10 个畸形能力行＋6 个五格元行，'
    '72＋10＝82 能力行；index-3 口径 16→17，另有 6 行〔1.13／2.5／2.6／3.2／3.3／3.5〕记号落在别处，'
    '畸形行集合与 HEAD 逐字相同）。**覆盖面如实限定**：headless 无手柄/无 MIDI/无触摸，'
    '手柄与 MIDI 格量构造往返与空答/拒绝；`mouse_mode`/光标写入、`load_from_project_settings`、'
    '移动端触摸激活 Button 不在本格；`InputMap.get_actions` 的 StringName 元素仍擦除，'
    '是 P5-332 (b) 的剩余缺口、本轮未补。证据 logs/qoder-parity/p5333-*'
    '（七步干净副本 CI 与双配置导出留 Codex 独立复验）'
)

# --- 6. TODO.md L34 --------------------------------------------------------------------------------------
T = ROOT / 'TODO.md'
tsrc = T.read_text(encoding='utf-8')
TL = tsrc.splitlines()
assert len(TL) == 44, len(TL)
anchor = '。"追平 C#"的判据不能停在文档推断'
assert TL[33].count(anchor) == 1
old = '证据 `logs/qoder-parity/p5332-*`' + anchor
assert TL[33].count(old) == 1
census_todo = (
    '**矩阵口径**：能力行基线列已升 [C#实测] 的 **16 行**、余 **66 个能力行**；'
    '按 8.1 证据列口径合计 **17 行**、余 **71 行**。'
)
body = core + reg + '。'
TL[33] = TL[33].replace(old, '证据 `logs/qoder-parity/p5332-*`。' + body + census_todo + anchor, 1)
tout = '\n'.join(TL) + ('\n' if tsrc.endswith('\n') else '')
assert tout != tsrc
T.write_text(tout, encoding='utf-8')

# --- 7. COMPLETED_CAPABILITIES.md L16 --------------------------------------------------------------------
C = ROOT / 'docs/COMPLETED_CAPABILITIES.md'
csrc = C.read_text(encoding='utf-8')
CL = csrc.splitlines()
assert len(CL) == 842, len(CL)
s = CL[15]
oldlabel = ('| C# 对照 | 锁定的官方 .NET 版本执行二十三个共享探针，217 条行为输出一致（lifecycle 8／physics_virtuals 7／'
            'query 10／game 6／null_slot 4／export_scalar 7／export_object 6／method_meta 7／signal_meta 10／'
            'member_meta 7／container_meta 11／enum_meta 9／math_meta 15／bind_meta 12／accessor_meta 11／'
            'cross_script 12／swap 11／ref_life 10／null_semantics 7／signal_ownership 8／singleton 11／'
            'transform 14／fileio 14）；')
assert s.count(oldlabel) == 1, s.count(oldlabel)
newlabel = oldlabel.replace('二十三个共享探针，217 条行为输出一致', '二十五个共享探针，247 条行为输出一致')
newlabel = newlabel.replace('／fileio 14）；', '／fileio 14／threaded 13／input 17）；')
s = s.replace(oldlabel, newlabel, 1)
ca = '**矩阵口径就地更正**'
assert s.count(ca) == 1
i = s.index(ca)
j = s.index('旧写「其余 74 行仍是 [C#文档]」不精确', i)
s = s[:i] + body + census + s[j:]
CL[15] = s
cout = '\n'.join(CL) + ('\n' if csrc.endswith('\n') else '')
C.write_text(cout, encoding='utf-8')

# --- 8. the signoff generator's 8.1 override -------------------------------------------------------------
G = ROOT / 'docs/macos_signoff.py'
gsrc = G.read_text(encoding='utf-8')


def lit(x):
    return "'" + x.replace('\\', '\\\\').replace("'", "\\'") + "'"


marker = "# P5-333 — matrix 1.8 input:"
assert gsrc.count(marker) == 1
k = gsrc.index(marker)
end = gsrc.index('}.items():', k)
assert "'8.1'" not in gsrc[k:end]
gsrc = gsrc[:end] + "    '8.1': " + lit(ev81) + ',\n' + gsrc[end:]
ast.parse(gsrc)
G.write_text(gsrc, encoding='utf-8')

# --- 9. regenerate and verify ----------------------------------------------------------------------------
r = subprocess.run([sys.executable, 'docs/macos_signoff.py'], cwd=ROOT, text=True,
                   capture_output=True, env={'PYTHONDONTWRITEBYTECODE': '1', 'PATH': '/usr/bin:/bin'})
print('generator rc', r.returncode)
print(r.stdout.strip()[-300:])
print(r.stderr.strip()[-800:])
assert r.returncode == 0
assert r.stdout.strip().endswith("88 {'完整': 74, '部分': 9, '阻塞': 0, '范围外': 5}"), r.stdout[-200:]

print(json.dumps(M, ensure_ascii=False, indent=1, default=str))
print('P5333_DOCS_OK')