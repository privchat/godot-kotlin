# Qoder 持续执行状态（godot-kotlin ↔ C# 对等）

任务书：`docs/QODER_CSH_PARITY_EXECUTION.md`。完成判据：`docs/CSHARP_PARITY_MATRIX.md`。
本文件是上下文压缩后的续接入口：先读它，再读矩阵与 `TODO.md`，然后继续当前批次，不要重新计划或询问下一步。

## 基线核对（2026-11-03）

- 交接基线 `a1dfe4a`，工作树含被取消会话留下的 StringName/边界未提交改动 ⇒ 本会话按任务书**保留并完成**，未清空、未重复实现。
- 该批遗留两处编译断裂已修：`SignalArgs.object(i)` 撞 Kotlin 硬关键字 ⇒ 改名 `engineObject(i)`（含 `boundary_store.kt` 调用点），并补 `import godot.binding.unwrapGodotObject`。
- 实测 `python3 dev.py check`：**48 场全绿**，部署哈希 `eabd11ccdd7eb0a8`（新增第 48 场 `boundary_probe`）。iOS `python3 ios_simulator.py probes`：**5 场完整运行通过**（新增 `boundary_probe`；`simulator_acceptance.gd` 原来写死四场白名单，改为按 `*_probe` 后缀 + `ResourceLoader.exists()` 分发）。三个非 macOS 目标编译通过。
- 本机无 `dotnet`；`tools/Godot.app` 是 GDScript 版编辑器 ⇒ C# 对照环境未就绪（矩阵 C#-1）。

## 当前批次

**B5 — 语义源码分析（矩阵 2.1/2.2/2.4/2.5/2.6）**：去掉 `script-tables.gradle.kts` 的逐行文本子集（含"每行至多一个花括号"禁令），让内联 lambda、脚本继承链、多文件同类、默认参数与重载由真正的 Kotlin 源码分析回答；同时把生成器已知的其余拒绝项（嵌套容器、`List<StringName>`/`List<Callable>`）在该批一并给出结论。

- 状态：**未开始**（B4 收口后立即开工）。
- 前置事实：脚本子集的规则集中在 `binding/script-tables.gradle.kts`（签名类型封闭、函数体只数花括号不解析）；`godot-api.gradle.kts` 的 `handWrittenMemberNames`/`occupiedNames` 依赖同一份文本约定，改语义分析时两处一起看。

## 已完成批次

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

## 最新验收证据（2026-11-03，B4 收口）

- 桌面：`JAVA_HOME=/opt/homebrew/opt/openjdk@17/... python3 dev.py check` ⇒ **51 个会话全绿**，部署哈希 `34e092b7399cb608`（新增第 51 场 `api-probe`；`API_RESULT failures=0`、恰好 1 条被断言的引擎 ERROR、`API_STATS` 与 `logs/development/api-coverage.json` 逐格相符）。
- iOS：`python3 ios_simulator.py probes` ⇒ **7 场完整探针通过**（`api_probe` 新进 `PROBES`；`export_probe` 仍未加入，B3 的移动端面继续记 `[未验证]`）。
- 交叉目标：`compileKotlinAndroidNativeArm64` / `compileKotlinIosArm64` / `compileKotlinIosSimulatorArm64` 全部 BUILD SUCCESSFUL（JDK 17）⇒ 生成面在四个目标共用同一份 dump 输入。
- 上一批（B3 收口）的数：50 场全绿、哈希 `4801105586574fb9`、iOS 6 场。

## 后续批次（顺序与理由见矩阵末尾）

B5 语义源码分析替代行文本子集 → B6 发布（Android APK / macOS 导出 / Release / 去源码 / 符号化）→ B7 调试与编辑器重编译循环（含 #18 GUI 点击与 #22 调试器协议）→ B8 C# 对照实测。**API 扩面**（其余 1060 类与 `Vector2/Color/Rect2/NodePath/Variant` 类型族）随矩阵 1.4/1.5/1.7/1.9 的缺口推进，可与 B5 并行；`api-coverage.json` 的具名跳过列表就是这份排序的输入。

## 最近提交

- B4/#49 引擎 API 由 pinned dump 生成（本批，见 TODO.md 2026-11-03 执行记录与 docs/M2_SCRIPT_LANGUAGE_ABI.md §5viginties）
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
