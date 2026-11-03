# Qoder 持续执行状态（godot-kotlin ↔ C# 对等）

任务书：`docs/QODER_CSH_PARITY_EXECUTION.md`。完成判据：`docs/CSHARP_PARITY_MATRIX.md`。
本文件是上下文压缩后的续接入口：先读它，再读矩阵与 `TODO.md`，然后继续当前批次，不要重新计划或询问下一步。

## 基线核对（2026-11-03）

- 交接基线 `a1dfe4a`，工作树含被取消会话留下的 StringName/边界未提交改动 ⇒ 本会话按任务书**保留并完成**，未清空、未重复实现。
- 该批遗留两处编译断裂已修：`SignalArgs.object(i)` 撞 Kotlin 硬关键字 ⇒ 改名 `engineObject(i)`（含 `boundary_store.kt` 调用点），并补 `import godot.binding.unwrapGodotObject`。
- 实测 `python3 dev.py check`：**48 场全绿**，部署哈希 `eabd11ccdd7eb0a8`（新增第 48 场 `boundary_probe`）。iOS `python3 ios_simulator.py probes`：**5 场完整运行通过**（新增 `boundary_probe`；`simulator_acceptance.gd` 原来写死四场白名单，改为按 `*_probe` 后缀 + `ResourceLoader.exists()` 分发）。三个非 macOS 目标编译通过。
- 本机无 `dotnet`；`tools/Godot.app` 是 GDScript 版编辑器 ⇒ C# 对照环境未就绪（矩阵 C#-1）。

## 当前批次

**B5c — 默认参数与按 arity 的重载、多文件同一个类（矩阵 2.5/2.6/2.3）**：B5b 已把继承链从拒绝改成行为，剩下这一半需要**运行时一起动**：`ScriptMethod.requiredCount`、`frame.hasArgument(i)`、`lookup(name, argcount)`、新格 `arity_ambiguous`，以及 `MethodInfoTable` 公布真实的 `default_argument_count`——今天固定 0，即"表里说没有默认值"是**谎报**而不是空值，这是本批第一个要修的口径。继承来的**同名不同 arity**今天是点名拒绝（`chain-arity-clash`），要随这批一起收；多文件同一个类（2.3）与嵌套容器/`List<StringName>`/`List<Callable>` 的结论也在同批给。

- 状态：**未开始**（B5b 收口后立即开工）。
- 前置事实：生成器已是三趟全文件集流水线（`parseScriptFile` → `resolveChain` → `buildScript` + `mergeInherited`），表按名字索引（`ScriptClass.lookup` 只认名字 ⇒ 同名两次声明是已拒绝的形状，不是静默覆盖），叶子合并后仍发 `state.user.<name>(args)`；要做 arity 分发就得同时改 `ScriptClass` 查找与 `MethodCallFrame` 参数读取，并给 `default_argument_count` 一个真值来源。

## 已完成批次

**B5b — 脚本类可以继承脚本类：跨文件合并继承成员（矩阵 2.4）[已验证@2026-11-03]**：合并是**声明层**的，不是类型层的——作者写 `open`/`override`，生成器据此决定哪一层的声明作数。`doLast` 三趟：`parseScriptFile` 只读文件头（类名/基类/注解/成员形状 → `FileShape`）⇒ `raiseIfFailed` + 类名撞车即构建失败 + 按类名建索引 ⇒ `resolveChain`（沿 `parent` 走到根，`Chain(baseType, parent, ancestors)`）+ `buildScript` ⇒ `raiseIfFailed` ⇒ `mergeInherited`（就近优先并方法/`@Export`/`@Signal`，`stateMethod` 合并后重算，祖先的 `@Signal` 同时进方法表与信号表）。**引擎基类从链根取**（`GodotScript` ⇒ `Object`，`Node2D` ⇒ `Node2D`），所以"Node 系才能导出 Node 属性"跟着根走，中间层绕不过；**运行时一行没改**，叶子拿到的仍是扁平表、仍发 `state.user.<name>(args)`，虚分派归 Kotlin vtable；祖先的 `private` 辅助不进任何表 ⇒ "子类同名私有方法遮蔽父类调用"在构造上安全。**十条新拒绝各有负例**（无基类、基类非 `open`、链成环、重声明不写 `override`、`override` final、同名不同 arity、继承导出形状冲突、导出重声明漏 `override`、`override` final 继承导出、`abstract`/`sealed` 脚本类），`verify-generator` **16→25 条**、正向控制 **1→2 条**（第二条是合法链，判据是计数 `TmpAcceptedChainChild(3 methods, 2 properties, inherits TmpAcceptedChainRoot)`——漏合并或把根的 `private fun tmpRootOnly()` 并进表都在数字上失败）。**对拍再量一次**：加链文件前的 20 份源在 HEAD 读者与新读者下 `diff -rq /tmp/b5b-tables-{old,new}` **IDENTICAL**（含 registry），此后才加第 21~23 份。驱动 `scene/chain_probe.gd`（A–J）`CHAIN_RESULT failures=0`：三份自报名快照、方法表父子并集 + `get_argument_count()==1`、经继承体做虚分派、继承属性元数据**逐格**相等且 `@Export val` 的写由 `prop_set_fail` 增量（`after==before+1`）＋值不变证明、继承 `@Signal` 的连接与寿命（`conn_created==conn_engine_freed`）、`chain_secret` 三处列表都不出现、继承对象/容器导出的引用账 `badge_count()` −1→2→1→−1、尾账 `owned_live=0` 且 `owned_open==owned_released+owned_dropped_on_free`。**三处本批学到的事**：① `render()` 里 `@Export val` 会给自己的不可变字段发一句赋值（`script-tables.gradle.kts:2282` 改为只在 `writable` 时发）；② 继承对象导出的引用判据**不能**从 GDScript 数——`get()` 返回的 Variant 自带一条引用，改从 Kotlin 字段读；③ 每层 `kotlin_state()` 必须报自己的类名，否则 `regression-1l` 的 L-c 当场判红（不是驱动挑剔，是它抓到"两份脚本映射到同一个类"这个形状）。**测量陷阱**：手跑 `phase1l` 不带 `GODOT_KOTLIN_MANUAL_LOADER=1` 会注册两个 loader ⇒ 野路径 `load_unbound 0→2` 是假红不是回归。机制、拒绝表与未证明面见 docs/M2_SCRIPT_LANGUAGE_ABI.md §5vigintiduæ。
- **同批未闭合（不得由机器数据顶替）**：Inspector 是否列出/编辑继承来的 `tier`/`target`/`badge`、`val tag` 在 Inspector 里是否只读（鼠标路径仍在 #18）；继承导出经 `.tscn` 存盘重开；`get_base_script()` 答的是**引擎基类**而不是脚本父类（表已摊平，与 GDScript/C# 的"脚本基类"不同，编辑器若靠脚本链推导继承属性这里是第一处对不齐）；深链/菱形/更深的 `super.` 调用图；形状相同但 `range`/hint 不同的继承（属性只比类型与 `val`/`var`，子类 `override` 后祖先提示静默消失）；声明层合并的天花板（typealias、泛型实参作继承类型既无拒绝也无用例）；移动端只到模拟器，真机与 Release 未跑 `chain_probe`；合并顺序＝面板列出顺序仍是 `[假设]`。

**B5a — 脚本源码改由分词 + 声明语法分析读，逐行文本子集退役（矩阵 2.1/2.2 + 拒绝项清单负例化）[已验证@2026-11-03]**：`binding/script-tables.gradle.kts` 不再逐行匹配：`tokenize` 先把整份文件变成带 offset 与行号的 token 流（块注释**可嵌套**、插值里可再套字符串/字符面量/注释、`1..5` 与 `1.toString()` 不被贪心吃成小数、后缀 `3L` 属于字面量），`Cursor` + `parseClassShape`/`parseFunction`/`parseExportProperty`/`buildScript` 再按**声明**读；`stripComments`/`maskStrings`/`splitParameters`/`canonicalType` 与"每行至多一个 `{`/`}`""签名必须单行""字符字面量整份文件被拒"这些**扫描器的限制**一起消失（**没有一条来自引擎**）。**这不是类型解析**：分析器只回答"这里声明了什么"，体内调用由同一个 Kotlin 编译器负责（同一份 `.kt` 编进同一个二进制），需要类型解析的问题（继承链、第二个基类、泛型）一律点名拒绝。**换读者的判据是先对拍再换形状**：19 份既有脚本源在旧/新解析器下产表 `diff -rq` **IDENTICAL**，此后才加第 20 份 `syntax_store.kt`；驱动 `scene/syntax_probe.gd`（A–J）`SYNTAX_RESULT failures=0`，逐组比**值**不比存活（三行签名 `kotlin_spanned(2,3,4)==9` + 三参名字/类型 + `get_argument_count()==3`、三个 seed 的整串文本、`delimiter=, quoted=value="41" lines=2 brace={`、`kotlin_brace()` 答 `{`、G 组**反向**断 `private`/顶层辅助在三处方法列表都不出现、H 组跨三行 `range` 仍公布 `PROPERTY_HINT_RANGE`、I 组跨行 `@Signal` 连→两发→断→第三发只计数）。**拒绝项从"头注里的话"变成"跑过的负例"**：`python3 dev.py verify-generator` 十六条（默认参数、同名重复、主构造参数、`@Exportt`、`@Tool`、一文件两脚本类、脚本继承链、`List<List<Long>>`、`Int` 参数、vararg、泛型类、泛型方法、`init` 块、`companion object`、未闭合块注释、插值作导出默认值）逐条断退出码非 0 **且** `tmp_<case>.kt:<行>: <措辞>` **且**已部署 dylib 与脚本源**逐字节不变**，另两条配套判据：正向控制（合法文件必须出表）与一条走完整 `dev.py build` 的部署拒绝。**本批新增守卫**：同名两次声明过去静默生成两张同名表项、第二个体永远跑不到（`ScriptClass.lookup` 只按名字），现在生成期拒绝并点名第一次的行。**三处读者 bug 都是"读者"的**：`skipGroup()` 必须站在开括号上调用（三处调用点先 `pos++` ⇒ 深度错位，19 份全报同一条假拒绝）、`bodyStart` 要在跨过 `{` 之后取、以及 `readExportRange` 用 `null` 同时表示"没写 range"和"拒绝" ⇒ **每个裸 `@Export` 都把整个文件静默丢掉**（19 份只剩 3 张表，因为判据 `report.hasProblems()` 是全局的）；这条是"编译不等于运行"的生成期版本：**生成器成功但少了 16 个类，一样是零报错**。机制与未证明面见 docs/M2_SCRIPT_LANGUAGE_ABI.md §5unviginties。
- **同批修掉驱动自己的一处错**：4.x 的 `Object::disconnect` 返回 **void**，取返回值让 `_signal()` 在断言前中止而**最后一行仍打印 `failures=0`**——"绿在 failures 上却没跑到最后一条"只有 `dev.py` 的 ERROR 白名单（本场无白名单）接得住。第一场 iOS 也抓出尾态判据没接上：不走 `probe_result.finish` 就没有 `probe-result.json`，桌面的"退出码 + 标记"在移动端不构成验收。
- **同批未闭合（不得由机器数据顶替）**：继承链（B5b）**已由下一批关闭**（见上方 B5b 块）；默认参数与按 arity 重载 + 多文件同一个类（B5c）、`@Suppress`/`@Deprecated` 判为惰性注解这一判断在**全部**形状上成立；Inspector/GUI 面本批未变（"参数列表换行不改变任何引擎可见元数据"是靠逐字节对拍证明的，不是靠鼠标）。

**B4 — 引擎 API 由 pinned dump 生成（矩阵 1.1/1.2/1.16 + 1.12 的半个）[已验证@2026-11-03]**：`binding/godot-api.gradle.kts` 成为 `godot-api/4.8-beta2/extension_api.json`（1069 类）的唯一消费者——`verifyEngineApi` 用 dump 校 **22 条手写 `(class, name, hash)`**（不符 = 配置期失败），`generateEngineApi` 产出 `godot.api` 的 **9 类 / 171 方法 / 90 属性**（`RefCounted` 按规则贡献 0，其 4 条归手写包装的引用计数）与 `logs/development/api-coverage.json`（逐类 total/generated/coveredByProperty + **具名跳过原因**）；二者被**每个目标的每个 compile task** `dependsOn`。报告同时是判据：数字被编进二进制（`EngineApiStats`），`desktop:api_probe` 打印 `API_STATS`，`dev.py` 逐格比对 ⇒ 表与产物不能各说各话。**验收是双通道**（`api_store.kt` 15 方法 + `api_probe.gd` A–L/Bf/Fb：每组读完生成的 Kotlin 成员，立刻用 GDScript 自己的属性/方法读**同一只对象**并逐格相等），当场抓出**三处真缺陷**：① `readSignalArgument` 对 NIL 也去取 Variant 转换函数，而 `variant_get_to_type_constructor(NIL)` 既返回 null 又 `ERR_FAIL_V_MSG` ⇒ 每次生成的调用往日志塞一条 ERROR（实测 24 条），改成只在 INT/FLOAT/BOOL 三支取；② `liveObjectId` 把"答案 0（没有对象）"与"对象已死"都记进 `obj_gone`（`gdextension_variant_get_object_instance_id` 对非 OBJECT 返回 0），而这一格是 8 场**已验收**场景的判据 ⇒ 修在绑定、收紧语义，收口后 `object_list_probe`/`signal_args_probe` 的 `==2` 与另五场的 `==0` 一字未变；③ **第三处由复查记账抓出（不是运行时缺陷，是账本完整性缺陷）**：`NodeAccess.callGenerated` 里 `count("api_call_refused")` 记进了一张**不存在的格**——`KotlinScriptType.counted` 是没有 default 的 `when`，未登记的键名不报错、只是什么都不做 ⇒ 补字段＋分支＋`probeState()` 输出，`L` 组断它绝对值 0；教训是**每个 `count()` 的键名都要有对应格**，否则"判据长在账本上"会被悄悄破掉。另有**四条驱动期望被引擎事实驳回**并改成断引擎行为：`Timer::stop()` 清 `autostart`、`find_child` 默认 `owned=true` 跳过无 owner 的孩子、`Resource::is_built_in()` 对空 `path_cache` 为 true、`add_child` 声明 3 个参数。**兼容哈希共享不串名**是实测（`get_method_with_compatibility` 先按名字查、哈希只在同名候选里比较；`Bf` 两只 Timer × 两种布尔模式 × 三格双向比对）。调用面走 Variant 路径而非 `ptrcall`（`ptrcall` 不填默认值，抄 dump 的默认值进函数体＝静默语义错误）。驱动 `API_RESULT failures=0`、恰好 1 条被断言的引擎 ERROR（`J` 组过期三元组）、逐用例 `API_LEDGER … delta=0` 且尾态 `obj_gone=0 instances_alive=0 boundary=0 api_call_refused=0`。
- **"表漂移 = 构建期失败"这条承诺本身有负例**：把 `NodeAccess.kt:484` 手写的 `Node2D.get_position` 哈希末位 +1 ⇒ `./gradlew verifyEngineApi` 退出 1 并逐条点名（`says 3341600328, the dump says 3341600327`），改回即 BUILD SUCCESSFUL。同批复跑 `dev.py verify-rebuild`（编辑器持着工程时改码重编译，original/changed/restored 三段通过、哈希回到 `34e092b7399cb608`）与 `dev.py verify-failure`（坏源码被拒且已部署版本不变）。
- **同批未闭合（不得由机器数据顶替）**：任务书里"先落地一类真实资源/控件面（**1.5/1.7/1.9 之一**）"**没有达成**——`AnimationPlayer`/`AudioStreamPlayer`/`ResourceLoader`/`FileAccess` 本批无 wrapper，那三行保持未开始；其余 1060 类无成员面；`Vector2/Color/Rect2/Transform2D/NodePath/Packed*/Variant` 类型族跨界（262＋51 条具名跳过的主族）；方法签名里的枚举与 `Error`；static 方法；`ptrcall` 快路径与"生成的调用 vs GDScript 调用"的**开销数字**；`export_probe` 仍未进 iOS `PROBES`；真机与 Release。

**B3 — 对象/容器作 `@Export`（矩阵 3.3/3.4 桌面机器侧）[已验证@2026-11-03]**：属性通道承载 `Node2D?`/`Node?`/`RefCounted?` 与容器拼法（生成器接受 14 种 = `List/Map` × 七个可导出类；本批实测 6 种：`queue`/`rates`/`allies`/`pack`/`buddies`/`styles`）；元数据与**同场派生的十三个 GDScript 孪生 `@export`** 逐格比对 `type/hint/hint_string/class_name`（唯一保留偏差：`RefCounted?` 报 `RefCounted`，GDScript 解析器只接受 `Resource`/`Node` 作导出类，已打印）。`PropertyRefs` 四条规矩（写前 `take`、静默拒绝 `giveBack`、`swap` 先新后旧、`releaseAll` 三路径归还）各有反例；拒绝由 `prop_set_fail` 差值证明而非引擎措辞。评审前置①–⑤全部实测：租约在调用方丢光引用后仍活、替换/置 null/换装/宿主销毁各归还、非法写入不丢旧值旧引用且连写同资源 8 次不逐次泄漏、**节点引用经存盘→释放 `PackedScene`→销毁原场景→`load()`+`instantiate()` 指向新场景节点**、容器元素与默认值/revert、`Script` 级与实例级列表逐格相等（占位/UndoRedo/运行态同一份契约）。**`CONNECT_PERSIST` 按评审要求实测到存盘重开**（f 组：重开后只剩带位那条、`hits` 5→8，未带位的 Helper 恒 0）。Kotlin 字段直写不经属性通道的后果作为**负例**断言下来（g 组 + `kotlin_style_refs_safe` 守卫）。驱动 `export_holder.kt` + `export_probe.gd` `EXPORT_RESULT failures=0`、`EXPORT_OK`、恰好 1 条被断言的引擎拒绝；机制、引擎事实表与未证明面见 docs/M2_SCRIPT_LANGUAGE_ABI.md §5novemdecies。同批修生成器 `parseMethod` 的右括号配平潜伏 bug，退役一次性量具 `tmp_shape.gd`/`.tscn`。
- **同批未闭合（不得由机器数据顶替）**：Inspector 对象/资源槽位拖放与数组/字典行编辑的 GUI 点击、Connections 面板真实点击（#18）、编辑器 UndoRedo 对对象属性的点击级验收；`Callable`/`StringName`/枚举作导出属性；外部 `.tres`/`PackedScene`/`Script` 导出类型；`export_probe` 进 iOS `PROBES`/真机/Release。

**B2 — `siGet` 方法回退（矩阵新增 2.14 / 3.8 前置 / 6.2、6.3、6.11 半段）[已验证@2026-11-03]**：`obj.method_name` 在 Kotlin 脚本对象上产出真实 `Callable`、`obj.signal_name` 产出真实 `Signal`（信号先于方法，顺序与构造方式对齐 `CSharpInstance::get`，`modules/mono/csharp_script.cpp:1522-1582`；句柄只持 `ObjectID`，不替宿主延命）；`get_method_argument_count` 由脚本表回答，未声明即 `not valid` 交回 ClassDB（新格 `arity_ok`/`arity_miss`）。跨帧（J）、死宿主由**引擎**拒（K）、`set_script` 换装后既有句柄按名字解析到新脚本（L）、`bind` 与 `CONNECT_PERSIST` 的 flag 位（M）全部字面实测；**`CONNECT_PERSIST` 只到 flag，存盘重开后连接是否还在当时没测**，归 B3——**已由 B3 的 f 组实测关闭**。驱动 `member_store.kt`+`member_store_b.kt`+`member_probe.gd`（A–M）`MEMBER_RESULT failures=0`、恰好 5 条被断言的引擎拒绝（`dev.py` 既列正则又要求**正好 5 条**）；机制见 docs/M2_SCRIPT_LANGUAGE_ABI.md §5octiesdecies。
- Codex 评审本批四处已修并复核：① `Signal.connect` 返回 `Error`（`OK==0`）⇒ 判据 `int(connected)==OK`；② `disconnect` 返回 void ⇒ 调用后断 `is_connected==false`；③ 矩阵 1.13 的"容器元素双向支持"是过满口径，生成器明确拒 `List<StringName>`/`List<Callable>`/嵌套容器 ⇒ 收回为"实测范围是标量面"；④ §1 C# 基线那句"SourceGenerator 从 `extension_api.json` 生成全部绑定"无证据 ⇒ 按本地 `modules/mono/editor/bindings_generator.cpp`（读运行时 ClassDB）与 `Godot.SourceGenerators`（用户脚本 Roslyn）更正并标 `[C#文档]`。
- 同批修评审记下的类型承诺缺口：`NodeAccess.construct` 除 `RefCounted` 之外再拒任何非 Node 类（`Godot.instantiate("Object")` ⇒ `is not a Node`，拒绝路径不泄漏），负例进 `desktop:creation_smoke` C-i，`Godot.instantiate` KDoc 随之改写。
- **同批未闭合**：#18 Connections 面板的鼠标点击与持久化到 `.tscn`（**机器方法列表 ≠ GUI**）；bind 过的连接在发射时把尾参追加进 `SignalArgs`（6.11 剩余一半）；`_get` 兜底（C# 有，本层无对应通道）。

**B1 — 边界类型补全（矩阵 1.11/1.13）**：`StringName` 作声明类型（参数 + 返回 + 发射 + 元数据）、`GodotObject` 作声明类型（参数 + 返回 + 容器元素）、`List<GodotObject>`/`Map<String, GodotObject>`、类型化 `Array[Node2D]` 参数断言、`Godot.connect/connectArgs` target 由 `Node` 放宽到 `GodotObject`。驱动 `boundary_store.kt`（22 方法）+ `boundary_probe.gd`（A–O）`BOUNDARY_RESULT failures=0`、退出码 0、清理归零；机制见 docs/M2_SCRIPT_LANGUAGE_ABI.md §5septiesdecies。**同批遗留**：嵌套容器仍被生成器拒（归 1.10/1.11 尾项）。

## 最新验收证据（2026-11-03，B5b 收口）

- 桌面：`JAVA_HOME=/opt/homebrew/opt/openjdk@17/... python3 dev.py check` ⇒ **53 个会话全绿**，部署哈希 `15dadbdd454dd87d`（新增第 53 场 `chain-probe`：`CHAIN_RESULT failures=0`、退出码 0、无 `expected_errors` 白名单即零引擎 ERROR；串行复跑一次 `/tmp/b5b-check3.log` 仍全绿）。`regression-1l` 也在 53 场内通过，其 `PHASE1L_MAP` 现含 `chain_base.kt=ChainBase, chain_child.kt=ChainChild, chain_middle.kt=ChainMiddle`。
- 生成器：`python3 dev.py verify-generator` ⇒ **25 条拒绝 + 2 条正向控制 + 1 条全量构建拒绝全部通过**（`logs/development/generator-refusals.json` **26 键**，逐条记行号、措辞、退出码，每条附"已部署 dylib 与脚本源逐字节不变"）。
- 对拍：加链文件前的 20 份源在 HEAD 读者与新的三趟读者下产表 `diff -rq /tmp/b5b-tables-old /tmp/b5b-tables-new` ⇒ **IDENTICAL**（含 registry）；链形状由第 21~23 份 `chain_{base,middle,child}.kt` 单独证明，二者不混。
- iOS：`python3 ios_simulator.py probes` ⇒ **9 场完整探针通过**（`chain_probe` 新进 `PROBES`：合并后的叶子表 + 清理账本让继承的对象导出在移动端也是寿命断言；`export_probe` 仍未加入——它不调 `probe_result.finish`，B3 的移动端面继续记 `[未验证]`）。
- 编辑器循环：`dev.py verify-rebuild`（`revision-original/changed/restored`）与 `dev.py verify-failure`（两类坏源码被拒、已部署版本不变）复跑通过。
- 交叉目标：`compileKotlinAndroidNativeArm64` / `compileKotlinIosArm64` / `compileKotlinIosSimulatorArm64` 全部 BUILD SUCCESSFUL（JDK 17）。
- 上一批（B5a 收口）的数：52 场全绿、哈希 `ea0391c54ebc1ca4`、iOS 8 场、`verify-generator` 16 条 + 1 控制。

## 后续批次（顺序与理由见矩阵末尾）

B5 语义源码分析替代行文本子集 → B6 发布（Android APK / macOS 导出 / Release / 去源码 / 符号化）→ B7 调试与编辑器重编译循环（含 #18 GUI 点击与 #22 调试器协议）→ B8 C# 对照实测。**API 扩面**（其余 1060 类与 `Vector2/Color/Rect2/NodePath/Variant` 类型族）随矩阵 1.4/1.5/1.7/1.9 的缺口推进，可与 B5 并行；`api-coverage.json` 的具名跳过列表就是这份排序的输入。

## 最近提交

- B5b/#51 脚本继承链跨文件合并（本批，见 TODO.md 2026-11-03 执行记录与 docs/M2_SCRIPT_LANGUAGE_ABI.md §5vigintiduæ）
- B5a/#50 脚本源码改由分词 + 声明语法分析读（`c046da9`，docs/M2_SCRIPT_LANGUAGE_ABI.md §5unviginties）
- B4/#49 引擎 API 由 pinned dump 生成（`46ff262`）
- B3/#48 对象与容器作 `@Export` 批次（`9b413ae`）
- B2/#47 属性通道句柄与 arity 批次（`39fbec2` + `e63f5e1`）
- B1/#46 边界类型批次（`fea9b4b`）
- `a1dfe4a` Track reference leases by script incarnation and verify full iOS probes（交接基线）

## 外部阻塞

- C# 对照：缺 dotnet SDK + Godot 4.8-beta2 .NET 编辑器下载（`brew` 可用；cask 安装需要 sudo，故走官方 tarball 路线）。不阻塞其他批次。
- iOS 真机：`devicectl list devices` 无已配对设备；需用户提供设备与签名。
- Android：`.so` 已链接，APK 运行验收需 SDK/模拟器（可在授权范围内准备）。

## 规矩提醒（每次实现都适用）

- 逐条唯一引用凭证、按当前 Kotlin 用户对象身份校验宿主、按脚本身份回收；旧包装器不能领取换装后新脚本的引用。
- RefCounted 不得在返回 Variant 仍持有时 `object_destroy`。
- 通过 = 实际断言 + 结果标记 + 退出码 + 尾态同时成立；缺标记/解析失败/意外 ERROR/超时/崩溃 = 失败。负例必须真的触发原缺陷。
- 判据长在账本上，不靠引擎报错文本；被断言的拒绝要保留引擎 ERROR 打印（在 `dev.py` 的 `expected_errors` 显式列出）。
- 公共代码变更：桌面全回归 + iOS 探针；每批更新矩阵、TODO、文档并本地提交；不推送（远端未提供）。
