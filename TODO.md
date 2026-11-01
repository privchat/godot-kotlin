# Godot Kotlin：交付 TODO

目标：标准 Kotlin/Native 游戏代码，Godot 场景和编辑器集成，Android/iOS 发布，逐项对标 Godot C# 工作流。GDExtension 优先，接口缺口有复现证据时允许窄范围引擎补丁。

更新：2026-11-02。此清单是当前执行入口；历史与 ABI 证据见 docs 中 SPEC_V2 和 M2_SCRIPT_LANGUAGE_ABI。只有实际验收通过才能打勾；单个探针不代表整项生产可用。

## 已建立的基础

- [x] Kotlin/Native 动态库加载、类注册、方法参数与返回值编组。
- [x] ScriptLanguage / Script / ScriptInstance 基础派发。
- [x] 单实例状态、Script 强引用、错误分支。
- [x] 属性元数据、场景保存恢复、方法与信号列表数据通路。
- [x] 受限语法源码生成方法/属性表、多脚本路径注册表、未知路径拒绝。
- [x] 路径新增/改名/删除与同名类冲突探针（bc886f1）。
- [x] Godot 所加载库内的源码断点、调用栈和部分基元值探针；对象字段展开不算完成。

## A. 桌面开发预览（当前主线，按依赖顺序执行）

### A1 启动、退出与测试基线（#32）
- [x] 扩展自动创建、注册并持有唯一资源 loader；普通场景零手写初始化。
- [x] finish/deinitialize 正确移除 loader、归还自身引用，重复清理安全。
- [x] 普通场景同时加载 Player/Enemy，运行并退出；连续 6 次不崩、无对象泄漏。
- [x] 旧的手动 loader 探针隔离运行；记录生产模式与探针模式的区别。
- [x] 回归工具同时检查退出码、结果标记、失败数、超时和非预期错误；不能把 --quit-after 当通过。
- [x] 未释放普通扩展类对象的退出行为另测；不得把正常清理用例外推成任意泄漏均安全。驱动 `scene/leak_probe.gd` + `scripts/leak_store.kt` 用 `GODOT_KOTLIN_LEAK` 一次造一种残留，六种各一个独立进程：控制组 `none`、用户遗留的 `plain`（GDScript 自己的 `Node2D.new()`）与 `kotlin`（`Godot.instantiate2D` 造出）、扩展拥有的 `instance`/`reference`/`closure`（主人不入树不释放 ⇒ `siFree` 永不到来）。实测全部退出码 0、`boundary=0`、无崩溃；**两类残留的分界是可操作的**：`plain`/`kotlin` 的本层尾态与控制组一字不差（绑定看不见用户遗留对象，只有引擎报 `WARNING: 1 ObjectDB instance was leaked at exit` + 一条 `CanvasItem` RID 泄漏），`instance` 一族则 `instances_alive=1 script_refs_held=1 owned_live=1 conn_live=1` 并且额外 `ERROR: 1 resources still in use at exit`（残留实例钉住自己的 `Script`）。安全性的根据是关闭顺序而非清账：`ObjectDB::cleanup` 只报不删（object.cpp:2605-2642）、`ResourceCache::clear` 只清表（resource.cpp:814-827）、`delete_main_loop`（main.cpp:5306）早于 `finish_languages`（:5317）早于本扩展 `deinitialize`（:5343）。**因此撤掉 `KotlinScriptType.unregister()` 里的 `instanceStates.clear()`**：旧注释"The nodes are gone with the scene"前提不成立，清账正好是把真实残留从退出快照里抹掉。逐帧 `Performance.OBJECT_COUNT` 不作判据（第一个 process_frame 无条件 +2）。机制与被推翻的假设见 docs/M2_SCRIPT_LANGUAGE_ABI.md §5decies；`[未验证]` 仍存在一条用户可达路径让带脚本实例的对象在 `deinitialize` 之后才被销毁，编辑器/导出路径、数千次遗忘的累积、Release 与移动端均未测。

### A2 可靠构建、部署和运行（#30 / M2-D/E）
- [x] 单一命令：生成→编译→链接→成功后部署库、脚本和 dSYM。
- [x] 编译失败输出真实 Kotlin 文件与行号；退出非零；已部署版本完整保留。
- [x] 校验部署库与构建库哈希、脚本集合、dSYM UUID。
- [x] 脚本新增/改名/删除清理旧 .kt，保留 .gd/.uid；构建失败不提前部署脚本。
- [x] 一条运行命令；每次使用新 Godot 进程，编辑器占用部署库时须关闭。
- [x] 官方 dev.py 入口在部署前检测库的活动进程并拒绝覆盖；直接调用 Gradle 部署不具备此检查。
- [x] verify-rebuild 实测 pong→pong-after-rebuild→pong，三次独立运行对应不同库并自动恢复源码和部署。

### A3 最小类型安全 API（#31 / M2-A）
- [x] 创建/释放与树操作：Godot.instantiate/instantiate2D 走 ClassDB.instantiate（触发 _initialize/_postinitialize）；addChild/removeChild/free/queueFree、name 读写、path、childCount/parent、position/globalPosition/scale/rotation/visible 实测通过（creation_smoke C-a..C-k，200 次创建/释放后 OBJECT_COUNT 不增）。已验证的 ABI 约束：对象参数须传"持有指针的槽"地址、real_t 标量按 double 跨 ptrcall、Vector2 确为两个 float、ptrcall 必须给满全部声明参数。
- [x] 二次释放与失效句柄：wrapper 不拥有引擎对象，重复 free 抛 "Godot object N is no longer alive"，引擎侧不触碰已释放内存；异常后运行时恢复已实测。
- [x] RefCounted 创建与移交：`Godot.instantiateRef(类, owner)` 在 `ClassDB.instantiate` 的 Variant 还活着时取一条引用，包装器 `owns=true`、引擎计数为 1（refcount_probe R-b）；`Godot.instantiate` 对 RefCounted 类仍返回明确错误并指向 `instantiateRef`，非 Node2D 的 `instantiate2D` 先销毁再报错，不留孤立对象。当前覆盖的是文档化子集，不等于完整 Godot API。
- [x] 按实例 ID 判存活：`Godot.isAlive(id)` 走 `ObjectDB::get_instance`。实测确认 4.8-beta2 的 `VariantUtilityFunctions::is_instance_valid` 对非 OBJECT Variant 直接返回 false，因此 `is_instance_valid(<整数ID>)` 对活对象也答死（同一对象 `VALID_OBJ=true VALID_ID=false`）；驱动一开始就是判据坏了，不是所有权模型坏了。
- [x] Player : Node2D()；override _ready/_process/_enter_tree/_exit_tree。
- [x] position 读写、delta、获取子节点并调用必要方法，用户无需 cinterop。
- [x] getNode/getNode2D 与可空版本：相对命名路径、Unicode、父/自身路径；未知路径与错误类型返回 null，节点释放后不再解析。桌面与 iOS 模拟器均验收。
- [x] Kotlin 类型化脚本互调已实测（asEnemy + kotlin_attack，错类型返回 null）；独立 Vector2→String 编译负例证明静态类型检查生效。
- [x] 真实 Node2D 移动 + UI Start/Pause/Reset 按钮 + 第二脚本示例；场景连接的信号回调已 headless 验证，GUI 外观另验。
- [x] 生成器兼容对象类型的方法边界：`Node`、`Node2D`、`RefCounted` 可作参数与返回值，按声明类型生成 `nodeArg`/`node2DArg`/`refCountedArg`/`returnNode`/`returnNode2D`/`returnRefCounted`，类不符、`null`、已释放对象一律 `INVALID_ARGUMENT`（creation_smoke C-n/C-o 实测 5 次拒绝并计数；refcount_probe R-g 实测双向拒绝：Resource 传入 `Node` 参数、Node2D 传入 `RefCounted` 参数各计 1，`err_invalid_argument=2`）。行格式解析子集仍不是完整 Kotlin 支持，属性通道尚不承载对象类型。
- [x] 对象边界扩展的第一半：`Array`/`Dictionary` 已进边界，且只在四种拼写内（`List<Long>`、`List<String>`、`Map<String, Long>`、`Map<String, String>`）。读用 `variant_get_indexed`（自带 `r_oob`，越界那次引擎仍 placement-construct 一只 NIL，故每次读都要 destroy 复用槽）与 `variant_get_keyed`（键来自 `variant_call(dict,"keys")`，`p_argcount==0` 时引擎不碰 `p_args`）；写沿用 §5bis 的 `variant_construct`+`append`+`variant_set_keyed`，交回引擎用 `variant_duplicate(slot, r_ret, 0)`（Array 是 COW，浅拷贝即够）。驱动 `scene/array_probe.gd` A-a..A-l（800 次跨界）实测四条语义：读是快照（`last_total=60 last_size=3` 在源数组 `clear()` 后不变）、全有或全无（`[1,"two"]` 拒，不截断）、元素只限四个标量、返回值不属于调用方（双向 append 互不影响）。拒绝按计数器归位：`err_invalid_argument=9`、`container_fail=4`；`ARRAY-vs-ARRAY` 被 GDScript 描述成 "expected typed array"，**报错文本不可当判据**。生成器按尖括号深度切参数、查表前归一空白（`Map<String, Long>` 的声明文本自带逗号）。
- [x] 对象边界扩展的第二半：容器元素补齐 DOUBLE 与 BOOL，八种拼写覆盖四个标量。规则不是新发明的转换，而是"元素规则＝同名标量参数规则逐元素套用"：`doubleListArg` 与 `doubleArg` 一样接受 INT 加宽（实测 `[1,2,3]`→`6.0`，`[9007199254740993]`→`9007199254740992.0`，加宽的精度代价是断言下来的而不是回避掉的；方法参数没有 `PROPERTY_HINT_RANGE` 可校验，这是它和属性通道的真实区别），`booleanListArg` 与 `boolArg` 一样只认 BOOL（`[1]`、`["true"]` 都拒，GDScript 的真值判断不作为边界规则），`List<Long>` 收到 FLOAT 仍拒——**加宽是单向的**。`Map<String, Double>`/`Map<String, Boolean>` 用同一条值规则，键仍只认文本。驱动 `scene/array_probe.gd` A-m..A-q 实测：`kotlin_dsum([1.5,2.5])==4.0`、`kotlin_flip([true,false,false])==[false,true,true]`、`kotlin_dhalve({"a":3.0,"b":4.0})=={"a":1.5,"b":2.0}`、`kotlin_negate` 回 `{"a":false,"b":true}`（每个值都是二进制可精确表示的 dyadic 有理数，故断言用 `==` 不用 epsilon）；BOOL 列表复验了快照规则（`count_true` 记下 `last_total=2 last_size=3`，调用方 `clear()` 后不变）；A-q 核对发布元数据：`kotlin_dscale` 参数 ARRAY+FLOAT、返回 ARRAY，`kotlin_flip` 参数 ARRAY，`kotlin_gates` 返回 INT，`kotlin_negate` 返回 DICTIONARY，`kotlin_dhalve` 参数 DICTIONARY。拒绝按计数器逐用例归位：A-m `3/0`、A-n `2/0`、A-o `3/1`（只有整数键 `1: 2.0` 抬 `container_fail`）、A-p `2/0`，A-z 另断言整场总数 `err_invalid_argument=19`、`container_fail=5`（少跑一个用例就会露出来），尾态 `arg_reads=1874`、`boundary=0`、`ARRAY_RESULT failures=0`、退出码 0。**驱动自己踩到的一条**：`rounds` 基线必须取在"成功调用之后、拒绝之前"，取在用例开头就把本用例自己的成功调用算进差值，第一版就是这样假失败了一次。仍**未支持**：容器装对象、`Callable`、`StringName` 声明类型、容器作为 `@Export`。
- [ ] 对象边界继续扩展：`Callable`、`StringName` 返回类型；容器里装引用计数对象的移交语义尚未设计（`List<Node2D>` 在生成器与运行时两处都进不来）。闭包已能用（A5），但 `Callable` 作为**边界类型**仍不存在——GDScript 拿不到扩展造出的那个 `Callable`，无法存进变量、跨帧传递或 `callv()`；`Godot.callConnection(id, value)` 只是同范围内的替代品，不是引擎 `Callable` 的延迟。`List<Double>`/`List<Boolean>` 已补齐（下一条），容器作为 `@Export` 属性、多参数与跨线程信号发射同样尚未支持。

### A4 编辑器与属性（#18 / #21 / M2-B）
- [x] String/Boolean/数值导出属性；受控 INT→FLOAT；精度损失、非有限数及非法类型拒绝。range 仅为 UI 提示。
- [ ] GUI 挂载两个脚本；Inspector 编辑、撤销/重做、恢复默认、存盘重开。
- [x] 普通脚本在编辑器使用原生占位实例，不执行 Kotlin 游戏逻辑；默认值、属性列表、Inspector 行、编辑器 UndoRedo 和存盘重开通过 verify-editor。
- [ ] 显式工具脚本支持（@Tool 与编辑器执行策略）；当前全部 Kotlin 脚本为非工具脚本。
- [ ] Connections 面板连接并真实调用 Kotlin 方法。
- [x] 信号声明和参数来自用户源码，移除 handDeclaredSignals；当前类型化发射仅支持一个 Long 参数。
- [ ] 新建/挂载模板与编辑器构建入口；诊断跳转 Kotlin 文件行号。

### A5 所有权与异常边界（M2-C，预览交付前必过）
- [x] RefCounted 双向引用与解除循环；规定强/弱引用责任。规则已定并实测（refcount_probe R-a..R-h）：**借用为默认**（参数与返回值不延长寿命），要留住必须 `Godot.instantiateRef` 或 `retainFor(owner)`，每条持有引用登记在某个脚本实例名下，实例释放时 `siFree` 统一归还（`owned_dropped_on_free`）；因此"忘记 `release()`"是可查的账目不平，不是永久泄漏。**闭合环无自动救济**（本层无环收集器、无托管 GC），验收从还能到达的一端 `release()` 拆边并证明两个对象都走。账本退出断言实测 `owned[owned_open=4 owned_released=3 owned_dropped_on_free=1 owned_gone=0 owned_live=0]`（`4=3+1`、live=0）。顺带把基类规则做实：`: GodotScript()` 可挂 `Resource`（`instances_alive=1`，也是本绑定第一次让脚本实例跑在引用计数主人上，`ref_inc=4 ref_dec=7`），`: Node2D()` 挂 `Resource` 被 `_instance_create` 拒绝（`base_refused=1 last_create_error=-5`；4.8 的 `Object::set_script` 对 null 答案静默，拒绝只能由语言自己做）。
- [x] 信号闭包捕获、显式断开、宿主先销毁、延迟回调不访问失效句柄。闭包经 `callable_custom_create2` 变成真正的引擎 `Callable`（`Godot.connect/disconnect/isConnected/callConnection`），驱动 `scene/closure_probe.gd` A–Z 四条都实测：B 捕获（`hits=1 total=105`、`conn_created=1 conn_calls=1`、引擎连接列表 1 条）；D 显式断开（`disconnected=true connected=false`、断开后 `emit_signal` 投递给幸存者）；F 宿主先销毁（`host.free()` → `conn_dropped_on_free=1`、引擎列表回到 1 条、绑定在 `siFree` 里先向引擎 `disconnect` 再交还 `Callable`，因为 `_predelete`（object.cpp:150）早于 `~Object` 的连接清理（:2402/:2419））；E 过期句柄与 I 发射体先死都不访问失效句柄（`called=false`、`conn_miss=1`、`conn_dead_owner=0`，且 `NodeAccess.pointerOrNull` 为空时**从不**向已释放对象调方法）。G 用例另把 §5quater 留的"异常穿越信号回调"闭合：抛异常的闭包只留下 `boundary=1 boundary_sites=Callable.kotlin_damaged:1` 与一条引擎调用错误，进程不崩。账本三条不变式实测 `conn[conn_created=6 conn_open=5 conn_disconnected=3 conn_dropped_on_free=2 conn_refused_connect=1 conn_live=0 conn_calls=8 conn_miss=1 conn_dead_owner=0 conn_bad_arg=1 conn_engine_freed=6 conn_bind_fail=0]`。**实现期实测到一条 ABI 硬约束并修掉**：`CallableCustomExtension::call` 的 `GDExtensionCallError` 是未初始化局部量且三个字段无条件拷回（core/extension/gdextension_interface.cpp:166-174），所以 `call_func` 成功路径也必须写 `CALL_OK`——缺那次写回时，一次完全健康的 `emit_signal` 报出 `Method expected 1 argument(s), but called with 1`（栈残留被当成错误读回）。**尚未覆盖**：`Callable` 还不是边界类型（GDScript 拿不到我们造的 `Callable`，无法存变量/跨帧 `callv`），"延迟回调"是从 Kotlin 侧按 id 调；零/多参数信号、非主线程 `emit_signal` 直接落闭包、自定义 `to_string_func`（引擎里显示为 `<CallableCustom>`）都未做。
- [x] 引用环的剩余面：从 WorkerThreadPool 线程归还一条 owner 仍在主线程存活的引用。驱动 `scene/thread_ref.gd` + `scripts/thread_ref_store.kt` 把"谁取/谁还"拆成四种组合并逐一读引擎自己的 `get_reference_count()`：T-b 全程 worker（40 轮 `instantiateRef`+`release`，`Thread.is_main_thread()` 恒 false，末轮 `born=1 owns=true died=1 alive=false`，`owned_open=40 == owned_released=40`、`OBJECT_COUNT` 回窗口基线）；T-c 主线程创建的对象由 worker 取 3 条、主线程还（取后 `1+3`、还后 `1`、`released=3 died_here=0`）；T-d worker 取 2 条**不还**，GDScript 先放掉自己的引用后对象仍活（`kotlin_alive=true`），属主实例在主线程 `siFree` 时收走并恰好此刻死（`owned_dropped_on_free` +2、`owned_live=0`）；T-e 反向（主线程取、worker 还）。尾态 `owned[owned_open=46 owned_released=44 owned_dropped_on_free=2 owned_live=0]`、`ref_take=48 ref_release=48 ref_destroy=41`、`pending_release=0`、`ref_bind_fail=0`、`boundary=0`、`script_refs_held == instances_alive == 1`。踩到两条测量陷阱并写进规则：`Callable.bind(对象)` 自己持有一条引用且寿命跟线程池任务走（第一版因此多算 1，改用驱动成员变量传对象、join 后置 null）；`kotlin_*` 计数是每脚本实例一份、`probe_state()` 是进程级（T-d 的 `leaked=2` 只能在 owner2 上读）。**仍未覆盖**：`[未验证]` 主线程与 worker **并发**改同一属主的账（四个用例都是串行交错）；`[未验证]` 非主线程 `emit_signal` 落闭包；`[未验证]` 双向同时跨线程的引用环；`[假设]` worker 上 `unreference()` 返回 true 即 `object_destroy` 安全，依据是本层只销毁该线程自己创建的资源。R-h 与本场都只证明"每条引用都有主、所以能被收口"，**不等于**"任意残留引用都能安全退出"（与 #32 同一边界）。
- [x] 用户代码的全部异常边界已捕获并实测：入口审计结果是**四个**（方法分发含生命周期覆写、实例创建、`instance_state` 快照，以及 M2-C 闭包通路新增的自定义 `Callable` `call_func`），全部经同一 `userBoundary` 漏斗，属性通道经证明不含用户代码故无需守卫。实测 `scene/fault_probe.gd` 四种武装模式（`GODOT_KOTLIN_FAULT=1/2/3`/未设）：构造器故障 `instance_create_fail=1 last_create_error=-4` 且同进程其他脚本继续分发、快照故障回 `state-error`、方法故障回"无此方法"后同一实例恢复应答；`boundary_sites=` 直方图逐站点归因，未设开关时 `boundary=0`。负例曾出现"绿但空断言"（GDScript 帧被 Invalid call 中断），已修驱动并在 dev.py 加 `FAULT_STATE=` 与尾态 `boundary=` 双重校验。
- [x] 资源后台加载线程的表访问、计数与引用释放安全。实测 4.8-beta2 的 `_load` 确实在 WorkerThreadPool 线程执行（`load_off=10 load_main=0`，`thread_enter=10 thread_exit=10`），4.8 没有 loader 级线程安全开关可以退出；共享表与计数改到一把进程级非递归互斥锁下，双路径并发压力轮次与退出余额（`instances_alive=0 script_refs_held=0 pending_release=0 unbound=0`）通过。
- [x] 重复创建/销毁后引擎对象、StableRef 和待释放队列归零；进程内存稳定。驱动 `scene/stress_probe.gd` + `scripts/stress_store.kt`（同一场进程）：600 轮"节点 `instantiate2D`+`free` / `LabelSettings` `instantiateRef`+`release` / 闭包 `connect`+`callConnection`+`disconnect`"、100 次 `set_script` 换装、200 个孤儿节点、8 条"宿主直接 `free()`"的连接。判据是**每段循环前后的账本增量**加尾态闭合等式，实测 `conn[conn_created=608 conn_open=608 conn_disconnected=600 conn_dropped_on_free=8 conn_refused_connect=0 conn_live=0 conn_calls=600 conn_engine_freed=608]`（`608=600+8`、`created=open+refused`、`engine_freed==created`）、`owned[owned_open=600 owned_released=600 owned_dropped_on_free=0 owned_live=0]`、`ref_take=703 ref_release=703 ref_bind_fail=0 pending_release=0`、`instance_create/instance_free` 换装窗口各 +100 且 `instances_alive` 回基线 2、`script_refs_held==instances_alive`、`boundary=0`；引擎侧 `OBJECT_COUNT` 增量 2、`OBJECT_NODE_COUNT` 增量 0、`kotlin_orphans(200)="orphans=200 stale=0"`、S-e 后发射体连接列表 0 条。`StableRef` 的归零判据落成"每实例一个 `ScriptInstanceData`，`_instance_create` 建 / `siFree` 销"这一对增量，类注册表那个是每类一次、只在 shutdown 销，不进逐轮账本。**内存测法是本条的主要产出**：采样动作留在窗口里时 200 轮与 1000 轮都"涨"约 2.8 MiB（与轮数无关，是 `probe_state()` 每次 `new()` 一个 Script 资源 + `/bin/ps` fork 的流量，不是循环）；干净窗口实测 `STRESS_LOOP_ONLY=400 rounds rss_kib=-272.0 static=0.0`，整场宽松上界 `static=60948 rss_kib=3920`（上界 4 MiB / 8 MiB）。待释放队列只由语言 `_frame` 排空，单帧 `process_frame` 不够（首跑 `pending_release=2` 失败），改成有界 8 帧轮询后仍保留"排不空即失败"。**边界保留**：`[未验证]` 数千轮/跨场景的分配器碎片、Release 构建与移动端内存上界；本层扩展从不遗留对象，因此本条**不等于**"任意残留扩展对象都能安全退出"（见 #32）。

## B. 移动端（A1/A2 后尽早插入，不等待 A 全部完成）

用户已选择先用 iOS 模拟器验证（2026-11-02）。新增 iosSimulatorArm64，先验收模拟器应用启动、双脚本、属性和信号；不把它当成设备、签名与 IPA 分发验收。
- [x] iOS Simulator ARM64 库、匹配导出模板、无签名 Xcode 构建。官方模板的模拟器条目声明 ARM64/x86_64，但归档实际只有 x86_64；从相同 cafc17a 发布提交编译未修改源码的 ARM64 模板（关闭可选 accesskit），不维护引擎代码补丁。
- [x] 安装到 iOS 27.2 iPhone 18 Pro 模拟器，验证双脚本、类型化互调、源码信号发射、属性存盘重读、按钮信号、逐帧移动与复位；应用容器的新 JSON 为 failures=0 / platform=iOS / arm64=true，并保存实际截图。check 模式由 Simulator 结束应用，不把 UIKit 进程常驻视为 SceneTree.quit 失败。
- [x] Android ARM64 库编译、game_library_init 入口与依赖审计通过：ELF aarch64，仅依赖 libandroid/libc/libdl/liblog/libm。Apple Rosetta 已解决 x86_64 NDK clang 的执行问题。
- [ ] APK 集成、真机加载两个脚本、属性/信号与退出。
- [ ] iOS ARM64 .a 已构建且导出 _game_library_init；应用链接和导出模板尚未验收。
- [ ] iPhone 真机验证；签名/设备若需用户操作，列出具体缺项。
- [ ] 两端 Release、包体、启动耗时、崩溃符号化。
- [ ] Release 导出只保留脚本路径/类映射所需的资源标识，不把开发期完整 .kt 源码直接打包；验证去源码后场景加载仍正常。

## C. C# 工作流对标与长期完善
- [ ] C# 参考环境独立测试，记录当前能力与本项目要求两列，不阻塞 A/B。
- [ ] API 生成从最小集合扩大到常用资源、容器、动画、UI 和信号/Callable。
- [ ] 语义分析生成（而非仅行文本匹配）、继承、重载、泛型与默认参数支持范围。
- [ ] 工具脚本、编辑器预览与补全支持。
- [ ] 实际用户源码断点；变量与对象字段查看限制、可行改进及文档。
- [ ] 编辑器保持打开的重编译流程；运行实例换码单独评估，不冒充已支持。
- [ ] 可复现干净构建、版本兼容检查、发布打包和持续集成。
- [ ] 使用文档、已知限制与最小示例；API 与生命周期约定稳定。
- [ ] 每批形成可追溯本地提交；远端地址未提供时不猜测、不推送。

## 执行记录

- 2026-11-02：开始 A1/A2。基线 bc886f1；此时普通场景仍须手动注册 loader。
- 2026-11-02：新增 dev.py、自动 loader、Node2D 最小 API、类型化跨脚本访问器、源码信号、属性转换及可视示例；记录在 logs/development。iOS 设备查询为 No devices found；GUI 无障碍截图调用超时，未据此关闭 GUI 验收项。
- 2026-11-02：最终桌面 check 为 24 个运行/编辑器会话通过；注册表新增/冲突/改名/删除/恢复通过；两个编译失败负例与改码重跑恢复通过。移动端库和入口/依赖检查通过，APK/IPA 与真机仍未验收。
- 2026-11-02：继续完成编辑器占位实例，隔离测试用假继承资源。check 现含第 25 个编辑器语义验收：真实 Inspector 行包含 speed/lives/title/active，UndoRedo 和默认值恢复通过，保存重开保持值，instance_create=0、ready=0。仍未用 GUI 截图验证实际面板外观与鼠标交互。
- 2026-11-02：ios_simulator.py 的原生 ARM64 模拟器应用通过验收并取得截图；无需开发者账号或签名。对应部署目标仅为模拟器，不关闭设备、Release、去源码和分发待办。
- 2026-11-02：A5/#35 引用所有权闭合。新增 `RefCounted` 边界类型、`Godot.instantiateRef`/`retainFor`/`release`、`OwnedRefs` 账本与 `siFree` 归还、按类基线校验（`base_refused`/`last_create_error=-5`）；驱动 `scene/refcount_probe.gd` R-a..R-h 为一个引用计数主人上的脚本实例首次触发 `refcount_incremented/decremented`。桌面 check 增至 32 个会话全绿，iOS 模拟器 check 与三个非 macOS 编译目标同时通过。实测发现 4.8-beta2 的 `is_instance_valid(整数ID)` 恒为 false，改用 `Godot.isAlive(id)`（`ObjectDB::get_instance`）；机制记录在 docs/M2_SCRIPT_LANGUAGE_ABI.md §5quinquies。
- 2026-11-02：A5/#36 信号闭包安全闭合。新增 `CallableBridge`（`callable_custom_create2` + id 作 `callable_userdata`，从不解引用）、`Godot.connect/disconnect/isConnected/callConnection`、`siFree` 的连接回收与 `conn[…]` 账本；驱动 `scene/closure_probe.gd` A–I/Z 覆盖捕获、两条显式断开、过期句柄、宿主先销毁、发射体先销毁、arity 故障、抛异常闭包与不存在的信号。桌面 check 增至 33 个会话全绿（`CLOSURE_RESULT failures=0`，退出码 0）。实测并修掉一条未写在头文件里的 ABI 硬约束：`CallableCustomExtension::call` 的 `GDExtensionCallError` 是未初始化局部量、三字段无条件拷回（core/extension/gdextension_interface.cpp:166-174），`call_func` 成功路径也必须显式写 `CALL_OK`，否则健康的 `emit_signal` 报 `Method expected 1 argument(s), but called with 1`。机制与边界记录在 docs/M2_SCRIPT_LANGUAGE_ABI.md §5sexies；§5quater 的"异常穿越信号回调"缺口随之闭合。`Callable` 作为边界类型仍不存在（A3），GUI 外观与连接面板仍属 #18。
- 2026-11-02：A5/#37 重复创建/销毁的账本与内存上界闭合。新增压力驱动 `scene/stress_probe.gd` + `scripts/stress_store.kt`（600 轮节点/引用/闭包造拆、100 次 `set_script` 换装、200 个孤儿节点、8 条随宿主释放的连接），判据为每段循环的账本**增量**加尾态闭合等式：`conn_created=608 == conn_engine_freed=608`、`conn_open=608 == 600 disconnected + 8 dropped_on_free`、`conn_live=0`、`owned_open=600 == owned_released=600`、`owned_live=0`、`pending_release=0`、`ref_bind_fail=0`、`script_refs_held == instances_alive == 2`、`boundary=0`，引擎 `OBJECT_COUNT` 增量 2、`OBJECT_NODE_COUNT` 增量 0。方法产出是一条测量规矩：把 `probe_state()` 与 `/bin/ps` 采样留在测量窗口里，200 轮和 1000 轮都显示约 2.8 MiB 增长（与轮数无关＝驱动流量）；干净窗口实测 400 轮 `rss_kib=-272.0 static=0.0`，整场上界另有宽松断言。待释放队列由语言 `_frame` 排空，单帧等待不够，改有界 8 帧轮询。桌面 `dev.py check` 增至 34 个会话全绿（部署哈希 `6d73f20209fb80b9`）。**#32 的边界句仍然成立**：本层扩展不遗留对象，故本条不证明"任意残留扩展对象都能安全退出"。
- 2026-11-02：A5/#38 一条引用跨过线程。新增 `scene/thread_ref.gd` + `scripts/thread_ref_store.kt`，用 `WorkerThreadPool` 把"谁取/谁还"拆成四种组合（全程 worker、worker 取主线程还、worker 取不还交给 `siFree`、主线程取 worker 还），每种都同时读引擎自己的 `get_reference_count()` 与经脚本转发的 `Godot.isAlive`；尾态 `owned_open=46 == owned_released=44 + owned_dropped_on_free=2`、`owned_live=0`、`ref_take=48 ref_release=48 ref_destroy=41`、`pending_release=0`、`boundary=0`。实测到两条测量陷阱并写成规则：`Callable.bind(对象)` 自身持有一条引用且寿命跟线程池任务走（首版因此多算 1，改为驱动成员变量传对象）；`kotlin_*` 是实例级计数、`probe_state()` 是进程级账本，混断言会假失败。并发取还、跨线程 `emit_signal` 落闭包、双向同时跨线程的环仍为 `[未验证]`。**A5/M2-C 至此全部勾选**；桌面 `dev.py check` 增至 35 个会话全绿（部署哈希 `a828c9e361224f44`）。
- 2026-11-02：A3/#39 数组与 Dictionary 进入方法边界（四种标量元素拼写）。新增 `KotlinScriptMethods` 的 `arrayElements`/`dictionaryPairs` 读、`longListArg`/`stringListArg`/`longMapArg`/`stringMapArg` 全有或全无解析与 `returnLongList`/`returnStringList`/`returnLongMap`/`returnStringMap` 写回（`variant_duplicate` 浅拷贝交回，失败写 NIL 并计 `container_fail`）；生成器 `engineTypes` 加这四种签名、参数按尖括号深度切分、类型查表前归一空白，并去掉对含 `<` 声明的一律拒绝。新增脚本 `array_store.kt` 与驱动 `scene/array_probe.gd` A-a..A-z（800 次跨界），实测 `ARRAY_RESULT failures=0`、退出码 0、9 条预期 `Invalid type` 错误：`err_invalid_argument=9`、`container_fail=4`、`arg_reads=1838`、`boundary=0`、`pending_release=0`、`ref_bind_fail=0`、`instances_alive=0`、`created=6 freed=6`、`ARRAY_LOOP_ONLY=800 crossings rss_kib=-5184.0`、快照 `last_total=60 last_size=3`、五参数 `ARRAY_MIXED=name=hero items=3 total=6 words=2 letters=5 scores=2 score=42 flag=true`。三条新规矩进文档：报错文本由引擎措辞决定、不可当判据；逗号在 `Map<String, Long>` 声明里是合法的，切参数必须看深度；拒绝会中断 GDScript 当前帧但进程仍退出 0，所以 `expected=` 标记是硬要求。桌面 `dev.py check` 现 36 个会话全绿，iOS 模拟器 check 与三个非 macOS 编译目标同时通过（部署哈希 `1f11c3e3dfcb7f03`）。机制与未支持面记录在 docs/M2_SCRIPT_LANGUAGE_ABI.md §5novies。
- 2026-11-02：A1/#32 残留对象退出实测（**#32 的最后一格，也是 GPT 那条边界句的第一次正面测量**）。新增 `scripts/leak_store.kt` + `scene/leak_probe.gd`，`GODOT_KOTLIN_LEAK` 选一种残留、每种一个独立进程；`dev.py` 加 `LEAK_RESIDUE`（每种 case 必须报出精确的 ObjectDB 条数 / resources 条数 / RID 条数，`none` 必须一条都没有）与 `residue=` 通道，`_FAIL` 里"leaked at exit"这条硬规则只对残留会话放开，`Leaked instance` 明细仍一律失败。实测六种全部退出码 0、`boundary=0`、`unregister_script_language returned 0`：用户遗留（`plain`/`kotlin`）在本层账本里与控制组一字不差、只有引擎报 1 instance + 1 CanvasItem RID；扩展拥有（`instance`/`reference`/`closure`）报 `instances_alive=1 script_refs_held=1 instance_free=0 created=5 freed=4`、`owned_live=1`、`conn_live=1 conn_engine_freed=0` 且引擎额外报 `ERROR: 1 resources still in use at exit`。**一处被实测推翻的实现**：`KotlinScriptType.unregister()` 原先 `instanceStates.clear()`，注释假定"节点随场景一起消失"——不入树的节点不会消失，于是清账把真实残留从退出快照里抹掉，正是"测试驱动的严格清理掩盖产品退出问题"；已撤掉，改为让快照显示残留，安全性由关闭顺序（`delete_main_loop` :5306 → `finish_languages` :5317 → `deinitialize` :5343；`ObjectDB::cleanup` 与 `ResourceCache::clear` 只报不删）与 `StableRef` 的 pin 保证。另一条判据教训：`Performance.OBJECT_COUNT` 第一个 process_frame 无条件 +2（1530→1532，其后六帧不动），不能用来数残留对象。桌面 `dev.py check` 现 **42 个会话**全绿（部署哈希 `bfc27d35f8dfe3e9`）。机制与被推翻的假设记录在 docs/M2_SCRIPT_LANGUAGE_ABI.md §5decies。
- 2026-11-02：A3 容器元素补齐 DOUBLE 与 BOOL（四种拼写 → 八种，四个标量各就各位）。`engineTypes` 加 `List<Double>`/`List<Boolean>`/`Map<String, Double>`/`Map<String, Boolean>` 四条，新增 `doubleListArg`/`booleanListArg`/`doubleMapArg`/`booleanMapArg` 与四个写回器；**读侧一行没动**——`scalarValue` 早就认得 `CValue.Decimal`/`CValue.Flag`，缺的只是拼写表和严格 cast。规则定成"元素规则＝同名标量参数规则逐元素套用"（`doubleArg` 吃 INT 加宽、`boolArg` 只认 BOOL、`longArg` 不吃 FLOAT），而不是给容器另立一条只在数组上成立的转换规矩：`List<Double>` 吃 `[1,2,3]`→`6.0`，`[9007199254740993]`→`9007199254740992.0`（加宽丢位实测断言，方法参数没有 range 提示可校验），`List<Boolean>` 拒 `[1]` 与 `["true"]`，`List<Long>` 拒 `[1.5]`（加宽单向）。驱动 `scene/array_probe.gd` 新增 A-m..A-q（含 BOOL 列表的快照复验、五种新元数据发布核对），逐用例拒绝增量 A-m `3/0`、A-n `2/0`、A-o `3/1`（整数键 `1: 2.0` 抬 `container_fail`）、A-p `2/0`，A-z 首次断言整场总数 `err_invalid_argument=19`、`container_fail=5`——**用例少跑即露**，这是把总数也钉住的理由。驱动自己踩的坑写进规则：`rounds` 基线必须取在"成功调用之后、拒绝之前"，取在 case 开头会把本 case 的成功调用算进差值，第一版就因此假失败一次。桌面 `dev.py check` **42 个会话**全绿、iOS 模拟器 check 与三个非 macOS 编译目标同时通过（部署哈希 `c09b115cf41107e0`）。文档：docs/M2_SCRIPT_LANGUAGE_ABI.md 新增 §5undecies。仍未支持：容器装对象、`Callable`、`StringName` 声明类型、容器作为 `@Export`。
