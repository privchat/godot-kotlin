import ast, collections, hashlib, json, pathlib, re, subprocess, sys

ROOT = pathlib.Path('/Users/brian/projects/MMORPG/godot-kotlin')
A = ROOT / 'logs/qoder-parity'
M = {}


def measure(name, key):
    t = (A / name).read_text(encoding='utf-8')
    m = re.findall(r'^' + key + r'=(-?\d+)$', t, re.M)
    assert m, (name, key, 'no RC trailer — the gate has not been run yet')
    M[key] = int(m[-1])
    assert M[key] == 0, (name, M[key])
    return t


def sha(b):
    return hashlib.sha256(b).hexdigest()


# --- 1. the three gates ----------------------------------------------------------------------------------
ck = measure('p5334-check.log', 'CHECK_RC')
uk = measure('p5334-uids.log', 'UIDS_RC')
cv = measure('p5334-coverage.log', 'COVERAGE_RC')

# --- 2. check: passed count, distinct names, per-name reconciliation, line diff ---------------------------
def passed(t):
    return [l for l in t.splitlines() if ': passed' in l]


prev_ck = (A / 'p5333-check.log').read_text(encoding='utf-8')
p334, p333 = passed(ck), passed(prev_ck)
n334 = [l.split(':')[0] for l in p334]
n333 = [l.split(':')[0] for l in p333]
c334, c333 = collections.Counter(n334), collections.Counter(n333)
added = sorted((c334 - c333).elements())
lost = sorted((c333 - c334).elements())
cross = len(re.findall(r': passed', ck))
L334, L333 = ck.splitlines(), prev_ck.splitlines()
DEPLOY = 'Build and deployment verified: '
UIDS = 'verify-scene-uids: '
rem = list((collections.Counter(L333) - collections.Counter(L334)).elements())
addl = list((collections.Counter(L334) - collections.Counter(L333)).elements())
assert added == ['animation-probe'] and lost == [], (added, lost)
assert cross == len(p334)
rem_other = [x for x in rem if not x.startswith(DEPLOY)]
add_other = [x for x in addl if not x.startswith(DEPLOY)]
assert len(rem_other) == 1 and rem_other[0].startswith(UIDS), rem_other
assert len(add_other) == 2 and 'animation-probe: passed' in add_other, add_other
u_old = rem_other[0]
u_new = [x for x in add_other if x != 'animation-probe: passed'][0]
mo = re.match(r'verify-scene-uids: (\d+) committed scenes', u_old)
mn = re.match(r'verify-scene-uids: (\d+) committed scenes', u_new)
assert mo and mn, (u_old, u_new)
assert u_old.replace(mo.group(1), '<n>', 1) == u_new.replace(mn.group(1), '<n>', 1)
M['uids_check_old'], M['uids_check_new'] = int(mo.group(1)), int(mn.group(1))
assert (M['uids_check_old'], M['uids_check_new']) == (103, 104), (M['uids_check_old'], M['uids_check_new'])
NEW = 'animation-probe: passed'
assert L334.count(NEW) == 1
M['insert_at'] = L334.index(NEW) + 1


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


a2 = [l for l in L334 if l != NEW]
assert len(a2) == len(L333), (len(a2), len(L333))
assert norm(a2) == norm(L333), 'the check log changed beyond the new probe, digests and scene count'
M['passed'] = len(p334)
M['distinct'] = len(c334)
M['passed_prev'] = len(p333)
M['distinct_prev'] = len(c333)
assert (M['passed'], M['distinct']) == (104, 101), (M['passed'], M['distinct'])
assert (M['passed_prev'], M['distinct_prev']) == (103, 100), (M['passed_prev'], M['distinct_prev'])
M['annotated'] = len([l for l in p334 if not l.endswith(': passed')])
M['check_lines'] = len(L334)
M['check_lines_prev'] = len(L333)
assert (M['check_lines'], M['check_lines_prev']) == (178, 177), (M['check_lines'], M['check_lines_prev'])
M['norm_identical'] = len(a2)
M['rem_total'] = len(rem)
M['add_total'] = len(addl)
M['deploy_rem'] = len(rem) - len(rem_other)
M['deploy_add'] = len(addl) - len(add_other)
digests = re.findall(r'^' + DEPLOY + r'([0-9a-f]+)$', ck, re.M)
M['digest_counter'] = dict(collections.Counter(digests))
assert len(digests) == 21, len(digests)
assert M['digest_counter'].get('f91306ca71eabe7d') == 18, M['digest_counter']
M['digest'] = digests[0]
assert M['digest'] == 'f91306ca71eabe7d', M['digest']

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
assert uids.count('uid://anim5334') == 1
assert nodeids.count(1755334321) == 1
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
arc = A / 'p5334-coverage-after.json'
if arc.exists():
    assert arc.read_bytes() == raw, 'archive exists with different bytes'
else:
    arc.write_bytes(raw)
prev = (A / 'p5333-coverage-after.json').read_bytes()
M['report_bytes'] = len(raw)
M['report_sha'] = sha(raw)[:16]
M['report_same_as_p5333'] = raw == prev
rep = json.loads(raw)
M['hand_written'] = rep['handWrittenHashesChecked']
M['totals'] = rep['totals']
assert M['totals'] == {'classes': 1058, 'membersListed': 21107, 'methodsTotal': 16837,
                       'methodsGenerated': 15700, 'methodsCoveredByProperty': 0, 'methodsSkipped': 1137,
                       'propertiesTotal': 4270, 'propertiesGenerated': 4264, 'propertiesSkipped': 6}, M['totals']
assert rep['manifest']['generated'].startswith(M['manifest'])

# --- 5. the measured sentences ---------------------------------------------------------------------------
reg = (
    '整份回归 `dev.py check --headless` **CHECK_RC=0**／**%d** passed（%d 个不同名，与 P5-333 的 %d／%d '
    '逐项名单对账 added=[animation-probe]／lost=[]，另以 `: passed` 出现次数交叉核对同得 %d；'
    '%d 条标记带尾注、不以 `: passed` 结尾，P5-333 已就地更正的计数口径沿用）、'
    '本轮 %d 行／上轮 %d 行，内容多重集差集 removed %d／added %d＝**%d 条部署摘要**〔Build and deployment verified，'
    '其中 `f91306ca71eabe7d` ×%d〕＋1 条 `verify-scene-uids` 计数行（%d→%d，check 日志自己也跑该门禁）'
    '＋唯一一条新增 `animation-probe: passed`（插在第 %d 行）；**双路核对**：去掉这一条新增行后两份各 %d 行，'
    '把部署摘要与场景计数归一化后 **%d 行按位逐字节相同**，即除新探针/摘要/场景数外零改动）、'
    '`verify-scene-uids` **UIDS_RC=0**／**%d** 个已提交场景（独立枚举复核 %d 个互异 uid、0 重复，'
    '%d 条 node 行全带 unique_id 且 %d 个互异，`uid://anim5334` 与 `unique_id=1755334321` 各唯一；'
    'check 日志内同一行也报 %d，两份日志同值；部署摘要 %s，与绿跑构建同值）、'
    '`dev.py verify-coverage` **COVERAGE_RC=0**／'
    '**%d** 条负例全部 caught（6 族 47＋报告完整性 5，双路核对 6+7+8+7+8+11+5=52）、'
    'API_STATS `%s`、`handWrittenHashesChecked` **%d**、totals 逐字未动（21107 成员／1058 类）、'
    'manifest `%s`；`api-coverage.json` **%d B（`%s…`）**，与归档 `p5333-coverage-after.json` %s'
) % (M['passed'], M['distinct'], M['passed_prev'], M['distinct_prev'], M['passed'],
     M['annotated'], M['check_lines'], M['check_lines_prev'],
     M['rem_total'], M['add_total'], M['deploy_rem'], M['digest_counter']['f91306ca71eabe7d'],
     M['uids_check_old'], M['uids_check_new'], M['insert_at'],
     M['norm_identical'], M['norm_identical'],
     M['scenes'], M['uids_unique'], M['node_lines'], M['node_ids_unique'],
     M['uids_check_new'], M['digest'], M['caught'], M['api_stats'], M['hand_written'],
     M['manifest'], M['report_bytes'], M['report_sha'],
     '逐字节相同（本轮未动生成器）' if M['report_same_as_p5333'] else '不同（须逐字段对账）')
assert M['report_same_as_p5333'], 'the coverage report moved without a generator change — investigate'

core = (
    'P5-334：矩阵 **1.5 动画**的 C# 基线列由原文「全 ClassDB 面」的文档推断升为 **[C#实测]**——'
    '第二十六共享驱动 `animation_probe`（`animation_store.kt` 的 `class AnimationStore : Node()`／'
    '`AnimationStore.cs` 同名同格，宿主场景 `animation_probe.tscn`），16 个同名同序入口＝16 个判据格，'
    '在锁定的官方 4.8-beta2 .NET 编辑器（`4.8.beta2.mono.official.cafc17a19`）实跑，'
    '**16 行共享格逐字相同**（ANIM_BEGIN／RESOURCE／PLAYER／LIBRARY／INTERPOLATE／METHOD／TREE／'
    'STATE_MACHINE／BLEND／SPRITE／ADVANCE／ENUM／WIDTH／VIRTUAL／COMPAT／RESULT）、'
    'C#-only 0／Kotlin-only 0、两侧 exit 0、`ANIM_RESULT failures=0`，零语言差异驱动由 13 增到 **14** 个。'
    '**分母重算**：动画族 33 类＝`Animation`/`AnimationLibrary`/`AnimationMixer`（`AnimationPlayer`/`AnimationTree`）/'
    '`AnimationNode` 及 20 个后代＋`SpriteFrames`＋`AnimatedSprite2D/3D`，'
    '**580 个成员（476 方法＋104 属性）／570 已生成／10 跳过**，逐类 P5334_DENOM 33 行与 '
    'P5334_TOTALS／P5334_EMIT_TOTALS 双路同得 570（Kotlin 发射 funs=466＋props=104；'
    'Tween 族 41 方法全生成但不计入本行分母）。**点名缺口**：10 条跳过成员全是创作虚方法'
    '（`AnimationNode` 8 条＋`AnimationMixer._post_process_key_value`＋`AnimationNodeExtension._process_animation_node`），'
    'C# 生成 `public virtual`＋`return default` 存根（`bindings_generator.cpp:3080-3113`）而 Kotlin 不生成（`kotlin=None`），'
    '但两侧都不可调用：GDVIRTUAL_BIND（`object.h:142`）只进 `ClassDB::add_virtual_method`（`class_db.cpp:1667-1696`）'
    '不进 MethodBind 表，`has_method`（`object.cpp:738-758`）与 `callp` 都答不上；`ANIM_VIRTUAL` 实测的是'
    '两侧一致的注册谓词，声明缺口如实保留。6 处 `typedarray::StringName` 元素擦除（C# `Array<StringName>`／'
    'Kotlin `List<Any?>`——P5-332 (b) 既有缺口在本行的见证）；4 处 packed C# `string[]`/`float[]`、'
    'Kotlin `List<String>`/`List<Double>`；meta 定宽两语言槽位 320 个里 241 个宽度不同'
    '（`ANIM_WIDTH` 行为化实测 8 槽）；27 个可达枚举 147 常量拼写不同（`ANIM_ENUM` 只印引擎整数）；'
    '41 条 compat 哈希给 C# 15 条额外重载＋4 对同 arity 类型对（`ANIM_COMPAT` 两侧显式调当前签名）。'
    '`Animation.method_track_get_params` 的类型化 mono icall 在 4.8-beta2 mono 下 SIGSEGV，'
    '两侧改走 GDScript 证明过的 Variant `Call` 通道（`AnimationStore.cs:491`）。'
    '**双侧负对照**：把 RESOURCE 格写值 `(15,30)`→`(15,31)`、比较字面不动（C# 源、Kotlin 源、部署镜像三处同改），'
    '两侧 build exit 0／0 错误（Kotlin 部署摘要 `f91306ca71eabe7d`→`47b87a69c73dcf26`，证明改动进了产物）、'
    '引擎照常启动打印 BEGIN、**恰好一条 `ANIM_FAIL the Animation resource surface differs from the engine\'s own`** '
    '仅 got 段 `keyval=false`（want 段仍 `keyval=true`）、`ANIM_RESULT failures=1`、进程 exit 1 无崩溃、'
    '零引擎 ERROR、九键账本全 0 且与绿跑相等、16 行全印、**两侧 FAIL 文本逐字节相同**、'
    '引擎视图的 RESOURCE 行与绿跑逐字节相同（变异只浮出在 FAIL 的 got 段，未进引擎状态）；'
    '还原后 Kotlin 源与镜像逐字节回到归档原件、摘要回 `f91306ca71eabe7d`、'
    '引擎日志去退出标记后与绿逐行相同、C# 程序集 sha 复原，**152 项具名检查全 ok**（`NEG_RC=0`）。'
    '**覆盖面如实限定**：`ANIMATION_CALLBACK_MODE_METHOD_DEFERRED` 只做属性往返（同步格内递延投递要帧边界）；'
    '范围外点名：音频轨道（headless 无音频驱动）、真机播放时序（判据用 `advance()`）、移动骨架 root motion、'
    '`AnimationNodeExtension` 创作（Kotlin 拒绝虚方法覆盖）、movie-maker 模式、Tween 族自有成员。'
)
census_todo = (
    '**矩阵口径**：能力行基线列已升 [C#实测] 的 **17 行**、余 **65 个能力行**；'
    '按 8.1 证据列口径合计 **18 行**、余 **70 行**。'
)
ev15 = (
    'P5-334 把 **1.5 动画**的 C# 基线列由原文「全 ClassDB 面」的文档推断升为 **[C#实测]**：'
    '第二十六共享驱动 `animation_probe`（`animation_store.kt`／`AnimationStore.cs` 同名同格，'
    '宿主场景 `animation_probe.tscn`，16 个入口），锁定的官方 4.8-beta2 .NET 编辑器实跑，'
    '**16 行共享格逐字相同**（ANIM_BEGIN／RESOURCE／PLAYER／LIBRARY／INTERPOLATE／METHOD／TREE／'
    'STATE_MACHINE／BLEND／SPRITE／ADVANCE／ENUM／WIDTH／VIRTUAL／COMPAT／RESULT），'
    'C#-only 0／Kotlin-only 0、两侧 exit 0、`ANIM_RESULT failures=0`，零语言差异驱动 13→**14**；'
    '分母＝动画族 33 类／**580 成员（476 方法＋104 属性）／570 已生成／10 跳过**（全是创作虚方法，'
    '两侧都不可调用，声明缺口点名保留）；6 处 `typedarray::StringName` 擦除、4 处 packed 元素类型差、'
    '241/320 标量槽宽异、147 常量 27 枚举拼写异（只比引擎整数）、41 compat→15 额外重载＋4 同 arity 对；'
    '`method_track_get_params` 类型化 icall SIGSEGV 改走 Variant `Call` 通道；'
    '范围外点名：音频轨道、真机播放时序、root motion、`AnimationNodeExtension` 创作、movie-maker、Tween 族。'
    '**双侧负对照**：RESOURCE 写值 `(15,30)`→`(15,31)` 比较字面不动，两侧 build exit 0、'
    '恰 1 条 `ANIM_FAIL` 仅 `keyval=false`（got）对 `keyval=true`（want）、`failures=1`、exit 1 无崩溃、'
    'FAIL 行双语言逐字节相同、引擎视图 RESOURCE 行与绿逐字节相同；恢复后摘要回 `f91306ca71eabe7d`、'
    '引擎日志去退出标记后与绿逐行相同、C# 程序集 sha 复原；**152 项具名检查全 ok**（NEG_RC=0）。'
    '证据 logs/qoder-parity/p5334-*'
)
ev81 = (
    'P5-334 真实 C# 实测对照由二十五驱动扩到 **二十六驱动**（新增 `animation_probe`，矩阵 **1.5 动画**的 '
    'C# 基线列由原文「全 ClassDB 面」的文档推断升 **[C#实测]**）：**二十六驱动共 263 行**共享格逐字相同'
    '（247＋animation 16＝263，逐驱动 8+7+10+6+4+7+6+7+10+7+11+9+15+12+11+12+11+10+7+8+11+14+14+13+17+16 '
    '双路核对同得 263；39 个 C# 脚本类＋KFormat.cs 共 40 个 .cs、driver_copies 27 条），'
    'C# 程序集 749e0a9cac7af010…、dotnet build -c Debug exit 0／0 错误／**24 个 CS0618 警告站点**'
    '（MSBuild 汇总「24 Warning(s)」而 harness 按 `: warning ` **行**计数为 48，48＝24 站点×2 次出现，'
    '沿用 P5-333 的口径对账；24 站点＝`InputStore.cs:232`/`:239` 两处 P5-333 既有站点＋`AnimationStore.cs` '
    '**22 处**〔19 行：409/410/419/420/506/514/656/679/790/792/798/945-954，全部是 ENUM／WIDTH／COMPAT／'
    'SPRITE 格**故意**双拼写触达的 compat 被弃 API——`AnimationPlayer`/`AnimationTree` 的旧 `AnimationProcessCallback`/'
    '`AnimationMethodCallMode` 枚举、`GetProcessCallback`/`GetMethodCallMode`、`AnimationNodeBlendSpace1D.Sync`、'
    '`SpriteFrames.Set/GetAnimationLoop`、`Image.Create`〕），NuGet 只从编辑器自带 nupkgs 还原，'
    '--import 首跑 exit −6（已知 ANGLE 崩溃）后重试 exit 0；零语言差异的驱动由 13 增到 **14** 个'
    '（animation 的 C#-only 0／Kotlin-only 0）。**animation 的分母与缺口**：动画族 33 类／'
    '**580 成员（476 方法＋104 属性）／570 已生成／10 跳过**，10 条全是创作虚方法且两侧都不可调用'
    '（GDVIRTUAL_BIND 只进 ClassDB::add_virtual_method 不进 MethodBind 表；C# 生成 `public virtual` 存根、'
    'Kotlin 不生成，`ANIM_VIRTUAL` 只比两侧一致的注册谓词，声明缺口点名保留）；6 处 `typedarray::StringName` '
    '元素擦除是 P5-332 (b) 既有缺口在本行的见证；241/320 标量槽宽不同、147 常量 27 枚举拼写不同由引擎整数格吸收；'
    '41 compat 哈希→C# 15 额外重载＋4 同 arity 对；`method_track_get_params` 类型化 icall SIGSEGV 改走 '
    'Variant `Call` 通道（`AnimationStore.cs:491`）。**双侧负对照**：RESOURCE 写值 `(15,30)`→`(15,31)`、'
    '比较字面不动，两侧 build exit 0／0 错误（Kotlin 摘要 `f91306ca71eabe7d`→`47b87a69c73dcf26`）、'
    '引擎照常启动、恰 1 条 `ANIM_FAIL` 仅 got 段 `keyval=false` 对 want 段 `keyval=true`、failures=1、'
    'exit 1、16 行全印、零崩溃零引擎 ERROR、九键账本全 0 且与绿跑相等、两侧 FAIL 文本逐字节相同、'
    '引擎视图 RESOURCE 行与绿逐字节相同；还原后 Kotlin 摘要回 `f91306ca71eabe7d`、引擎日志去退出标记后'
    '与绿逐行相同、C# 程序集 sha 复原，**152 项具名检查全 ok**（p5334-negative.json，NEG_RC=0）。' + reg + '。'
    '**矩阵口径**：能力行基线列已升 [C#实测] 的 **17 行**（1.3／1.4／1.5／1.8／1.9／1.10／1.12／1.14／'
    '2.8／2.9／2.11／2.14／6.1／6.2／6.3／6.5／6.11）、余 **65 个能力行**；8.1 记号落在其证据列，'
    '按该列口径合计 **18 行**、余 **70 行**（index-3 口径 17→18，另有 6 行〔1.13／2.5／2.6／3.2／3.3／3.5〕'
    '记号落在别处，畸形行集合与 HEAD 逐字相同）。**覆盖面如实限定**：`ANIMATION_CALLBACK_MODE_METHOD_DEFERRED` '
    '只做属性往返；范围外点名：音频轨道、真机播放时序、移动骨架 root motion、`AnimationNodeExtension` 创作、'
    'movie-maker、Tween 族成员；`typedarray::StringName` 元素擦除 6 处是 P5-332 (b) 的剩余缺口、本轮未补。'
    '证据 logs/qoder-parity/p5334-*'
)

# --- 6. TODO.md L34 --------------------------------------------------------------------------------------
T = ROOT / 'TODO.md'
tsrc = T.read_text(encoding='utf-8')
TL = tsrc.splitlines()
assert len(TL) == 44, len(TL)
anchor = '。"追平 C#"的判据不能停在文档推断'
assert TL[33].count(anchor) == 1
prev_census = ('**矩阵口径**：能力行基线列已升 [C#实测] 的 **16 行**、余 **66 个能力行**；'
               '按 8.1 证据列口径合计 **17 行**、余 **71 行**。')
old = prev_census + anchor
assert TL[33].count(old) == 1
body = core + reg + '。' + census_todo
body_nc = core + reg + '。'
TL[33] = TL[33].replace(old, prev_census + body + anchor, 1)
tout = '\n'.join(TL) + ('\n' if tsrc.endswith('\n') else '')
assert tout != tsrc
T.write_text(tout, encoding='utf-8')

# --- 7. COMPLETED_CAPABILITIES.md L16 --------------------------------------------------------------------
C = ROOT / 'docs/COMPLETED_CAPABILITIES.md'
csrc = C.read_text(encoding='utf-8')
CL = csrc.splitlines()
assert len(CL) == 842, len(CL)
s = CL[15]
assert s.count('P5-334') == 0, 'COMPLETED row already carries a P5-334 sentence'
ca = '**矩阵口径就地更正**'
assert s.count(ca) == 1
i = s.index(ca)
s = s[:i] + body_nc + s[i:]
CL[15] = s
cout = '\n'.join(CL) + ('\n' if csrc.endswith('\n') else '')
C.write_text(cout, encoding='utf-8')

# --- 8. the signoff generator's overrides ----------------------------------------------------------------
G = ROOT / 'docs/macos_signoff.py'
gsrc = G.read_text(encoding='utf-8')


def lit(x):
    return "'" + x.replace('\\', '\\\\').replace("'", "\\'") + "'"


marker = "# P5-334 — matrix 1.5 animation:"
assert gsrc.count(marker) == 0, 'the P5-334 override block already exists'
block = (
    marker + ' the C# baseline column moves from document inference to a measured shared driver;\n'
    '# 8.1 records the twenty-sixth driver and the refreshed census.\n'
    'for row, evidence in {\n'
    "    '1.5': " + lit(ev15) + ',\n'
    "    '8.1': " + lit(ev81) + ',\n'
    '}.items():\n'
    '    status, previous, gap = rows[row]\n'
    "    rows[row] = status, f'{previous}。{evidence}', gap\n"
)
anchor2 = "titles={}"
assert gsrc.count(anchor2) == 1
gsrc = gsrc.replace(anchor2, block + anchor2, 1)
ast.parse(gsrc)
G.write_text(gsrc, encoding='utf-8')

# --- 9. regenerate and verify ----------------------------------------------------------------------------
r = subprocess.run([sys.executable, 'docs/macos_signoff.py'], cwd=ROOT, text=True,
                   capture_output=True, env={'PYTHONDONTWRITEBYTECODE': '1', 'PATH': '/usr/bin:/bin'})
print('generator rc', r.returncode)
print(r.stdout.strip()[-300:])
print(r.stderr.strip()[-800:])
assert r.returncode == 0
assert "88 {'完整': 74, '部分': 9, '阻塞': 0, '范围外': 5}" in r.stdout, r.stdout[-200:]

print(json.dumps(M, ensure_ascii=False, indent=1, default=str))
