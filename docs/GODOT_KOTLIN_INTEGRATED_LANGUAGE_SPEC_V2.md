# Godot × Kotlin 语言集成规格 V2

状态：**现行方案**（取代 `GODOT_KOTLIN_NATIVE_FORK_BUILD_SPEC_V1.md`）
作者日期：2026-10-31
目标引擎：Godot 4.8-beta2（`cafc17a19`，MIT）。**2026-11-05 用户决策：仅面向新版本向前升级，不支持 4.7.2，不维护旧版兼容分支或 ABI 回退；升级基线须同步头文件/API dump/导出模板并通过 Debug/Release 与目标平台回归。未验证的新版本不自动声明兼容。**
度量口径：本文所有数字均为本机实测或官方源码行号，标注 `[已验证]`；推断标注 `[假设]`；未查证标注 `[未验证]`。

### 2026-11-02 开发预览推进记录

**后续增量**：普通脚本的 _can_instantiate 在 editor_hint 下返回 false，使用 Godot 原生 PlaceHolderScriptInstance；脚本属性列表与默认值接口已实现。verify-editor 在实际 EditorInspector 取到 speed/lives/title/active 行，并通过编辑器 UndoRedo、恢复默认、保存重开；Kotlin instance_create/ready 均为 0。测试用假继承 Script 已隔离到手动探针模式，普通项目不再携带它。显式 @Tool 支持和 GUI 可视交互仍未完成。

**当前执行入口：[TODO.md](../TODO.md)；使用命令与限制：[README.md](../README.md)。下文 2026-11-01 的执行顺序及单项状态是历史快照，已由本段和 TODO 的勾选状态更新，不应继续当作最新进度。**

- 自动资源 loader 在扩展初始化时注册并持有，语言 finish 移除和释放，deinitialize 幂等兜底；普通场景不再手工初始化。
- dev.py 提供 build/run/preview/check/verify-failure/verify-rebuild/verify-editor。成功后部署并核对库哈希、脚本集合与字节、dSYM UUID；使用库的 Godot 进程存在时拒绝覆盖。未解析符号和 Vector2→String 两个真实编译负例均能定位用户文件行号，部署版本不变，finally 恢复源码。直接调用 Gradle 部署不具有 dev.py 的进程占用检测。
- Node/Node2D 借用包装器、Vector2、position、setProcess、getChild/getChild2D、parent/path/childCount/isInsideTree/isNodeReady/isAlive 与生命周期 override 已实现；节点创建（`Godot.instantiate`/`instantiate2D`/`instantiateRef`）、`free`/`queueFree`、`addChild`/`removeChild`、命名路径解析（`getNode`/`getNodeOrNull`/`getNode2D`，含相对路径、Unicode、父/自身路径，未知路径与错误类型返回 null）均实测。生成的 asPlayer/asEnemy 返回真实 Kotlin 对象，错误类型返回 null。Godot 内 _process(delta) 移动、子节点读写、Kotlin→Kotlin 直接调用均实测。尚未实现的是完整 Object/ClassDB API 与全部 Godot 类（边界类型现有：四个标量 + `Vector2` + `Node`/`Node2D`/`RefCounted` + 十四条容器拼写（四种标量与三种对象类各一个 `List<…>` 与一个 `Map<String, …>` 值类型）+ `Callable`）。
- String/Boolean 导出属性与场景保存重开通过；INT→Double 限无损范围 ±2^53，NaN/Infinity/错误类型拒绝。range 仍是 Inspector 提示，不自动充当业务验证。
- @Signal 方法的元数据来自源码，handDeclaredSignals 已删除；信号发射支持 0..4 个参数（收 `::信号名` 声明引用，arity/类型在声明处编译期核对），Kotlin 闭包也能接收任意 arity 的发射（`Godot.connectArgs` + `SignalArgs` 的类型化 getter，这一侧没有声明可查，所以判据长在 getter 上）。两侧都实测；`(Long) -> Unit` 的旧连接保留原来的 arity 门并计 `conn_bad_arg`，对它会只交付第一个参数。仍未支持：容器/`Callable` 作为信号参数的读值（只能命名类型）、`Callable` 作为 `@Export`/容器元素、引擎声明信号的字面用例、跨线程发射。
- preview.tscn 直接挂载两份 .kt；Start/Pause/Reset 的真实场景信号连接改变 Kotlin 节点运动，headless 场景测试通过。GUI 截图工具超时，未据此关闭 Inspector/Connections 的可视交互验收。
- 借用子节点先被销毁时，访问按实例 ID 拒绝；方法回调捕获 Kotlin 异常并生成诊断，后续调用和退出恢复正常。M2-C 的三项风险已各自有独立用例与归零判据：Kotlin↔Godot **引用环**（`RefCounted` 宿主，策略是"不承诺 GC 自动解环，由 `siFree` 与显式 `release` 收口"）、**信号闭包捕获**（句柄是 id 不是引用，宿主先死是安全路径，过期 id 答"无此方法"并计数）、**后台加载线程**（共享表加锁，worker 取、主线程还）；重复创建/销毁的账本增量归零与退出残留归属另有 `dev.py verify-rebuild`/`verify-editor` 会话。仍未审计的是 Release 构建与移动端真机、Godot 调试器协议、原生库热换。
- Android ARM64 .so、iOS ARM64 .a 已构建并确认入口符号；Android ELF 依赖为系统库。未构建 APK/IPA，也没有真机通过结论；设备查询为 No devices found。

证据集中在 logs/development（含部署清单、场景/编辑器日志、编译负例、移动端构建和符号/依赖输出）。这些结果只界定开发预览的已测范围，不代表 C# 七项流程已全部对等。

### 当前执行顺序（2026-11-01，后续任务按此排队）

本节更新任务优先级，不将下文历史记录中的“已完成”扩大为完整产品验收。目标分为 macOS 开发预览可用、Android/iOS 最小可用、C# 工作流对标三个交付门槛；前一个不代表后两个已达成。

**当前核验**：#17 的单脚本生成路径已接入构建，但尚不具备多脚本加载正确性。`KotlinScript.kt` 的 `defaultScriptClass` 选择生成表的第一项，`KotlinFormatLoader._load` 尚未按路径选择脚本。`godot.scripting.GodotScript` 目前只提供 `scriptName` 和 `instanceId`，不提供 Node/Node2D 成员或可 override 的生命周期方法。信号仍来自 `handDeclaredSignals`。因此不能仅凭 phase1d/phase1e 通过关闭 #17 或宣布语言/API 完成。

**本轮回归记录（2026-11-01）**：对部署库 `7f1e808e101d1285f14657efbc55cb33` 执行 Main + phase1b…phase1j 十个驱动。Main、b…h 成功；i 首次受运行权限限制无法写 user://，放开权限重跑为 `failures=0`；j 为 `failures=1`，J-a 仍要求 `_get_property_warning` 参数元数据为 STRING_NAME，但真实源码声明 String、生成表为 STRING。必须明确以源码类型为准的元数据契约，并验证 STRING_NAME 与 STRING 入站读取兼容后更新断言，不能直接忽略失败。h/j 含预期的错误分支日志，须与非预期错误区分。首次 i/j 的进程 exit=0 但结果非零，验收工具必须同时检查结果标记、退出码、超时及错误白名单。日志在 `/tmp/godot-kotlin-progress-review/`（临时目录，非永久证据）；#17 下一批需将复现结果归档入项目 logs。

| 顺序 | 工作包 | 交付与通过条件 |
|---|---|---|
| P0-1 | #17 收尾：真实源码、路径注册表、多脚本 | 构建期生成规范化 `res://` 路径→类的映射；Player/Npc 两个脚本具有不同方法、属性、状态，同场景分别加载并正确派发；未知路径明确失败，不回退到第一类。新增、改名、删除脚本与干净/增量构建均验证。信号从源码生成单列待办，不隐瞒手写声明。 |
| P0-2 | M2-D/E：可靠构建、部署、重跑 | 单一命令完成生成→编译→链接→部署库与 dSYM/脚本。编译错误带真实 `.kt`:行号；失败不得发布新脚本搭配旧库；删除/改名清理旧的部署 `.kt`，同时保留 `.gd`/`.uid`。先支持停止游戏、重新构建、重启游戏；若必须重启编辑器，明确记录，不声称 R1 达成。不以覆盖已加载 dylib 代替重载设计。 |
| P0-3 | M2-A：最小类型安全 Godot API | 提供 Object/Node/Node2D、必要值类型、节点访问与生命周期 override；用户写 `Player : Node2D()`，能在 `_ready`/`_process` 中访问 position、获取子节点并调用其方法，不手写 cinterop 或字符串调用。先满足示例，不立即生成全部引擎 API。基础虚函数声明本身不会重复派发，不得把禁止 `override` 当成长期语言约束。 |
| P0-4 | #21 + #18：属性策略与真实编辑器验收 | 受控 INT→FLOAT、非法值与越界拒绝；补最小 String/Boolean 导出属性。GUI 实测挂载、Inspector 编辑、撤销/重做、恢复默认、存盘重开、Connections 连接与真实回调。headless 数据通路不能代替 GUI 验收。 |
| P0-5 | M2-C：所有权与回调安全 | 以 RefCounted 宿主测双向引用、信号闭包捕获、显式断开/释放、宿主先销毁、延迟回调与加载线程；清楚规定强/弱引用和循环解除责任，不承诺 GC 自动收集跨运行时引用环；Kotlin 异常不得越过 C 回调边界。每项有独立用例和资源归零判据。 |
| 早期插入 | #20 / M2-G：移动端最小验证 | 在 P0-1 后插入 Android ARM64 构建及设备加载一跳，不等完整桌面体验；随后尽早验证 iOS 静态链接/入口符号与设备运行。没有设备或签名条件时继续编译/链接，记录具体未验项。 |
| 随实际代码更新 | M2-F：调试支持范围 | 已有探针支持 Godot 所加载库内的断点、调用栈及部分基元值；对象字段展开仍未完成。生成器变更后验证真实用户脚本源码断点。独立 kexe 不算集成调试验收；保留引擎 attach 条件、dSYM 部署及字段查看限制。 |

**macOS 开发预览的完成标准**：新项目可从模板写两个真实 Kotlin 脚本，调用必要 Godot API，可靠构建运行，场景属性保存恢复且 GUI 信号可用；经过上述生命周期门槛，已知调试限制写入使用说明。交付一个会移动的 Node2D、UI 按钮、信号回调和两个脚本的示例项目，以及复现构建步骤。原生库热替换与完整 API 覆盖不作为预览版的前置，但不得据此标为 C# 全面能力对等。

**C# 工作流对标门槛**：M2-A…G 逐项验收；Kotlin 语义生成逐步使用语义分析机制替代当前行文本解析子集；覆盖脚本继承、信号/Callable、常用容器/资源、工具脚本、错误诊断及真实移动端发布。C# 参考环境独立推进，不阻塞上述任务。已有本地改动经回归后形成可追溯提交；远端由用户指定为 `git@github.com:privchat/godot-kotlin.git`；2026-11-05 已授权将 `main` 推送到该仓库，推送结果以实际远端分支核对为准。

**整体判断（2026-11-01 起采用，替代此前"已成立/接近完成"类措辞）**：**最小 Godot 脚本集成已成立；正在验证真实 Kotlin 开发流程，尚未完成生产可用性判断。** "已成立"的部分只有 M1/M1B/M2-A 派发层与 M2-B 的属性/方法/信号通路（§4 各行按项标注实测边界）；M2 §4 七项流程里 M2-C/D/E/G 尚未开始，M2-F 刚完成探针（见 §4 的 M2-F 结论块）。任何"能跑 8 个方法/2 个属性/1 个信号"的计数只证明**可追溯**，不证明成熟。

### 0.4 外部复核采纳的七条（2026-11-01，非撤回、是收紧）

1. **措辞**：整体判断改成上面那句话，不再用"已成立"覆盖整个 M2（上一条已落地）。
2. **M2-A 剩余两项都是大件**，不是收尾杂项：①"表从哪来"要从手写常量换成构建期生成（#17，§8 6.8 末段）；②**类型安全成员访问**（`node.kotlin_ping()` 的静态语法）需要语言侧的编译期表面，与生成器同级工作量。
3. **GUI 必须核对，不能永久保留假设**：连接面板的 widget 渲染、Inspector 的属性显示/编辑/撤销重做/恢复默认值/保存重开、以及"连上之后真的执行 Kotlin 方法"——headless 会话拿不到这些（§8 第 18 项的人工核对不设为"一分钟"这种估时，取到实证才算闭合）。
4. **剩余工作不等于"开发者体验"**：`[已验证]` 分类见 §4 M2-C 行与 §8 —— Kotlin↔Godot **引用环**、信号**闭包所有权**、**线程**（K/N 的 GC 停止点与引擎线程模型）、**原生库更新/热换码**、**移动端链接与静态符号**属于正确性与架构风险，不是 DX 装饰；把它们记在"体验"名下会低估失败后果。
5. **M2-F 探针立刻做**（不写"可提前"）：`[已完成 2026-11-01]`，结果与**支持范围**见 §4 末尾"M2-F 源码断点探针实测结论"。
6. **Android/iOS 最小验证不排队到 M2 收尾**：当前表里"发布"同时被叫作 M2-G 又推到 M3，会持续后移。处置：§8 新增一条独立的"移动端最小验证"待办（不等 M2 其余项），M2-G 行同步注明它不再由 M3 承接（见 §4 M2-G 行与 §8 第 5 条）。
7. **属性写入的策略是"受控转换"，不是"照抄 GDScript"**：`speed: Float` 接受引擎侧 INT `5` 并转成 `5.0`；非法字符串、越界值、不支持的转换**明确拒绝**。仅"调用 `variant_construct`"不等于完成类型策略，也**不取消** Kotlin 侧的静态类型约束（这条替换原先"要不要对齐 GDScript 强制转换"的开放描述，见 §4 M2-B 行末尾）。


---

## 0. 决策日志（为什么和上一版不同）

| # | 决策 | 依据 | 结论 |
|---|---|---|---|
| D1 | 不 fork `kingg22/kogot` | 上游无 LICENSE 文件 | 维持。仅参考其 issue 列表作为风险清单 |
| D2 | 自研 Kotlin/Native → GDExtension ABI | 官方 `gdextension_interface.h` + MIT 引擎源码 | 维持，M1 已跑通 |
| D3 | 改用 Rust 1.99 + gdext | 性能/稳定性诉求 | **撤销**。理由见 §0.1 |
| D4 | 走引擎内 `modules/kotlin` fork 以达到"和 C# 一模一样" | 用户判断 | **修正**：C# 级语言能力的 97 个虚接口已通过 GDExtension 官方暴露，不需要 fork 即可获得。见 §0.2 |
| D5 | fork 保留为 M4 可选项 | 仅当 M2/M3 撞到"已证实的"GDExtension 硬边界 | 采用，并给出触发条件 §6.2 |
| D6 | M1B 通过后**继续** Kotlin 路线，不启动 M4 | B2 证明 refcount 全权引擎、K/N 侧不需参与；B6 证明 18,000 实例 create==free 且 GC 后 `stableReferences` 零增长 | 采用。§6.2 的四个 fork 触发条件全部未成立 |
| D7 | **"对标 C#"的判据从"载体选型"改为"完整开发流程 7 项"**（§4 M2）；载体（GDExtension / 窄范围引擎补丁 / M4 内置模块）由每一项的**归因分类**决定，不预设"绝不改引擎" | 外部审查指出把"不 fork"抬到高于产品目标，以及把内置模块的差异说成"只差 UX 和性能"，两点都成立 | 采用。归因规则见 §6.4，M2 验收表见 §4；D4/D5/D6 的**结论**不变，但它们的**证明力被下调**：见 §0.3 |

### 0.3 两条被撤回的过度推导（2026-10-31，外部复核）

1. **撤回**"内置模块与 GDExtension 的差异只在编辑器和性能"。准确表述：内置模块提供的是**更广的引擎内部访问范围与改动能力**；这些能力能否转成更好的调试、生命周期、编辑器体验，取决于实现，不是架构自带保证。反过来，"公开接口数量够多"也不能保证工具体验完整（官方 `godot-dotnet` 仍标 work-in-progress，只作路线参考，不作能力基线）。
2. **撤回**"`_reload_scripts` 已转发给扩展，所以重载不需要 fork"。`script_language_extension.h:686-688` 的转发只证明**引擎会通知扩展去重载**，不证明 **Kotlin/Native 的新机器码能安全替换旧机器码**。后者才是重载的主体工作：旧回调函数指针、存活实例、`StableRef`、后台线程、实例状态迁移。B7 的实测（重注册后 `can_instantiate=false`）证明的是"类级重注册不可用"，**不能**用来证明"重载必须 fork"，也**不能**用来证明"重载已经可行"。
3. B2 的结论范围同步收窄：它证明的是**单向持有**（引擎持有对象、Kotlin 侧只存句柄）下 refcount 可以完全由引擎主导，**没有**覆盖 Kotlin 对象与 Godot 对象互相引用的**环**、以及信号闭包捕获对象。这两项列入 M2 验收（§4 表 M2-C/M2-F）。

### 0.1 D3 撤销原因

"性能"论据不成立：Kotlin/Native 与 Rust 都产出 ARM64 机器码，二者的运行时开销差异远小于回合制 MMORPG 的网络/数据层开销；本项目瓶颈不在语言运行时。真正差异是**生态成熟度**，而 gdext 是 MPL-2.0（可依赖），kogot 是无授权（不可依赖）——这一点在 D2 已经通过"只依赖官方 MIT 头文件"规避。切 Rust 等于放弃已跑通的 M1 证据链，换不到本项目的关键收益。

### 0.2 D4 修正原因（本规格最重要的一条）

上一轮讨论把"和 C# 一模一样"等价于"必须在引擎里有一个 `modules/kotlin`"。核对 4.8-beta2 源码后，这个等价关系不成立：

- `[已验证]` `core/object/script_language_extension.h`（1052 行）在引擎内部定义了三个桥接类：
  `ScriptExtension : Script`（:43）、`ScriptLanguageExtension : ScriptLanguage`（:237）、`ScriptInstanceExtension : ScriptInstance`（:785）。
- `[已验证]` `extension_api.json` 把 `ScriptLanguageExtension`（继承 `ScriptLanguage`，**60 个方法**）和 `ScriptExtension`（继承 `Script`，**37 个方法**）作为可被 GDExtension 继承的 ClassDB 类导出。`ScriptInstanceExtension` 不在 JSON 里，改由 C ABI 的 `GDExtensionScriptInstanceInfo3`（**26 个回调**，头文件 :663-691）承载。
- `[已验证]` `ScriptLanguageExtension` 内部自带 `EditorAdapter final : public EditorLanguage`（:294），即扩展语言的代码补全、`lookup_code`、`auto_indent_code`、调试栈帧、profiling 全部有官方转发路径——这些正是"只有 fork 才能做"的典型候选，实际不需要。
- `[已验证]` 官方组织自己就在走这条路：`godotengine/godot-dotnet`（MIT，2024-03-21 建仓，最近推送 2026-06-20，232 star）README 首句为 "the .NET bindings for Godot using the GDExtension APIs"，并标注 work-in-progress。C# 生态正在向 GDExtension 迁移，而不是只有引擎内 mono 模块。

因此 M2 的交付形态是**一个实现了 `ScriptLanguageExtension` 的 Kotlin/Native GDExtension**，而不是引擎 fork。fork 的成本仍然按 §2 的实测数字保留在 M4，作为已定价的后备方案，不是默认路径。

---

## 1. 目标与非目标

**目标**
1. Kotlin 是 Godot 的一等脚本语言：能把 `.kt` 脚本挂到节点、重写 `_ready`/`_process`、暴露 `@Export` 属性到检查器、连接信号、在编辑器里补全和调试。
2. 游戏逻辑用 Kotlin 写，编译产物是 ARM64 原生码（不是 JVM、不是 IL+解释器）。
3. macOS → Android 真机 → iOS 真机三端可导出。
4. 全程只依赖官方 MIT 头文件与 JSON，不引入无授权代码。

**非目标（本阶段明确不做）**
- 不做 1069 个 Godot 类的完整自动生成（M2 只做语言骨架 + 手写样板，M3 之后按实际需要扩）。
- 不做 Kotlin 编译器插件/自定义语法（先用标准 Kotlin + 约定注解）。
- 不做"运行实例内换码"级别的热重载。重载分四级，且**不是严格递进关系**——必须分开记录两件事：**编辑器里的场景状态**（Inspector 值、节点树、未保存的编辑）与**运行中的游戏实例状态**（堆上的 Kotlin 对象、正在跑的游戏循环）。
  - R0 重启游戏（编辑器状态保留，运行状态丢弃）
  - R1 保留编辑器、不换进程地重跑（≈ R0 + 不必重开编辑器）
  - R2 保留编辑器场景状态（编辑现场不丢）
  - R3 保留运行中的游戏实例（换码不换局）
  四者依赖的机制完全不同，不许用一句"支持 reload"统称。**产品目标由本表逐行单独定级，不由 C# 实测数字自动决定**（见 §4 M2.0）。
- 不碰 PrivChat 项目（`privchat-godot/` 是 Godot 4.5 + C++ 的独立技术栈）。

---

## 2. 成本基线：C# 集成到底有多大 `[已验证]`

在本地 `godot/`（4.8.0-beta，commit `95c0fa5fe8`）实测：

| 项 | 量 | 说明 |
|---|---|---|
| `modules/mono` 总文件 | 416 | |
| 其中 C++/头文件 | 17,687 行 | 引擎侧胶水 |
| 其中 C# 源文件 | 314 个 / 58,021 行 | 托管侧 |
| `modules/mono/editor` | 213 个 `.cs` + 5 cpp/5 h，共 29,670 行 | 编辑器集成 |
| `modules/mono/glue` | 114 文件 / 1.7 MB，含 101 个生成的 `.cs` | `glider.py` 产物 |
| `csharp_script.cpp` 单文件 | 3,043 行 | ScriptInstance 生命周期核心 |
| `glue/runtime_interop.cpp` | 1,818 行 | unmanaged export |

语言接口本身的最小契约（不含任何 Kotlin 语义）：

| 接口 | 位置 | 虚函数 |
|---|---|---|
| `ScriptInstance` | `core/object/script_instance.h`（97 行） | 25 个，其中 **14 个纯虚** |
| `ScriptLanguage` | `core/object/script_language.h`（393 行，共 109 `virtual`） | 54 个 |
| `ScriptLanguageExtension` 暴露给扩展 | `extension_api.json` | 60 个（头文件里 51 个 `EXBIND` 宏） |
| `ScriptExtension` 暴露给扩展 | `extension_api.json` | 37 个 |
| `GDExtensionScriptInstanceInfo3` | 头文件 :663-691 | 26 个回调 |

**读法**：走 GDExtension 路线，需要实现的接口面是 60 + 37 + 26 = **123 个回调**，其中相当一部分（补全、profiling、global constants）可以先返回空实现。走 fork 路线，除同样 123 个之外还要维护 17,687 行 C++ 与引擎主干的持续合并。

---

## 3. 架构

```
游戏代码（Kotlin）
   │  标准 Kotlin 源码，@KtTool 注解标记可挂载类
   ▼
Kotlin 编译产物：libgodot_kotlin_binding.(dylib|so|a)
   ├── [L0] ABI 层    cinterop(gdextension_interface.h) → 运行时解析 proc
   ├── [L1] 绑定层    NativeHello / 类注册 / Variant 编组 / StableRef 生命周期
   ├── [L2] 语言层    KotlinScriptLanguage : ScriptLanguageExtension
   │                  KotlinScript : ScriptExtension
   │                  KotlinScriptInstance : ScriptInstanceInfo3(26 回调)
   └── [L3] 工具层    构建脚本、.kt 模板生成、global class 扫描
   ▼
Godot 4.8-beta2（官方发行版，未修改）
```

关键点：**游戏代码和绑定层在同一个 Kotlin/Native 二进制里**。这是和 C# 最大的结构差异——C# 是"引擎内宿主 + 程序集热加载"，Kotlin/Native 是 AOT，改代码必然重链接。M2 的 UX 目标不是消除这个差异（做不到），而是把它压到"一条 gradle 命令 + 编辑器 reload"。

### 3.1 L0/L1 已验证的 ABI 事实（M1 结论，不可回退）

详细行号见 `GDEXTENSION_ABI_4.8-BETA2.md`。此处只列影响架构的硬事实：

1. `[已验证]` `GDExtensionClassCreateInstance3` 必须返回**引擎 `Object*`**，不是扩展句柄（`core/object/class_db.cpp:531-560` 直接 `(Object*)create_instance3(...)`）。
2. `[已验证]` 引擎没有 proc 能发 `NOTIFICATION_POSTINITIALIZE`，绑定必须反射调用导出的 `Object.notification`（hash `4023243586`）自己补一发（`class_db.cpp:802-829` 的 `set_object_extension_instance` 不做 postinitialize）。
3. `[已验证]` `PROPERTY_USAGE_DEFAULT = 6`（4.x 里 STORAGE=1<<1、EDITOR=1<<2），不是 3.x 的 9。
4. `[已验证]` 4.8 没有 `string_del` / `variant_new_string`；析构 String 要走 `variant_get_ptr_destructor`。
5. `[已验证]` `staticCFunction` 只接受未绑定、无捕获的函数 → 所有引擎回调必须是顶层函数。
6. `[已验证]` 4.7.2 → 4.8 的 12 行头文件差异里，`GDExtensionInterfaceObjectSetScriptInstance` 从 `...DataPtr` 改成 `...ScriptInstancePtr`。在 M1（纯类注册）无关，**在 M2（ScriptInstance）直接相关**，proc 名相同但 typedef 变了。此为历史差异证据；现行策略只按当前目标版本生成 cinterop，不增加 4.7.2 兼容实现。
7. `[已验证]` `string_name_new_with_latin1_chars` 的 `p_is_static=true` 让 StringName **直接复用**传入缓冲区而不拷贝，并要求该缓冲区存活到整个应用结束、且禁止调用析构（头文件 :1978-1983，原文 "can easily introduce undefined behavior... In case of doubt, set it to false"）。绑定早期传的是 `memScoped` 临时缓冲 + `1u`，属于文档级 UB；现已改为 `0u`（引擎拷贝），释放走 `variant_get_ptr_destructor(VARIANT_TYPE_STRING_NAME)`——4.8 **没有** `string_name_destroy` proc（grep 全头文件只有 3 个 `string_name_new_*`）。
8. `[已验证]` `GDExtensionPropertyInfo.hint_string` 是 **`GDExtensionStringPtr`（Godot String）**，而 `class_name` 才是 `GDExtensionStringNamePtr`（头文件 :208-217）。两个类型都是不透明指针，cinterop 拦不住混用；早期代码把 StringName 地址填进 `hint_string`，已在四处调用点（`ClassRegistration` ×2、`NativeHello`、`Phase1B` 属性表）统一改为进程级常驻的空 `String`。
9. `[已验证]` **类的"editor/runtime 分类"取决于注册时机，不取决于我们传的 flag**：在 `initialize` 回调之外注册，tools 构建会把类打成 `API_EDITOR_EXTENSION`，游戏里 `new()` 直接失败（详见 §4 M1B 的 B7）。
10. `[已验证]` 4.8 没有 `classdb_*` 之外的类生命周期保障：`ClassDB::unregister_extension_class` 会 `classes.erase()` 并把 `gdtype` 故意泄漏到退出（`class_db.cpp:2005-2016`，注释 "Leak the GDType until exit so potential consumers don't have dangling pointers"）。反注册本身实测安全（B7），但**不可逆地丢掉可实例化性**。

### 3.2 一次外部代码审查的复核结果（2026-10-31）

外部审查（GPT）对当时代码提出四条，逐条核对：

| 主张 | 核对结论 | 处置 |
|---|---|---|
| `makeStringName` 用 `memScoped` 临时缓冲配 `p_is_static=true` | **成立**，且是头文件明文禁止的 UB（§3.1 第 7 条） | 已修，M1B 重跑全绿 |
| `NativeHello.kt:84` 给 `hint_string` 传 StringName 地址 | **成立**，且同样存在于 `ClassRegistration`/`Phase1B`，共 4 处（§3.1 第 8 条） | 已修 |
| "`nativeHeap` 分配未见完整释放路径；`StringNameRef.release()` 不调析构" | **成立**（`release()` 只 free 外层句柄） | 已修：析构补上；每个方法注册的 name/scratch/result/arg-name/PropertyInfo/MethodInfo/userdata 都登记到 `NativeMethodRegistration`，`unregisterNativeClass` 统一释放。新增 B7 专门跑这条释放路径 |
| "56 字节不能证明 K/N 无泄漏，`OS.get_static_memory_usage()` 覆盖不到 K/N GC 堆" | **成立，方法学批评正确**。M1B 因此改为同时读进程内存 + `GC.lastGCInfo.rootSet.stableReferences` + 三类 create/free 计数（见 §4 B6） | 已按此口径重测 |
| "已记录的 editor 退出崩溃要追" | 补反注册后 8/8 rc=0；根因仍标 `[未证实]` | 已复核 |
| "内置模块不必以 Mono 1.77 万行为下限" | **同意**。§2 的数字是"复杂度参照"，不是工时下限；已在 §2 口径上补注 | 见 §2 |
| "V2 里'一条 Gradle 命令 + 编辑器 reload'应先标待验证" | **成立，且现在被 B7 实测否证**：类级重注册不可用。M2 的 reload 必须是**脚本实例级**或**整库卸载/重启**，不能是"重注册类" | 已写进 §4 M2 与 §6.1 |

---

## 4. 里程碑

### M1 — ABI 打通 `[已完成 2026-10-31]`

验收标准：真机 Godot 4.8-beta2 里 `NativeHello.new().hello()` 返回 `Hello from Kotlin/Native`。

实测证据（`logs/`）：
- `[已验证]` `nm -gU` 导出 `_game_library_init`，产物 `libgodot_kotlin_binding.dylib` 1,462,752 字节，`Mach-O 64-bit dynamically linked shared library arm64`。
- `[已验证]` headless 运行：`PHASE1_CLASS_REGISTERED=true` / `PHASE1_INSTANCE_CLASS=NativeHello` / `PHASE1_HELLO=Hello from Kotlin/Native` / `PHASE1_HELLO_TYPE=4 (STRING=4)` / `PHASE1_HAS_METHOD=true` / `PHASE1_CALL_VARIANT` 一致。
- `[已验证]` 窗口模式（OpenGL 4.1 Metal - 91.7 / Apple M3 Max）同样全绿；渲染帧存为 `logs/phase1-render.png`，画面实际显示 "Hello from Kotlin/Native"。
- `[已验证]` 压力：20,000 个实例批量 create→call→free（`TOTAL_LEN=480000`，长度精确等于 20000×24，说明每个实例都真实返回了正确字符串）；50,000 次 create/free 抖动后 `OS.get_static_memory_usage()` delta = **56 字节**（headless）/ **320 字节**（窗口）。
- `[已验证]` 泄漏检测有效：驱动脚本漏写一次 `obj.free()` 时引擎报 `1 ObjectDB instance was leaked at exit`，补上 `free()` 后归零——说明回调链在销毁路径上确实被引擎走到。
- `[已验证]` 一次性构建产物可复现：cinterop / compile / link 三段日志带 `exit=N elapsed=Ns`。

一个**未归因**的观测，记录以免被后续当成"已解决"：初次导入 + `--editor --quit` 期间出现过 2 次 SIGSEGV（当时 `main.gd` 带语法错误）。修掉脚本错误后，带扩展的 editor-quit 连跑 8 次 0 崩溃；无扩展对照 8 次 0 崩溃。相关性指向"脚本解析失败 + 编辑器退出"，**未证实**，M1B 的生命周期用例专门覆盖它。

> M1B 复核 `[已验证 2026-10-31]`：补上 `classdb_unregister_extension_class` 反注册后，`--editor --quit` 连跑 **8 次全部 rc=0，0 崩溃**，且 `logs/editor-pass-{1..8}.log` 里 `still registered` 与 `ObjectDB instance` 两条告警**各 0 次**。上述 SIGSEGV 不再复现，归因仍保留为"脚本解析失败 + 编辑器退出"的相关性，不升级为结论。

### M1B — 证明架构成立，而不只是"加载成功" `[已完成 2026-10-31]`

用户明确要求不把首次加载当架构验证。六项，每项都要真机日志：

| # | 用例 | 通过判据 | 风险 | 实测（`logs/phase1b-run-4.log`，exit=0，failures=0） |
|---|---|---|---|---|
| B1 | `Node2D` 子类：创建、`add_child`、`free` | `_ready` 触发顺序正确；无 ObjectDB 泄漏 | 中 | 通知序列 `0,18,32,31,10,2010,27,13`——`0`(POSTINITIALIZE) < `10`(ENTER_TREE) < `13`(READY)；`get_class()="NativeNode2D"`、`is Node2D=true`；退出无 ObjectDB 告警 |
| B2 | `RefCounted` 子类 | 引擎 refcount 与 K/N `StableRef` 不双持；循环不崩 | **高** | `IS_REF_COUNTED=true`，`get_reference_count()=1`；`bump()`×3 → `value()=3`；置 null 后 `freed` delta=**1**；`reference/unreference` 回调计数 10/11。**K/N 侧完全不参与 refcount**，无双重所有权 |
| B3 | `Sprite2D` 属性读写 + 方法调用 | 属性往返一致，检查器可见 | 低 | 扩展自有 `label = "kotlin-owned"` 往返一致、`has_label()=true`；继承属性 `frame=5 / position=(30,40) / centered=false` 走引擎 setter 未被拦截；`label` 出现在 `get_property_list()` |
| B4 | Signal：Godot → Kotlin 回调 | 连接、发射、断开后不野指针 | 中高 | `SceneTree.process_frame` 6 帧 → `hits=6`；`disconnect` 后再等 4 帧 → `hits=0`；`Timer.timeout`（另一条引擎发射路径）→ `hits=1` |
| B5 | 生命周期：`_ready`/`_process`/销毁 | 帧回调计数单调；节点 free 后不再收到 `_process` | 中 | 6 帧 `ticks=6`；`remove_child` 后日志 `30,2000,17×6,11,33,19` 含 `11`(EXIT_TREE)；重新 `add_child` 后 `ticks 6→10`（恢复） |
| B6 | 压力：create/free 混合三类 | 无崩溃、内存有界、ObjectDB 泄漏 0 | 中 | 3 批 ×6000 = **18,000 实例**：`NODES 6000/6000`、`SPRITES 6000/6000`、`COUNTERS 6000/6000`（created/freed 精确相等）；进程内存 delta 第 1 批 **1,299,308 B**、第 2 批 **0**、第 3 批 **0**；显式 `GC.collect()` 后 K/N root set `stableReferences 3 → 3`（**delta=0**），`markedCount=73` |

**判据结论**：
- `[已验证]` B2 通过，**不需要任何 K/N 侧 GC 暂停协调**——refcount 全权在引擎，扩展的 `reference/unreference` 只是观察。§6.2 的 fork 触发条件**未成立**。
- `[已验证]` B4 的 connect→emit→disconnect 全链路无野指针，断开后回调归零。
- `[已验证]` 上一轮遗留的 "+1,356,364 字节到底是 K/N GC 滞后还是真泄漏"已有答案：三批同构压力下第 2、3 批进程内存 **0 增长**，`stableReferences` 在完整 GC 后仍是 **3**，存活对象 **73** 个 → 那 1.3 MB 是**一次性分配器扩容（arena/容量），不是泄漏**。
- `[部分验证]` 需要如实记录的测量缺陷：`gc_heap_bytes` 在批间三次读数完全相同（`6029312`），因为 `GC.lastGCInfo` 只在**周期结束后**刷新，批间没有强制周期 → 那三个数只是同一次采样的复读，不能当作"堆在批间稳定"的证据。真正的证据是 `stableReferences` delta 和第 2/3 批的进程内存 delta。
- `[已验证]` 生命周期反注册：`classdb_unregister_extension_class` 必须在 deinitialize 里调用，否则退出时报 `Extension class 'NativeNode2D' is still registered at exit`（本轮已消除）。

**B7 — 追加用例（不属于原六项判据）**：因为反注册现在真的会释放 nativeHeap/StringName 存储，而这条释放路径原本只在进程退出时跑一次、错了也看不见，所以加了一个进程内 `unregister → 读 ClassDB → register` 的探针，探针方法挂在永不反注册的 `NativeHello` 上。

| 时刻 | `ClassDB.class_exists("NativeNode2D")` | `ClassDB.can_instantiate(...)` |
|---|---|---|
| 反注册前 | true | true |
| `phase1b_unregister()` 后 | **false** | false |
| `phase1b_register()` 后 | **true** | **false** |

- `[已验证]` 释放路径本身安全：反注册后 `class_exists` 变 false、无崩溃、无 ObjectDB 泄漏告警、exit=0，说明引擎没有留着我们释放的指针。
- `[已验证现象]` **重注册后类重新出现在 ClassDB，但不可实例化**（`Cannot get class` → `can only be instantiated by editor` → `not instantiable`）。
- `[机制已定位，源码版本有偏差]` 根因不在"重注册"本身，而在**注册的时机**。本地 `../godot` checkout（`4.7-stable-3417-g95c0fa5fe8`，不是完全同一棵树，结论按 4.8-beta2 行为实测反推）里：
  - `core/object/class_db.cpp:1967` — `c.api = p_extension->editor_class ? API_EDITOR_EXTENSION : API_EXTENSION;`
  - `core/extension/gdextension.cpp:513` — `extension->gdextension.editor_class = self->level_initialized == INITIALIZATION_LEVEL_EDITOR;`（即 **editor 与否取自注册那一刻的初始化层级，不是我们传的 `is_exposed`/`is_runtime`**）
  - `main/main.cpp:797-800` — tools 构建的 `Main::setup()` 无条件跑到 `initialize_extensions(INITIALIZATION_LEVEL_EDITOR)`，所以**用编辑器二进制跑游戏时 `level_initialized` 停在 EDITOR**；此时任何后注册的类都会被打成 editor-only
  - 层级顺序取自我们自带的 4.8-beta2 头文件（`:52-56`）：CORE=0 < SERVERS=1 < SCENE=2 < **EDITOR=3**
  - `class_db.cpp:589-591` 的 `(ti->api == API_EDITOR || API_EDITOR_EXTENSION) && !Engine::is_editor_hint()` 正是那句报错
  - 推论：**类注册只应在 `initialize` 回调内完成**。延后注册的分类由"当时恰好处在哪个层级"决定，与扩展自己的意图无关。
- `[已验证]` 这条直接否证了"编辑器内重载 = 重新注册类"的设想。M2 的 reload 只能是**脚本实例级**（`ScriptLanguageExtension::_reload_scripts` 是 GDVIRTUAL2_REQUIRED，`script_language_extension.h:686-688` 确实转发给扩展；`ScriptExtension::_editor_can_reload_from_file` 也在导出面里）或**整库卸载 + 重启**（`gdextension.h:46 bool reloadable = false`、`:132 editor_can_reload_from_file() { return false; } // Reloading is handled in a special way.`、`gdextension_manager.cpp:176` 对 `!is_reloadable()` 直接报错）。§8 的"一条 Gradle 命令 + reload"降级为待验证目标。

### M2.0 — C# 参考基线测量 `[独立推进，不阻塞 M2]`

"对标 C#"目前没有数字。要在**同一台机器、同一个 4.8-beta2 版本**上用官方 C# 发行包把 M2 的 7 项逐条跑一遍。但定位要说清楚：

- **这是参考基线，不是产品目标。**"C# 实测做到 X 级"不自动等于"Kotlin 要求做到 X 级"。两处**分开记录**：`C# 现状（实测）` 与 `本项目要求（决策）`，后者可以高于前者（比如要求 R2 保留编辑现场，即使 C# 只到 R1），也可以低于前者（比如放弃运行实例内换码）。把基线数字当承诺是机械对标。
- **缺 C# 环境不阻塞 M2。**虚方法分派、语言注册、脚本资源与实例生命周期都不依赖它，照常推进（外部复核已确认这点）。唯一需要提前的是 **M2-F 源码断点**：它不该排在最后，应作为一个独立小 spike 尽早做，否则工具链满足不了体验要求时要到 M2 末尾才发现。
- 需要的工具链（本机当前**都没有**，`which dotnet` / mono 版 Godot 均无）：`Godot_v4.8-beta2_mono_macos*.zip`（**资产文件名待确认**，从 4.8-beta2 release 页面取带 `mono` 的那个）+ .NET SDK（`brew install dotnet` 或官方 installer，遵守"不用 sudo 改系统"约束）。标准（非 mono）构建**不含** C#，所以现在这个 `tools/Godot.app` 不能当基线。
- 产出格式：7 行表，每行 `C# 现状 [实测/文档]` + `本项目要求` + 差距说明。

### M2 — Kotlin 的 C# 级完整开发流程（载体不设限，按归因决策）

交付形态仍优先 GDExtension：`KotlinScriptLanguage`（`ScriptLanguageExtension`，60 方法，先实现 ~15 个关键：`get_name`/`get_type`/`get_extension`/`init`/`finish`/`validate`/`create_script`/`get_recognized_extensions`/`frame`/`thread_enter`/`thread_exit`/`get_global_class_name`/`handles_global_class_type`/`debug_get_stack_level_count`/`debug_get_error`）+ `KotlinScript`（`ScriptExtension`，37 方法，关键：`can_instantiate`/`instance_create`/`get_instance_base_type`/`has_method`/`get_method_info`/`get_script_method_list`/`get_script_property_list`/`is_tool`/`reload`）+ `ScriptInstanceInfo3` 26 回调。**但交付标准是下表的 7 项流程，不是"能挂载"。**每一项卡住时按 §6.4 三分类归因，只有第三类（引擎接口缺口）才允许申请**窄范围引擎补丁**，不默认升级到 M4 完整模块。

| # | 流程项 | 验收要求 | 依赖的机制 | 当前状态 |
|---|---|---|---|---|
| M2-A | 语言与 API | `Player.kt : Node2D()`，标准 Kotlin、类型安全成员访问、`override fun _ready()`；不需要手写 C 胶水 | `ScriptInstanceInfo3.has_method`/`call` + 手写少量 API | **派发层 + 生命周期 + 错误分支已通** `[spike 1 语言注册]` `[spike 2 脚本实例]` `[spike 3 2026-11-01 按实例查 Kotlin 方法表]` `[spike 5 2026-11-01 Script 强引用 + 四类真实错误分支]`：方法名只存在于 Kotlin 侧的 `Player` 表里（C 回调只做查表+调用），引擎进树时经 `GDVIRTUAL_CALL(_ready)` → `has_method`/`call_func` **自己**命中 `Player` 的 `_ready` override，两个实例各持独立状态、int 参数跨边界正确累积（`logs/spike3-phase1e.log`，S3-a…S3-i 全绿）。spike 5 又补上两条 M2-A 判据需要的性质：每个脚本实例持有**有效的** Script 强引用（外部引用全丢后两个节点照常工作，最后一个实例销毁才释放）+ 四类错误调用真的经引擎产出正确诊断且不改实例状态（`logs/spike5-phase1h.log`，H-a…H-f 全绿；回归 14/14 exit=0，`logs/spike5-regression-*.log`）。**M2-A 仍未完成的不是派发，而是"表从哪来"**：现在表是手写的 8 条 `ScriptMethod` + 1 条 `ScriptSignal`，要靠 M2-B 的属性通路（`[已完成]`，见下一行）和"从 `.kt` 源码到 Kotlin 类"的编译/导入通路把真实 Kotlin 类填进来；`[已验证 2026-11-01 spike 6]` 这条路**只能走构建期生成**——K/N 的反射枚举面根本没编译进来（`KClass.members`/`functions`/`properties`/`annotations`、`KCallable.call` 全部 unresolved，见 §6.4 记录区与 `logs/spike6-ktprobe-compile-errors.log`），而 callable reference 的 `.name`/`.returnType`/经值调用/基类引用配派生接收者全部实测可用（`logs/spike6-ktprobe-reflection.log`）⇒ 生成器能吐出一张"名字不会与它所调用的方法漂移"的表，且**派发层不用改**；细节见本节末尾的 spike 6 结论块；`@Export` 属性与信号/方法列表都已由 M2-B 实测通过（`[已验证@M2-B 收尾]`，见下一行），这一行剩下的是**两件大件、不是收尾杂项**（§0.4 第 2 条）：**①表来源（#17，含生成器与八条判据，见 §8 6.8 末段）；②类型安全成员访问**（`node.kotlin_ping()` 这种静态语法，需要语言侧的编译期表面，与生成器同级工作量） |
| M2-B | 场景集成 | 脚本挂到 `Node2D`；Inspector 显示 `@Export var speed: Float`；改值→保存→重开场景，值正确恢复；信号能在 Connections 面板选到 Kotlin 方法 | `ScriptInstanceInfo3` 的 `get_property_list` + `set`/`get` + `validate_property` + `property_can_revert`/`property_get_revert`（`get_property_type` 与 `get_property_state` **实测无需实现**，理由见下）；方法/信号列表走 `get_method_list_func` + `Script` 侧的 `_get_script_signal_list`/`_has_script_signal`/`_get_script_method_list`（`[已验证@M2-B 收尾 2026-11-01]`，见本节末尾）：**属性半区与信号/方法半区都已完成并实测** `[M2-B 2026-11-01 属性通路]`。`@Export var speed: Float` 的目标语义由 binding 侧手写的 `ScriptProperty("speed", FLOAT, hint=RANGE, hint_string="0.0,20.0,0.1")` + `ScriptProperty("lives", INT)` 承载，四条引擎事实支撑了整套写法（逐条出处见 `docs/M2_SCRIPT_LANGUAGE_ABI.md` §5 表 #1/#2/#3/#13）：**脚本优先于 ClassDB**（`Object::set` [object.cpp:203-209](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L203)）⇒ 未声明的名字必须回 false，实测 `position` 仍能移动节点；**属性/调用返回槽是引擎自己的活对象、到达时是 NIL**（`Object::get` 与 `ScriptInstanceExtension::callp` 都声明 `Variant ret;` 再交下来：[object.cpp:271-275](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L271)、[script_language_extension.h:949-953](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L949)；`Variant()` 虽然是空体（[variant.h:874](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.h#L874)），成员声明带着默认初始化器 `Type type = NIL;`（[variant.h:168](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.h#L168)）⇒ **空体不等于未初始化**）⇒ 不写就是回 NIL、良定义；写是往活对象上就地构造，**只在它当前是 NIL 时安全**（4.8-beta2 无 `variant_assign`）。~~同一条规则曾记作"查出 `call_func` 一处既有 UB"~~ `[归因已于 2026-11-01 撤回，见本节末尾的"返回槽初始化契约更正"]`；错误分支与 `returnVoid()` 一律写 NIL 的改动**保留**，理由换成"让每条分支的返回值显式"，不再是"避免 UB"；**列表所有权是"引擎先拷贝再 free"**（[script_language_extension.h:815-836](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L815)）⇒ 按类常驻一张 `PropertyInfoTable`、`free_property_list_func` 只计数是合法的；**"可存盘"只是列表上的 usage 位**（`SceneState::pack` [packed_scene.cpp:942-963](file:///Users/brian/projects/MMORPG/godot/scene/resources/packed_scene.cpp#L942)）。实测结果（`logs/m2b-phase1i.log`，I-a…I-h `failures=0`，dylib `230c38b5…`）：引擎读回的元数据是 `type=3 hint=1 hint_string="0.0,20.0,0.1" usage=6`，列表顺序 `script=55 speed=57`（所以实例化时脚本先挂、属性后设，存盘才重放得回来），两实例各读各写互不干扰、`a["speed"]` 下标通道同样可达，写 `"fast"` 被拒且不改值，revert 对是 `speed→1.0`/`lives→3` 且不随当前值移动；**改值→保存→重开=恢复**：`PackedScene.pack` + `ResourceSaver.save` 写出的文本含 `speed = 12.5`/`lives = 7`，重新加载后引擎侧与 `kotlin_state` 双侧都是 `12.5/7`，手写的 `res://scene/phase1i_player.tscn`（`4.25`/`11`）也灌得进 Kotlin 对象。**Inspector 半区量到了编辑器进程**（headless `--editor` 里启用一个 `EditorPlugin`，`logs/m2b-editor-probe.log`）：`.kt` 在编辑器里同样加载成 `KotlinScript`，`get_property_list` 被问 60 次、读写与 revert 全部命中，且 `EditorInspector` 为该实例建出的行是 `["speed", "lives", "position", "rotation", …]`——前两行就是我们的脚本属性（`is_visible_in_tree()` 是硬门槛，[editor_inspector.cpp:4415-4418](file:///Users/brian/projects/MMORPG/godot/editor/inspector/editor_inspector.cpp#L4415)，所以要挂到 `EditorInterface.get_base_control()` 下才是真的建行而不是空转）。**三处与原计划的差别，都是实测推翻推断**：①`get_property_state_func` **留 NULL** 也能存盘，因为引擎默认实现就是"走我们的 list + 调我们的 get"（[script_instance.cpp:61-72](file:///Users/brian/projects/MMORPG/godot/core/object/script_instance.cpp#L61)），自己再实现只会多一处出错点；②`get_property_type_func` 在游戏进程**零调用**（唯一入口 `Object::get_static_property_type` 没做脚本绑定），真正的消费者是动画轨道编辑器（[animation_track_editor.cpp:2879](file:///Users/brian/projects/MMORPG/godot/editor/animation/animation_track_editor.cpp#L2879)/[:7837](file:///Users/brian/projects/MMORPG/godot/editor/animation/animation_track_editor.cpp#L7837)），验收挪到动画路径；③`validate_property` **不是编辑器专属**（一次游戏运行 312 次、编辑器进程 3172 次），而且引擎交来的栈结构其 `name`/`hint_string` 指向引擎自己的局部量（[script_language_extension.h:859-877](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L859)）⇒ 契约是"只看不改"，判据用"与未挂脚本的同名节点逐字段比对 `position` 条目"而不是写死期望值（第一版写死 `PROPERTY_HINT_NONE` 就红了：`Node2D` 注册的是 `PROPERTY_HINT_RANGE`，[node_2d.cpp:504](file:///Users/brian/projects/MMORPG/godot/scene/2d/node_2d.cpp#L504)）。**这一行的信号半区已收尾** `[已验证@M2-B 收尾 2026-11-01]`：本批开工时"方法/信号列表要构造 `Array`/`Dictionary` Variant"这句推断**被源码与实测同时推翻**——`get_method_list_func` 交回的是 `GDExtensionMethodInfo` **C 结构体数组**（和属性表同一套所有权，按类常驻 + free 只计数），只有 `_get_script_signal_list`/`_get_script_method_list` 这两条 `Script` 侧 `GDVIRTUAL0RC_REQUIRED` 才需要往引擎给的**活 `Array`** 里追加 `Dictionary`；4.8-beta2 不导出 array 的 append/size/new proc，但 `variant_construct` + `variant_set_keyed` + `variant_call("append")` 足够写出（`container_fail=0`）。Kotlin 侧的信号承载就是 `ScriptClass.signals`（`ScriptSignal("kotlin_damaged", [ScriptArg("amount", INT)])`），与 `playerScriptClass` 里手写的 `player.kt` 镜像一一对应。判据取的是连接面板自己的三条读数（细节与出处见本节末尾"M2-B 收尾实测结论"，`logs/m2bj-phase1j.log` J-a…J-e `failures=0`，`method_list=1 method_free=1 signal_list=2 signal_appended=2 has_signal=7 has_signal_true=5 script_methods_appended=8 container_fail=0`）。**唯一未取的实证是面板 widget 的渲染**：headless 编辑器会话里 `method_list=0`/`signal_list=0`（连接面板没有被构造过），所以"在 GUI 里看得见、点得中"这条仍是 `[假设]`，**要用一次真实 GUI 核对取到实证才算闭合**（§0.4 第 3 条：不设"约一分钟"这种估时，§8 第 18 项）；数据通路本身已验证。**上一批记在 M2-C 的那批引擎虚方法名同批关掉**：`_enter_tree`/`_exit_tree`/`_get_property_warning`/`_is_read_only` 现在都是真的方法表条目，编辑器直方图里 `_get_property_warning:29`/`_is_read_only:1` 从 `miss_names` 消失、`_is_read_only` 进 `hits`，`err_invalid_method 99→69`。另记一条**尚未实现的语义差（策略已定，见 §0.4 第 7 条）**：属性写入目前只做精确类型匹配，而 `GDScriptInstance::set` 会用 `variant_construct` 做强制转换（[gdscript.cpp:1555-1579](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript.cpp#L1555)），`set("speed", 5)` 在 GDScript 里成功、在我们这里回 false。**目标语义是"受控转换"而不是照抄 GDScript**：`speed: Float` 接受引擎侧 INT `5` 并转成 `5.0`；非法字符串、**越界值**（`hint_string="0.0,20.0,0.1"` 就该挡住）、以及不支持的转换一律明确拒绝。只"调用 `variant_construct`"不算完成这条策略，也**不取消** Kotlin 侧的静态类型约束。落地时翻 `phase1i.gd` 的 I-c 两条断言并补拒绝用例，属实现工作（一类欠债），不再是开放决定。**没有一条属于 §6.4 第三类**：本轮全部限制都是我方实现与实测判据问题，接口缺口清单长度不变 |
| M2-C | 对象生命周期与所有权 | 脚本实例 + 节点双向引用成环时不泄漏、不早释放；信号闭包捕获对象后仍安全 | `ScriptInstanceInfo3.notification` + refcount 回调 + `StableRef` 归属 | **部分开始** `[已验证 2026-11-01 spike 5]`：实例→Script 这一向的所有权已实测（每实例持一条 `RefCounted` 引用，创建失败回滚、`free_func` 归还、最后一个实例才 destroy；`ref_take_fail=0`、`ref_bind_fail=0`、`script_refs_held` 2→1→0）。**注意扩展侧没有"持有一条 Ref"的 proc**，合规路线是 ClassDB 绑定的 `RefCounted.reference()/unreference()`（compat hash `2240911060`），且 `unreference()` 回 true 必须同处 `object_destroy`。环测试仍未开始，但**spike 2 已给出落点**：refcount 钩子只对 **RefCounted 宿主**存在（`ref_counted.cpp:80`/`:97-101`），所以环测试必须以 `RefCounted` 宿主为对象（S2-g 那条路径就是最小复现台）；`refcount_decremented` 必须返回 `true`，否则宿主永不释放。**M1B 的 B2 不覆盖环与闭包**（§0.3 第 3 条）。**M2-B 收尾批转来的四条**（归属见 §4 该批结论第 7 条）：`Signal`/`Callable` 的属性通道（`node.kotlin_damaged` 这种写法，GDScript 靠 `gdscript.cpp:1671-1677` 的 `get` 特殊分支，4.8 又不绑定 `Object.get_signal`）、`_get_script_property_list`、`_get_property_default_value`/`_has_property_default_value`、`get_method_argument_count_func` —— 前三条的消费者都在编辑器/场景差异路径；`get_method_argument_count_func` 目前是 `null`（引擎走 `ScriptInstanceExtension` 的默认分支回 `r_is_valid=false`），**它的调用频率没有计数器，属未测**，不要当成已验证的零调用。四条都不挡本批主流程 |
| M2-D | 构建流程 | 编辑器内一键构建；编译错误定位到 `.kt` 文件与行号（不是只报"脚本无效"） | `validate`/`compile` + K/N 编译输出解析；可能需要编辑器侧补丁（第三类候选） | 未开始 |
| M2-E | 日常迭代 | 改 Kotlin 代码 → 重新构建 → 再次运行，执行的是新代码，**无须手动复制 dylib** | 构建产物路径固定 + R1 级重载 | 未开始。手动复制 dylib 是当前已知痛点（§5 坑 5） |
| M2-F | 调试 | Kotlin 源码断点、调用栈、变量查看，并写清支持范围（能到哪些帧、哪些类型不能看） | `EditorAdapter` 的 `debug_*` 转发 + K/N 调试信息（DWARF/LLDB） | **探针已完成** `[已验证 2026-11-01]`，判据"Godot 加载的 dylib 内，Kotlin 回调能命中源码断点，并查看实际业务变量"**部分成立**：断点与调用栈 ✅、基元业务值 ✅、**对象字段级展开 ❌**。十条读数（含"仍未开始"的第 10 条）、支持范围与三条前置条件见本节末尾"M2-F 源码断点探针实测结论"（`logs/m2f-f1…f8`）。归因：核心限制是 **§6.4 二类**（K/N 的 DWARF 只前向声明 `ObjHeader`、无表达式求值），另有两条**环境**前置（官方引擎签名拒绝 attach；CommandLineTools 的 debugserver 不能暂停进程）——**无一条授权引擎补丁**。仍**未开始**的是 Godot 侧的集成：`EditorAdapter` 的 `debug_*` 转发（引擎内调试器协议，与本机 LLDB 是两条路）与 `get_owner_func`/`Ref<Script>` 入参读取这两项此前挪到本行的可观测性缺口 |
| M2-G | 发布 | 同一份业务代码在 Android 真机 + iPhone 真机跑通最小场景；Release 构建 + 崩溃符号化 | `@CName` 符号一致 + apple_embedded 静态路径 | **移动端最小验证已从"排在 M2 之后"改成并行早做**（§8 第 5bis 条：先产出 `androidNativeArm64` 的 `.so` 并在真机加载一跳——至今**未产出过任何非 macOS 产物**）。**本批新增一条已实测的发布物要求**：Darwin 上 K/N 的 DWARF 不在 dylib 里而在同名 `.dSYM` 里，所以"能调试的构建"必须把 `libgodot_kotlin_binding.dylib.dSYM` 与 dylib 一起放到引擎实际加载的目录（`[已验证]`：UUID 一致 + 同目录 ⇒ 断点可解析；缺一半都退化成只有函数名）——见 §4 末尾 M2-F 结论第 6 条与 §5 的 cp 步骤 |

**明确不做**：完整 API 自动生成（1069 类）、Kotlin 编译器插件、R3 级运行实例内换码。

`[已验证 2026-10-31]` M2 的 ABI 地基已查清并单独成文：**`docs/M2_SCRIPT_LANGUAGE_ABI.md`**。三条影响架构的结论：
1. C ABI **没有** `ScriptServer::register_language` proc；官方给扩展的通路是 scripting API 的 **`Engine.register_script_language(language: ScriptLanguage /*required*/)`**（compat hash `1850254898`，快照可查），转发到 [core_bind.cpp:2043](file:///Users/brian/projects/MMORPG/godot/core/core_bind.cpp#L2043)。所以语言注册是合法的 GDExtension 动作，**不构成第三类接口缺口**。
2. 全部扩展虚方法共用一个签名 `(*)(instance, const GDExtensionConstTypePtr* p_args, GDExtensionTypePtr r_ret)`（`gdextension_interface.h:244` + `make_virtuals.py:22-42`），且**无返回值时 `r_ret` 是 `nullptr`**。参数/返回值不是 Variant，而是 `PtrToArg<T>::EncodeT` 槽：`bool`→**1 字节**、32 位整数→**int64**、`float`→**double**、`Ref<T>`→**活的 C++ Ref 对象**（必须用 `ref_set_object` 写，直接写指针会导致引擎析构时提前释放）。
3. `ScriptExtension` 继承 `Script`，是 **RefCounted** ⇒ 脚本对象生命周期与 M1B 的 B2 同模型，M2-C 的环测试因此有明确的判据。

`[已验证 2026-10-31]` **spike 1 实测结论（语言注册闭环，四类证据齐）**。实现 [binding/src/nativeMain/kotlin/godot/binding/ScriptLanguage.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/ScriptLanguage.kt)，驱动 [test-project/scene/phase1c.gd](file:///Users/brian/projects/MMORPG/godot-kotlin/test-project/scene/phase1c.gd)，逐条验收与日志见 `docs/M2_SCRIPT_LANGUAGE_ABI.md` §4 第 1 项（`logs/spike1-run-3.log` = `PHASE1C_RESULT failures=0`；`logs/spike1-editor-{1..6}.log` = 6/6 exit=0；`logs/spike1-run-negative.log` = 错误路径回滚）。要点：

1. **不是"注册成功"，是"引擎消费了 Kotlin 产出的值"**：引擎按我们返回的字符串查重并改变了结论——同名字段翻转成 `KotlinAlt/ktx` 后，原本返回 `ERR_ALREADY_EXISTS(32)` 的第二次注册变成 `0`。引擎日志里那条 `A script language with extension 'kt' is already registered.` 中的 `'kt'` 就是从 Kotlin 取回的 String。
2. **非 scalar 返回槽是"已默认构造的活对象"**（`ZeroInitializer` 只清 scalar，`PtrToArg<String>::EncodeT = String`）⇒ 就地构造即合法，不需要不存在的 `string_operator_assign`；**推论**："不写槽"= 默认值（NIL/0/false/空），所以 required 虚方法可以用 no-op 注册消掉 `Required virtual method … must be overridden` 告警。这条定了 M2 所有返回对象的虚方法写法。
3. `EncodeT` 宽度**不能靠算**：`bool` 1 字节、32 位整数提升成 int64、内联结构体一律查快照 `builtin_class_sizes`（曾按"StringName 8/152 字节"猜错过一次，已把规则写进 §3.1）。
4. **生命周期顺序落实**：`ScriptLanguage` 不是 RefCounted，`ScriptServer::_languages[]` 存裸指针 ⇒ deinitialize 里先 `unregister_script_language` 再 `object_destroy`；引擎的 `finish_languages()`（main.cpp:5317）早于扩展的 SCENE deinitialize（main.cpp:5343），`_finish` 计数器印证了这个顺序。6 次编辑器起停无崩溃、无 `ObjectDB instances leaked`、无重复释放。
5. 类虚方法收到的 `p_instance` 就是我们 `object_set_instance` 传进去的 `StableRef` 地址（全程非空）⇒ **可以按实例存状态**，M2 的 `KotlinScript`/脚本实例都按这个模型写。
6. **新发现的硬缺口**（不影响 spike 1，**影响面已由 spike 2 定界为"只挡磁盘导入"**）：`ResourceFormatLoaderExtension` 不在 4.8-beta2 API 里、`ScriptLanguageExtension` 无 `_load`，加上 `PackedStringArray` 返回槽无法填充 ⇒ GDExtension 语言无法声明/加载 `.kt` 资源。已进 §6.4 记录区，**未定案、未开工补丁**。**`[已被 spike 4 推翻]`**：缺的只是 `ResourceFormatLoaderExtension` 这个 C++ 基类，而 4.8-beta2 把 `ResourceFormatLoader` **本身**注册成了可实例化的 RefCounted ClassDB 类 ⇒ 扩展派生它即可被引擎识别并加载 `Script`；三条依据里只剩 `PackedStringArray` 无法填充成立，且不挡主路径。见下面的 spike 4 实测结论第 1、2 条。

`[已验证 2026-11-01]` **spike 2 实测结论（脚本实例 + 绕过实验，M2-A 机制层判据达成）**。实现 [binding/src/nativeMain/kotlin/godot/binding/KotlinScript.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/KotlinScript.kt)，驱动 [test-project/scene/phase1d.gd](file:///Users/brian/projects/MMORPG/godot-kotlin/test-project/scene/phase1d.gd)，逐条对号见 `docs/M2_SCRIPT_LANGUAGE_ABI.md` §4 第 2 项（`logs/spike2-run-final.log` = `PHASE1D_RESULT failures=0`、`### EXIT_CODE=0`；`logs/spike2-phase1{,b,c}.log` 回归全绿；`logs/spike2-editor-{1..6}.log` 6/6 exit=0）。要点：

1. **`NOTIFICATION_READY(13)` 打进 Kotlin**：`node.set_script(script)` + `add_child()` 后 `ready=1`、`last_notification=13`；`has_method("kotlin_ping")` 与 `call("kotlin_ping")=="pong"` 证明值能双向跨。**这就是 §6.4 要求的"已尝试的绕过"，结论是成立** ⇒ 语言/实例机制不依赖 `ResourceLoader`，缺的只剩"从 `.kt` 文件加载"。
2. **`_instance_create` 返回的是裸指针**（`GDExtensionPtr<void>`，`script_language_extension.h:63-68`），引擎用 `script_instance_create3` 替我们造 `ScriptInstanceExtension` 并**只存 Info3 指针不拷贝** ⇒ 那张回调表必须是进程生命周期的 `nativeHeap` 副本。`Ref<T>` 迁移陷阱只属于 `Ref` 槽，`get_script_func` 同样是裸 `GDExtensionObjectPtr`（头文件 `:601`）。
3. **`ref_set_object` 写 `Ref<Script>` 返回槽已落地**（§3.2 的"落地未验证"取消）：`_get_base_script` 返回一个 Kotlin 自有的 `KotlinScript`，GDScript 读回后 `get_class()=="KotlinScript"` 且能直接调方法；base 自身再问 `get_base_script()` 得到 `null`（不写槽=空 `Ref`）⇒ 继承链可终止、不会自循环。读方向（`ref_get_object` 取 `Ref<Script>` 入参）**当时仍未验证**：`_inherits_script`/`_make_template` 是 GDVIRTUAL 但没有 ClassDB 绑定，GDScript 侧无入口。**`[spike 3 处置]`** 读方向已在 `Ref<Script>` **返回槽**上实测成立（`ref_empty=1 ref_hit=1`），入参读取确认在 4.8-beta2 无扩展可达入口 ⇒ 挪到 M2-F 热重载，见下面的 spike 3 结论第 4 条。
4. **宿主类型决定引用计数钩子的可达性**：`refcount_incremented/decremented` 只由 `RefCounted::reference()/unreference()` 调用（`ref_counted.cpp:80`/`:97-101`），`Node2D` 宿主永不触发；把同一脚本挂到 `RefCounted` 上丢弃即得 `ref_dec=1 instance_free=3`。**M2-C 的环测试必须以 RefCounted 宿主为对象**，`refcount_decremented` 返回 `true`（"可以死"）是唯一安全取值。
5. **`get_owner_func`/`get_language_func` 在主流程里计数为 0，但不能省**：`ScriptInstanceExtension::get_owner()` 的实现是"有 func 就调 func"（`script_language_extension.h:895-897`），而 `script_instance_create3` 不接收 owner 参数 ⇒ 基类 `owner` 永远为空，任何一方问所有权就必须走我们的回调。M2-B 的属性路径一定会问，钩子已先挂上。**`[已被 spike 3 推翻]`**：属性/Inspector 路径不问 owner，`ScriptInstance::get_owner()` 的引擎调用点只有 `remote_debugger.cpp:509`/`:613` ⇒ 这条可观测性归 M2-F，不再是 M2-B 的前置（见 spike 3 结论第 4 条）。
6. 生命周期闭合：驱动末尾 `created=2 freed=2 base_live=0 instance_create=3 instance_free=3 instance_create_fail=0 null_instance=0`；六个编辑器起停同为 `created=2 freed=2` 且 `instance_create=0`。**遗留一个 `[未解释]`**：编辑器启动时引擎额外实例化了一次 `KotlinScript`（`postinitialize=1`，紧随我们注册返回；调用方未查明），spike 2 里无害，但类数量到几百个后可能是启动成本，M2-B 前确认。

`[已验证 2026-11-01]` **spike 3 实测结论（按脚本实例查 Kotlin 方法表，M2-A 的语言语义半部分达成）**。方法表 [KotlinScriptMethods.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/KotlinScriptMethods.kt)，实例接线 [KotlinScript.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/KotlinScript.kt)，驱动 [test-project/scene/phase1e.gd](file:///Users/brian/projects/MMORPG/godot-kotlin/test-project/scene/phase1e.gd)，逐条对号见 `docs/M2_SCRIPT_LANGUAGE_ABI.md` §4 第 3 项（`logs/spike3-phase1e.log` = `PHASE1E_RESULT failures=0`、`### EXIT_CODE=0`；回归 `logs/spike3-phase1{,b,c,d}.log` 四条全绿；`logs/spike3-editor-{1..6}.log` 6/6 exit=0 且 0 条 ERROR；`logs/spike3-link-green.log`）。要点：

1. **"引擎自己派发 `_ready`，语言不该再派发一次"是本 spike 的架构结论** `[已验证@4.8-beta2 + 本地源码]`：`Node::_notification(NOTIFICATION_READY)` 末尾就是 `GDVIRTUAL_CALL(_ready)`（[node.cpp:279](file:///Users/brian/projects/MMORPG/godot/scene/main/node.cpp#L279)），而 `GDVIRTUAL_IS_OVERRIDDEN`/`GDVIRTUAL_CALL` 对扩展脚本对象第一步就是问 `ScriptInstance::has_method`（[make_virtuals.py:12-15](file:///Users/brian/projects/MMORPG/godot/core/object/make_virtuals.py#L12)）⇒ **只要方法表里声明了 `_ready`，引擎进树时自己就会调进 Kotlin**。第一版在 `notification_func` 里额外派发一次，实测每实例 `ready=2`；删掉后 `ready=1`、`hits=_ready:2`（两个实例各一次）。连带结论：`has_method` 对不存在的名字**必须回 false**——引擎按 `GDVIRTUAL_IS_OVERRIDDEN(_process/_physics_process/_unhandled_key_input)`（[node.cpp:268-276](file:///Users/brian/projects/MMORPG/godot/scene/main/node.cpp#L268)）决定是否让节点进帧循环，这也是 `has_method=15` 远多于驱动显式调用 3 次的原因（阴性探针，不是我们多调）。
2. **M2-A 的"不需要手写 C 胶水"这条现在有实测支撑**：`KotlinScript.kt` 里已经**没有任何脚本方法名字面量**，`has_method_func`/`call_func` 只做"拿 StringName 查表 → 反射式调用 Kotlin 函数"；表是数据（`ScriptClass(name, methods, newState)`），实例是对象（`PlayerObject` 继承 `ScriptObject`，`override fun _ready()` 真的被命中）。**仍未做的**：表目前手写 4 条，真实 Kotlin 类要由编译产物填进来。
3. **双实例独立状态 + 双读回通道一致** `[已验证]`：同一 `KotlinScript` 挂两个 `Node2D` ⇒ `instance_create=2 instances_alive=2`，各实例 `ready=1 tag=player-ready`；`node.call("kotlin_state")`（走 `call_func`）与 `script.instance_state(node.get_instance_id())`（走类级注册表，`object_get_instance_id`）字符串完全相等 ⇒ 派发命中的就是注册表里那个对象。`kotlin_bump(3)`→`"bumps=3"`、再 `(4)`→`"bumps=7"`、另一实例仍 `bumps=0` ⇒ `args[i]` 是 `const Variant*`、用 `get_variant_to_type_constructor(INT)` 取值（`arg_reads=6`）；4.8-beta2 **没有 `variant_assign`**，返回 Variant 一律就地构造在引擎给的 NIL 槽上。摘掉 B 后 A 的 `bumps=7` 不受影响、B 在注册表里读回 `missing`。
4. **§8 6.3 顺带要补的两项：一项改成可验证的形态，一项挪出 M2-B** `[已验证]`。①`ref_get_object`：**返回槽**上的先读后写实测成立（写前 `NULL` ⇒ `ref_empty=1`，写后指回同一对象 ⇒ `ref_hit=1`），读方向的 ABI 用法不再是 `[假设]`；**`Ref<Script>` 入参**在 4.8-beta2 没有扩展可达入口（`_inherits_script`/`_make_template`/`reload_from_file` 无 ClassDB 绑定；`_reload_tool_script` 的调用方只有 [script_language.cpp:203](file:///Users/brian/projects/MMORPG/godot/core/object/script_language.cpp#L203) 与 [script_editor_plugin.cpp:1499](file:///Users/brian/projects/MMORPG/godot/editor/script/script_editor_plugin.cpp#L1499)）⇒ 挂到 M2-F 热重载。②`get_owner_func`：`ScriptInstance::get_owner()` 的引擎调用点只有调试器两处（[remote_debugger.cpp:509](file:///Users/brian/projects/MMORPG/godot/core/debugger/remote_debugger.cpp#L509)/[:613](file:///Users/brian/projects/MMORPG/godot/core/debugger/remote_debugger.cpp#L613)），**属性/Inspector 路径不问 owner**（spike 2 结论第 5 条的推断作废，已在原处标注）⇒ 归 M2-F，不再是 M2-B 前置。
5. **一次真正的 ABI 用法错误（§6.4 第一类，已修）**：注册**带参数**的扩展类方法时 `arguments_metadata=NULL` 会在 `classdb_register_extension_class_method` 内部空指针解引用（[gdextension.cpp:211-215](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension.cpp#L211) 逐项读 `arguments_metadata[i]`，无 null 检查），第一次编辑器加载即 SIGSEGV。前 5 个 spike 注册的方法全无参数，所以这条一直潜伏；修法见 `docs/M2_SCRIPT_LANGUAGE_ABI.md` §3bis 末尾。**对后续的意义**：API 自动生成（1069 类）的绑定器必须默认生成 metadata 数组，否则第一次批量注册就崩。
6. 生命周期与安全边界：`null_instance=0 dispatch_error=0 instance_create_fail=0`，摘完两节点后 `instances_alive=0 instance_free=2`，退出 `created=2 freed=2 base_live=0`；六次编辑器起停 exit=0、日志里 0 条 ERROR（含 §6.4 观察项 `editor_help_remove_class` 仍为 0 次）。**§6.2 的 M4 触发条件 1/2/3 在 spike 3 后仍全部未成立。**

`[已验证 2026-11-01]` **spike 4 实测结论（第二级绕过：磁盘上的 `.kt` 变成真正的 `Script` 资源，§8 6.4 授权的那一步）**。驱动 [test-project/scene/phase1f.gd](file:///Users/brian/projects/MMORPG/godot-kotlin/test-project/scene/phase1f.gd)（loader 先用 **GDScript** 写，目的是先回答"这是引擎缺口还是我们的缺口"）与 [test-project/scene/phase1g.gd](file:///Users/brian/projects/MMORPG/godot-kotlin/test-project/scene/phase1g.gd)（同一路线换成 Kotlin 的 [KotlinFormatLoader.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/KotlinFormatLoader.kt)），逐条对号见 `docs/M2_SCRIPT_LANGUAGE_ABI.md` §4 第 4 项（`logs/spike4-phase1f.log`、`logs/spike4-phase1g.log` 两条 `failures=0` + `### EXIT_CODE=0`；`logs/spike4-editor-import{,-2}.log` 两次 `--editor --quit` exit=0、0 ERROR；`logs/spike4-link-green.log`）。要点：

1. **§6.1 的"`.kt` → `Script` 无通路"与 §6.4 记录区第一行的第三类候选一起作废** `[已验证@4.8-beta2 extension_api.json]`：4.8-beta2 把 `ResourceFormatLoader` **本身**注册成了可实例化的 RefCounted ClassDB 类（11 个 `_` 前缀虚方法，只有 `_load` required），`ResourceLoader.add_resource_format_loader()` 收的正是它 ⇒ 我们自己派生的 loader 会被引擎识别、被调用、并真的返回一个 `Script`。**GDScript 版与 Kotlin 版结果一致**，证明这条路本来就对扩展开着，不是 Kotlin 侧的运气。引擎的调用顺序实测为 `_handles_type` → `_get_recognized_extensions` → `_recognize_path` → `_exists` → `_get_resource_type` → `_recognize_path` → `_load`。
2. **绕开 `PackedStringArray` 不可写的具体手法**：路径识别走 `_recognize_path`（[core/io/resource_loader.cpp:64-67](file:///Users/brian/projects/MMORPG/godot/core/io/resource_loader.cpp#L64) 早退，不需要扩展列表），`_exists` 靠引擎默认实现 ⇒ 加载主路径完全不依赖那条缺口。**残余缺口的定性降级为"编辑器枚举可见性"**：`ResourceLoader.get_recognized_extensions_for_type("Script")` 里不会出现 `kt`，编辑器"按扩展名认领"那一层看不到 Kotlin；M2-B 的"从磁盘到 Script"不依赖它。**(a) 窄补丁与 (b) 改载体都不必开工**；若 M3 的"编辑器新建 `.kt`"确实需要非空 `PackedStringArray`，届时按 §6.4 规则 2 提的是**补 `packed_string_array` 的 new/append proc**（比补一个 loader 基类更小）。
3. **本轮第一次写出/读回字符串与 OBJECT**（`string_reads=3`、返回槽是 `Object`），也暴露两处真实缺陷（外部评审发现，均 §6.4 **第一类**，spike 5 修）：①`_load` 归还给引擎的对象带着 `classdb_construct_object3` 给的构造引用没人还 ⇒ 退出 `created=5 freed=3` + `ERROR: 1 resources still in use at exit`；②脚本实例只存 `Script` 的**裸指针**，而 4.8 的 `Object` 不替脚本保命 ⇒ 外部引用一丢，挂着的脚本先于节点死。

`[已验证 2026-11-01]` **spike 5 实测结论（评审修复：Script 强引用生命周期 + 真实错误分支 + loader 构造引用归还）**。实现 [RefCountBridge.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/RefCountBridge.kt)（`RefCounted` 方法绑定 + 跨线程延迟释放栈）+ [KotlinScript.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/KotlinScript.kt) + [KotlinScriptMethods.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/KotlinScriptMethods.kt)；驱动 [test-project/scene/phase1h.gd](file:///Users/brian/projects/MMORPG/godot-kotlin/test-project/scene/phase1h.gd)（H-a…H-f），逐条对号见 `docs/M2_SCRIPT_LANGUAGE_ABI.md` §4 第 5 项（`logs/spike5-phase1h.log` = `PHASE1H_RESULT failures=0` + `PHASE1H_OK`、`### EXIT_CODE=0`；回归 `logs/spike5-phase1{f,g}-regression.log` 全绿且 phase1g 的 `created=5 freed=3` 变 `created=5 freed=5`、**`ERROR: 1 resources still in use at exit` 消失**；`logs/spike5-editor-cycle.log` exit=0、0 ERROR）。要点：

1. **P1 的前提先被证实再被修** `[已验证@4.8-beta2 + 本地源码]`：`Object` 只存 `ScriptInstance *script_instance`（[core/object/object.h:451](file:///Users/brian/projects/MMORPG/godot/core/object/object.h#L451)），`set_script` 的 `Ref<Script>` 是局部量（[core/object/object.cpp:1050-1085](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L1050)）、`get_script()` 临时造一个（:1089）、`_predelete()` 直接 `memdelete(script_instance)`（:150）；`ResourceCache` 是**裸指针不保命**（[core/io/resource.h:197-200](file:///Users/brian/projects/MMORPG/godot/core/io/resource.h#L197)）⇒ `has_cached()` 为真不代表有人持有。GDScript 自己的实例就持 `Ref<GDScript> script`（[modules/gdscript/gdscript.h:350](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript.h#L350)），我们照同一模型改。**扩展侧没有"持有一条 Ref"的 proc**，合规路线是 ClassDB 绑定的 `RefCounted.reference()/unreference()`（compat hash `2240911060`）经 `classdb_get_method_bind` + `object_method_bind_ptrcall`，1 字节 bool 返回；`reference()` 对死对象回 false ⇒ 回滚，`unreference()` 回 true 才意味着"可以死"且必须同处 `object_destroy`。
2. **评审要求的三条补验全部实测**：挂两实例后释放所有外部脚本引用（`attached_script = null`），两节点仍能 `pong`、`get_script()` 仍是 `KotlinScript`、实例状态逐字节不变（`bumps=5 tag=player-ready`）；`b.set_script(null)` 只归还一条引用（`ref_release+1`、held 2→1、`ref_destroy=0`）；最后一个实例销毁才 `script_refs_destroyed=2`、held=0、`instances_alive=0`；全程 `ref_take_fail=0`、`ref_bind_fail=0`、`base_script_gone=0`。**构造引用的延迟释放跨线程成立**：`_load` 可能在 WorkerThreadPool 线程上跑，`ScriptLanguageExtension._frame` 保证主线程 ⇒ 用无锁 CAS 栈暂存、`_frame` 与 deinitialize 头部各排一次，实测 `load_defer=1 pending_release=1` → 下一帧 `pending_release=0`、`PHASE1H_REF_AFTER_DRAIN=2`。
3. **P2：`CallError.expected` 的语义从文档读错改成源码读对** `[已验证]`：`INVALID_ARGUMENT` 时 `expected` 是**Variant 类型**，两种 arity 错误时是**参数个数**（[core/callable.h:56-69](file:///Users/brian/projects/MMORPG/godot/core/callable.h#L56)）；填 `-1` 会让 `Variant::get_type_name` 走 `default: {}` 返回空串，GDScript 的诊断就打成 `from String to .`。修后四条真实负例分别产出预期文本（类型错、参数不足、参数过多、方法不存在），并且**错误调用不改实例状态**（前后 `kotlin_state` 逐字节相等）。计数器按类拆分，`dispatch_error=42` 就是 `39+1+1+1` 之和——**"等于 0 不代表没有"这条评审意见现在有了反向判据**。
4. **聚合计数器必须能归因，否则不可读**（本轮的方法论收获）：想收紧成"一次负例 ⇒ `err_invalid_method` +1"实测失败（+2），原因是结构性事实——**`Object::callp` 在查 ClassDB 之前先把名字问一遍脚本实例**（[core/object/object.cpp:883](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L883)），所以 `call`/`get_script`/`get_instance_id`/`_enter_tree`/`_draw` 都会先到我们的表。解决办法是新增 `miss_names=` 按名直方图（文本经 `variant_stringify`，头文件 :1309，4.8 里 StringName→文本的唯一通路），驱动改为断言**具体那个名字**的计数。**对 M2-B 的直接含义**：`_enter_tree`/`_exit_tree`/`_draw` 这类用户会 override 的引擎虚方法必须真的进表，否则脚本永远答 no。
5. **一处注释错误按评审意见修正**：`returnString()` 原先把"4.8-beta2 没有 `variant_assign`"推广成"只能覆盖构造返回槽"。前半句仍成立（`variant_set` 是 key setter，不是整体赋值，[godot-api/4.8-beta2/gdextension_interface.h:1073](file:///Users/brian/projects/MMORPG/godot-kotlin/godot-api/4.8-beta2/gdextension_interface.h#L1073)），但后半句错：对**已初始化**的槽可以设计"先 `variant_get_ptr_destructor` 析构旧值、再就地构造新值"的辅助函数。这条不限制 M2-D 的属性返回，写法待 M2-B 实测（标 `[待验]`，不提前当作已验证）。
6. **仍未证明的**（评审也点明）：这仍是**手写编译类的派发验证**——用户写一个独立 `.kt` 文件能否自动生成注册信息并参与构建，属于 M2-B 的"表从哪来"，本轮没有触及。**§6.2 的 M4 触发条件 1/2/3 在 spike 4、spike 5 后仍全部未成立**，而且第三类候选现已降级为编辑器可见性观察项。

`[已验证 2026-11-01]` **M2-B 实测结论（脚本属性通路：Inspector 显示 + 改值→存盘→重开）**。实现 [KotlinScriptProperties.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/KotlinScriptProperties.kt)（新增）+ [KotlinScript.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/KotlinScript.kt) 的七条 `si*` 回调 + [KotlinScriptMethods.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/KotlinScriptMethods.kt) 的 `ScriptProperty` 表；驱动 `test-project/scene/phase1i.gd`（I-a…I-h）与编辑器进程插件 [probe.gd](file:///Users/brian/projects/MMORPG/godot-kotlin/test-project/addons/kotlin-prop-probe/probe.gd)。

1. **四条引擎事实决定了全部写法，且都有源码出处**（详见 `docs/M2_SCRIPT_LANGUAGE_ABI.md` §5 表 #1/#2/#3/#13）：脚本优先于 ClassDB；**返回槽是引擎的活对象、到达时为 NIL**（`Type type = NIL;` 这条默认成员初始化器；原判据"未初始化"已撤回，见本节末尾的更正块）；列表所有权是"引擎先拷贝再 free"；"可存盘"只是 usage 位。
2. ~~**一处既有 UB 由第 1 条同一条规则查出并修掉**：`call_func` 的四类错误分支与 `returnVoid()` 原先"失败不写"，而它的返回槽来自 `ScriptInstanceExtension::callp` 里的 `Variant ret;`，"看起来正常"只是因为栈字节恰好为零（`Variant::NIL` 是 0）。~~ `[本条归因已于 2026-11-01 撤回]` **不是 UB**：`Variant` 的成员声明带默认初始化器 `Type type = NIL;`（[variant.h:168](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.h#L168)），构造函数虽是空体 `_FORCE_INLINE_ Variant() {}`（[variant.h:874](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.h#L874)）也照样执行它 ⇒ `Variant ret;` 是活的 NIL 对象，"失败不写"= 回 NIL，良定义；"以前没崩只是因为栈字节恰好为 0"这句也跟着作废（NIL 是初始化器的值，不是栈上的巧合）。错因是把**空构造函数体**读成**成员未初始化**，而 4.8-beta2 头文件本来就按类型名区分两种槽（[gdextension_interface.h:121-138](file:///Users/brian/projects/MMORPG/godot-kotlin/godot-api/4.8-beta2/gdextension_interface.h#L121)：`GDExtensionVariantPtr`=已初始化、`GDExtensionUninitializedVariantPtr`=未初始化，并明写"混用会导致意外的 segfault 或内存泄漏"、"清零不算合法初始化"），而 `get`/`property_get_revert`/`call` 三条回调的返回槽**全是已初始化那一种**（:578/:586/:595）。代码里一律 `variant_new_nil` 的写法**保留**（在核实为 NIL 的槽上再构造一次 NIL 无害，且让每条错误分支的返回值显式；该 proc 4.8-beta2 确有导出：头文件 :1010，实现 `memnew_placement(..., Variant)` 于 [gdextension_interface.cpp:319-321](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L319)），但它的理由不再是"救命"。正确的三分类契约见本节末尾的"返回槽初始化契约更正"块。
3. **验收行两端都实测**：Inspector 侧不再是推断——headless `--editor` 里 `EditorInspector` 为挂了 `.kt` 的 `Node2D` 真实建出 `["speed", "lives", "position", …]` 的行；存盘侧 `speed = 12.5`/`lives = 7` 写进文本、重新加载后 Kotlin 对象两侧一致，手写 `.tscn` 的 `4.25`/`11` 同样灌得进。生命周期仍干净（`instances_alive=0`、`script_refs_held=0`、`pending_release=0`、`created=freed`、退出码 0）。
4. **三处"开工时的推断"被实测推翻**：`get_property_state_func` 不用实现（引擎默认实现即"走我们的 list + 调我们的 get"）；`get_property_type_func` 在游戏进程零调用且 GDScript 无法触发（唯一入口未绑定），真实消费者是动画轨道编辑器 ⇒ 验收挪到动画路径；`validate_property` 不是编辑器专属（游戏 312 次 / 编辑器 3172 次），并且**只遍历 owner 的原生条目**、结构体字段指向引擎局部量 ⇒ 契约只能是"只看不改"。
5. **方法论收获（可复用到 M3）**：判据要从引擎读，不能写死记忆中的期望值——第一版把 `position` 的 hint 写成 `PROPERTY_HINT_NONE` 立刻判红，而 `Node2D` 注册的是 `PROPERTY_HINT_RANGE` 带 `"-99999,99999,…,suffix:px"`（[node_2d.cpp:504](file:///Users/brian/projects/MMORPG/godot/scene/2d/node_2d.cpp#L504)）。改成"与未挂脚本的同名节点逐字段比对"之后，这条才真正在证明"我们没改动引擎的条目"。
6. **编辑器自动化只有 `EditorPlugin` 一条 headless 通路** `[已验证]`：`EditorNode::init_plugins()` 从 `editor_plugins/enabled` 读取，无 DisplayServer 门槛（[editor_node.cpp:1298-1312](file:///Users/brian/projects/MMORPG/godot/editor/editor_node.cpp#L1298)）；`EditorNode::run_editor_script` 只挂在 File > Run（:6707），`EditorInspector::set_hide_script` 未绑定脚本（:6486-6492），`update_tree()` 又要求 `is_visible_in_tree()` ⇒ 探针必须挂到 `EditorInterface.get_base_control()` 下，并把清理放进 `_exit_tree`（脚本错误会跳过后续 free，泄漏会被误读成 binding 泄漏——这次就发生过一次）。
7. **仍未完成的，按归属记清**：①~~本行剩下的**信号**部分（`get_method_list_func`/`free_method_list_func` 要构造 `Array`/`Dictionary` Variant，Kotlin 侧还没有信号声明的承载）~~ `[已由 M2-B 收尾批做完 2026-11-01，且这句 ABI 推断被推翻，见下一块]`；②"**表从哪来**"——属性表与方法表一样仍是手写，磁盘上的 `res://scripts/player.kt` 只是被加载的对象（本批已把它改成与表一一对应的镜像）；③一条**未对齐的语义**：属性写入只做精确类型匹配，GDScript 会用 `variant_construct` 强转（[gdscript.cpp:1555-1579](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript.cpp#L1555)），`set("speed", 5)` 在 GDScript 成功、在我们这里回 false——要对齐需要翻 I-c 两条断言，属产品决定，不擅自扩大范围；④~~编辑器进程新暴露的 `_get_property_warning`/`_is_read_only`（与 `_enter_tree`/`_exit_tree` 同一条 `Object::callp` 机制）连同 M2-A 的表来源一起进 M2-C~~ `[四个名字已在 M2-B 收尾批真的进表，M2-C 不再背这条]`。**§6.2 的 M4 触发条件与 §6.4 第三类清单在本批后仍全部未成立、长度不变。**

`[已验证 2026-11-01]` **M2-B 收尾实测结论（方法表 + 信号 + 引擎虚方法进表：连接面板的数据通路）**。实现 [KotlinScript.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/KotlinScript.kt) 的 `siGetMethodList`/`siFreeMethodList` 两条实例回调 + 三条 `Script` 虚方法（`_get_script_signal_list`/`_has_script_signal`/`_get_script_method_list`）+ [GodotContainers.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/GodotContainers.kt)（新增，向引擎给的活 `Array` 里追加 `Dictionary`）+ [KotlinScriptMethods.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/KotlinScriptMethods.kt) 的 `MethodInfoTable`/`ScriptSignal`/`ScriptArg`；驱动 `test-project/scene/phase1j.gd`（J-a…J-e，dylib `2a2106f9da7f1f6cdb3e43cab3345422`，`logs/m2bj-phase1j.log` `failures=0`）。磁盘镜像 [player.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/test-project/scripts/player.kt) 同步补上那四个方法、一条 `signal kotlin_damaged(amount)` 与 Inspector 那两个的名字/参数/返回形状，"表与磁盘文件对着看"这件事仍然成立（表仍然不是从 `.kt` 生成的——那是 §8 6.7 末尾的下一个动作）。

1. **信号在 GDExtension 侧只有一条通路，而且不在 `ScriptInstanceInfo3` 里** `[已验证@4.8-beta2]`：`GDExtensionScriptInstanceInfo3` 的 26 个字段没有任何一条是信号回调，信号只由 `Script` 侧的两个虚方法回答——`GDVIRTUAL0RC_REQUIRED(TypedArray<Dictionary>, _get_script_signal_list)` 与 `EXBIND1RC(bool, has_script_signal, const StringName &)`（[script_language_extension.h:150-161](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L150)，绑定名 `signal`，[script_language_extension.cpp:82](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.cpp#L82)）。⇒ "Kotlin 有没有这个信号"只能问脚本对象，问脚本实例是问不到的；`has_script_signal` 是 REQUIRED，`EXBIND1RC` 生成时先 `ZeroInitializer<bool>::initialize(ret)`（[make_wrappers.py:56-85](file:///Users/brian/projects/MMORPG/godot/core/extension/make_wrappers.py#L56)）⇒ 不注册不会崩，但**永远答 false**，所以 `emit_signal` 走不通。这一批把三条 no-op 全换成真答复。
2. **返回槽是活的 `Array`，不是 `Variant`**（这条推翻了本批开工时的写法假设）`[已验证@4.8-beta2]`：`PtrToArg<TypedArray<T>>::EncodeT = Array`（[method_ptrcall.h:401-410](file:///Users/brian/projects/MMORPG/godot/core/variant/method_ptrcall.h#L401)）+ `make_virtuals.py:19-40` ⇒ 引擎递进来的是一个默认构造的**无类型 `Array`**；`get_variant_from_type_constructor(ARRAY)` 造出的 Variant 与它共用同一个 `ArrayPrivate`（[array.h:47-56](file:///Users/brian/projects/MMORPG/godot/core/variant/array.h#L47)，`push_back` 不 detach 就写 [array.cpp:280-286](file:///Users/brian/projects/MMORPG/godot/core/variant/array.cpp#L280)）⇒ **经 Variant 副本追加对引擎槽可见**；随后 `TypedArray(const Array&)` + `set_typed` + `assign`（[typed_array.h:43-50](file:///Users/brian/projects/MMORPG/godot/core/variant/typed_array.h#L43)）会逐个转成 `Dictionary` ⇒ 每个元素必须真的是 Dictionary，写错类型是引擎侧崩。`method_list`/`signal_list` 两条通道因此是**两套完全不同的写法**：实例侧 `get_method_list_func` 只要 C 结构体数组（与属性表同一套"引擎先拷贝再 free"所有权，[script_language_extension.h:592/:675/:913-928](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L913)），`Script` 侧那两条列表虚拟方法（信号 + 方法）才需要构造容器 Variant。
3. **4.8-beta2 不导出 array 的 new/append/size proc，但写得出非空数组** `[已验证]`：`array_operator_index` 拒绝扩容（[gdextension_interface.cpp:1281-1287](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension_interface.cpp#L1281)）⇒ 通路是 `variant_construct`（0 参构造永不 deref `p_args`）造 Dictionary、`variant_set_keyed`（Dictionary 的 `operator[]` 即插入）填字段、`variant_call("append")` 推进数组。`variant_get_ptr_constructor` 是错的工具（它构造裸 payload，不改 Variant 的 type）。§6.4 的 `PackedStringArray` 残留**不含 `Array`/`Dictionary`**，本批不需要任何引擎补丁。
4. **连接面板的三条数据通路全部量到** `[已验证]`（面板自己怎么调用，出处逐条对齐）：方法侧 `si->get_method_list(&methods)`（[connections_dialog.cpp:401-413](file:///Users/brian/projects/MMORPG/godot/editor/scene/connections_dialog.cpp#L401)）⇒ J-a 用 `Object.get_method_list()` 读回 8 条、断言 `flags=1`（`METHOD_FLAG_NORMAL`）、参数名与返回类型、`method_list==method_free`；信号侧 `script_base->get_script_signal_list(&class_signals)`（:1603）⇒ J-b 用绑定的 `get_script_signal_list()` 读回 `kotlin_damaged`（`args=[amount:INT]`、return `type=0`、名字 `result`）；筛选侧 `ConnectDialog::_filter_method_list`（:311-350）按 `arguments.size() - default_args.size()`（下界）与 `arguments.size()`（上界，非 VARARG）+ 逐位 `PropertyInfo::type` 比较 ⇒ J-c 用同样形状的算术断言证明 `kotlin_bump(amount)` 能被"带 1 个 int 的信号"选中、`kotlin_ping`（0 参）不能，并真的把错配连上去看引擎报 `Method expected 0 argument(s), but called with 1`。**语义级实证**：`connect` → `emit_signal` → `kotlin_state` 里 `bumps=7`，第二次 emit `bumps=10`，未连接时 emit 回 `ERR_UNAVAILABLE(2)`，两发射器互不干扰，`disconnect` 后归位。
5. **"用户会 override 的引擎虚方法必须真的进表"这条关闭**（spike 5 与 M2-B 两批都记在它账上）：`GDVIRTUAL0(_enter_tree)`/`GDVIRTUAL0(_exit_tree)`/`GDVIRTUAL0(_ready)`（[node.h:435-437](file:///Users/brian/projects/MMORPG/godot/scene/main/node.h#L435)）⇒ 0 参声明是对的，J-d 量到进树/出树各 2 次（`enter=2 exit=2`）；`_get_property_warning`/`_is_read_only` 进表后，编辑器直方图里 `_get_property_warning:29`、`_is_read_only:1` 从 `miss_names` 消失，`hits=_is_read_only:1,kotlin_state:1`，`err_invalid_method 99→69`，`_is_read_only` 实测回 `false`。**parity 语义按 GDScript 的形状保留而非掩盖**：Inspector 有两处调用——带 1 参的 [editor_inspector.cpp:315](file:///Users/brian/projects/MMORPG/godot/editor/inspector/editor_inspector.cpp#L315) 与带 0 参的 [:1003](file:///Users/brian/projects/MMORPG/godot/editor/inspector/editor_inspector.cpp#L1003)；我们保持 GDScript 文档约定的 1 参声明，所以 0 参那次回 `TOO_FEW_ARGUMENTS`（`call_deferred` 实测：`err_too_few +1`、`table_hits +0`）。GDScript 侧同签名会走同一条 `Object::callp` 出同一个错，**机制同源 `[源码推断]`**，未在 GDScript 上实测。
6. **一条结构性事实必须写清，否则读数会被误读成缺陷**：`Object::callp` 在查 ClassDB 之前先把名字问一遍脚本实例（[object.cpp:882-897](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L882)），所以每一次反射式引擎调用（`get_method_list`/`get_signal_list`/`emit_signal`/`connect`/`is_connected`/`disconnect`/`callv`/`call_deferred`/`has_signal`）都在我们的表里留下一次 `err_invalid_method`——J 批最终的 `miss_names` 正是这九个名字（`call:15,emit_signal:4,_draw:3,_top_level_raise_self:3,has_signal:2,connect:2,is_connected:2,disconnect:2,callv:2,get_method_list:1,get_signal_list:1,call_deferred:1`），GDScript 走同一条问法。判据因此是"**按名归因**"而不是"总数为 0"。
7. **新的 carry-forward（本批发现，不在主路径上）**：①`node.my_signal` / `node.my_method` 这种属性通道语法糖来自 `GDScriptInstance::get` 返回 `Signal(owner,name)`/`Callable(owner,name)`（[gdscript.cpp:1671-1677](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript.cpp#L1671)），扩展语言的 `get_func` 没有对应规则，且 4.8 不绑定 `Object.get_signal`（[object.cpp:1905-1975](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L1905)）⇒ Kotlin 侧要自己实现 `Signal` 属性读，归 M2-C；②`_get_script_property_list`、`_get_property_default_value`/`_has_property_default_value`（脚本侧默认值，编辑器"恢复默认"与场景差异比对的来源）、`get_method_argument_count_func` 三条仍是 no-op/NULL，逐个消费者未测；③**面板 widget 渲染 `[假设]`**：headless 编辑器会话里 `method_list=0`/`signal_list=0`，说明 `ConnectionsDialog` 在那次运行里根本没建过 ⇒ "GUI 里看得见点得中"要一次人工编辑器核对（打开 phase1j 场景 → Node 信号 `kotlin_damaged` → 方法下拉里应出现 `kotlin_bump`）。
8. **回归与生命周期**：10/10 驱动（含本批新场景）exit=0 且 `failures=0`（`logs/m2bj-main.log`、`logs/m2bj-phase1{b..j}.log`），6/6 headless 编辑器会话 exit=0、0 条 ERROR、0 行 leak（`logs/m2bj-editor-{1..6}.log`），构建 `logs/m2bj-link-green.log`（SRC/DST md5 一致）。**phase1i 里追加的"carry-forward 断言"**（`_enter_tree`/`_exit_tree` 不得再出现在 `miss_names`，且必须出现在 `hits`）与其余 15 次运行同批重跑通过，读数是 `hits=_enter_tree:4,_exit_tree:4,_ready:5,kotlin_state:13`。J-e 收尾探针 `instances_alive=0`、`script_refs_held=0`、`script_refs_destroyed=1`、`pending_release=0`、`container_fail=0`、`null_instance=0`、`created=freed=11`。**§6.2 的 M4 触发条件仍全部未成立；§6.4 第三类清单长度不变（本批原本可能被误判成缺口，实测后用官方 proc 写通了全部容器构造）。**

`[已验证 2026-11-01]` **spike 6 实测结论（#17「表从哪来」的第一道测量：Kotlin/Native 反射到底能到什么程度）**。这一条问的不是 Godot ABI，而是 §6.4 第二类的判定，所以量它**不需要引擎**：载体是两个放在**所有 source set 之外**的 harness——[binding/spikes/kn-reflection-probe/KotlinReflectionProbe.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/spikes/kn-reflection-probe/KotlinReflectionProbe.kt)（可编译，测"有什么"）与 [binding/spikes/kn-reflection-probe/KotlinReflectionProbeEnumerating.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/spikes/kn-reflection-probe/KotlinReflectionProbeEnumerating.kt)（**故意编译不过**，测"缺什么"），只在测量时临时拷进 `src/nativeMain/kotlin/godot/binding/`，跑完立刻删除并确认 dylib 回到基线 md5。证据：`logs/spike6-ktprobe-reflection.log`（34 行读数，exit 0）+ `logs/spike6-ktprobe-compile-errors.log`（46 行编译错误，GRADLE_EXIT=1，KMP 2.4.21 / macosArm64）。

1. **反射的"枚举"面在 K/N 里根本没有编译进来** `[已验证]` ⇒ 归 **§6.4 第二类（Kotlin/Native 工具链限制）**，不是第三类：`import kotlin.reflect.full.*` 整条不可解析（5 次 `Unresolved reference 'full'`，即这个包在原生 stdlib 里不存在），`KClass.members`/`functions`/`properties`/`declaredMembers`/`constructors`/`supertypes`/`annotations`/`cast`、`KCallable.call`、`KFunction.parameters`/`kind`/`visibility` 逐条 unresolved（`kotlin.reflect.full` 与 `kotlin-reflect` 工件都是 JVM 专属）。**判据对齐 §6.4 表**：换一个语言运行时（JVM + kotlin-reflect）这条限制就消失，与 Godot 版本无关 ⇒ 引擎窄补丁帮不上，M4 更帮不上。
2. 由此得到本批的**方向性结论**：**"运行时扫一遍编译好的类、把方法/属性/信号表建出来"这条路不存在**。脚本的引擎可见表面必须在**构建期**由源码生成，运行时只负责按名字查表——这正是 binding 现在的手写形状（`ScriptClass.methods`/`properties`/`signals` + 一张按名字键控的分派表），所以生成器**不需要改派发层**，只需要替换那张手抄的常量表。
3. **非枚举那一半是可用的，而且够用** `[已验证]`：`KClass.simpleName`/`qualifiedName`/`isInstance` 可用；callable reference 的 `.name` 是真的（`ProbePlayer::bump.name = bump`、`ProbePlayer::_ready.name = _ready`——**下划线开头的名字不会被改写**）、`.returnType` 能区分 `kotlin.String`/`kotlin.Unit`/`kotlin.Float`；经值调用成立（`(ProbePlayer::bump)(instance, 5)` → `bumps=5`；存进变量再调合同样成立；带默认参数的 `(ProbePlayer::withDefault)(instance, 1, 40)` → `41`）；`KProperty1.get/set` 与 `KMutableProperty1` 强转后可用（`prop_mutable_interface = 4`）；`::ProbePlayer` 工厂引用能造实例（`constructor_ref`）。**最关键的一条**：基类声明的引用配派生类接收者会调到派生的 override（`derived_ref_from_base = called _ready on ProbeDerived`），这正是引擎 `GDVIRTUAL_CALL(_ready)` 的形状 ⇒ 继承链上的表条目可以由"基类声明的引用"生成。
4. **两处代价，一处已验证、一处归因未测**：可编译 harness 编进主 compilation 后，debug dylib 从 2,377,968 涨到 2,529,920（**+151,952 B**，回滚后重新链接确认逐字节回到 `2a2106f9da7f1f6cdb3e43cab3345422`）。增量本身已验证，**归因没有**：探针自己的代码也会进 dylib，所以其中多少是"callable reference 钉进反射元数据"、多少是死代码没被裁掉，本批没量。对生成器的直接含义是别把 `.name` 引用无节制铺开——1069 类规模下这条可能变成体积成本；下一个动作里做一次 A/B（全引用表 vs 纯字符串表）再定写法。
5. **一条工具链事实，决定了探针不能常驻** `[已验证]`：KMP 2.4.21 的 `KotlinNativeBinariesDsl` 没有把 executable 绑到**独立 compilation** 的重载——`executable(probeCompilation, "ktProbe")` 在配置期就失败（"actual type is 'KotlinNativeCompilation', but 'String' was expected"），只有 `executable(name)` 且它落在 main compilation 上。所以两个 harness 只能"拷进去、跑完删掉"，不能给 binding 加一个探针专用二进制来隔离体积；`build.gradle.kts` 本批**净变更为零**。
6. **顺带钉住的一条 ABI-无关语义**：`@Export` 这类注解在 K/N 上**运行时读不到**（`KClass.annotations` 不可解析）⇒ 生成器只能看源码文本，不能靠注解反射筛选导出属性。这把 #17 的实现路线收窄成一条：**构建期读 `.kt` 源码 → 生成表 + 生成按名字键控的分派**，而不是"编译后再 inspection"。
7. **仍未做、且属于下一批的**：`.kt` 目前仍然是**被加载、被读取的对象**（`KotlinFormatLoader` 把它读成 `KotlinScript`），binding 里那张表依旧是人手写的，磁盘文件和表靠 §4 M2-B 行末尾那面"镜像"对着看。把镜像换成生成器输出、并让 `phase1k` 驱动证明"改 `.kt` 就改引擎可见列表、**不动 binding**"，是本批剩下的全部实现工作。

`[更正 2026-11-01]` **返回槽初始化契约：一处归因撤回 + 三分类规则**（外部复核指出，回源码核实后确认，本条覆盖本文与 `docs/M2_SCRIPT_LANGUAGE_ABI.md` 里所有"槽是未初始化的"表述）。

1. **撤回的结论**：~~"`call_func` 四类错误分支与 `returnVoid()` 不写返回槽 ⇒ 引擎拿到未初始化的 `Variant` ⇒ 一处既有 UB"~~。这条推导把**空的构造函数体**当成了**成员未初始化**。4.8-beta2/本地 checkout 的 `Variant` 声明是 `Type type = NIL;`（[variant.h:168](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.h#L168)），构造函数 `_FORCE_INLINE_ Variant() {}`（[variant.h:874](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.h#L874)）——空体照样执行默认成员初始化器 ⇒ `Variant ret;` 是**活的、类型 NIL** 的对象，不写就是回 NIL，良定义。伴随作废的还有"以前没崩只是因为栈字节恰好为 0 而 `Variant::NIL` 是 0"。
2. **为什么本该被自己抓住**：同一文档体系里已有两处相反且**正确**的表述——`docs/M2_SCRIPT_LANGUAGE_ABI.md` §3bis 第 1 条"返回槽是已默认构造的对象本体，就地构造即可"（spike 1 实测）与 §4 M2-B 收尾第 2 条"返回槽是活的 `Array`，不是 `Variant`"。新写的判据与已验证的判据冲突时没有做一致性检查，这是流程缺陷而不只是笔误。
3. **正确的三分类（覆盖 M2 全部返回槽写法）**：
   * **甲、我们自己分配的目的地**（`VariantSlot.uninitialized(mem)`、我们自己传给 `object_method_bind_ptrcall` 的槽）：确实是**未初始化内存**。首写必须是构造（`variant_construct`/`variant_new_copy`/`variant_new_nil`），**清零不算合法初始化**（头文件明写），也绝不能在构造前读它或 `variant_destroy` 它。
   * **乙、引擎分配好再交给我们回调的槽**（`get_func` 的 `r_ret`、`call_func` 的 `r_return`、`property_get_revert` 的 `r_ret`、`to_string_func` 的 `r_out`）：**活的对象**。类型名就是契约——4.8-beta2 用 `GDExtensionVariantPtr`（已初始化）与 `GDExtensionUninitializedVariantPtr`（未初始化）两种类型区分，并警告"不遵守会给出意外的 segfault 或内存泄漏"（[gdextension_interface.h:121-138](file:///Users/brian/projects/MMORPG/godot-kotlin/godot-api/4.8-beta2/gdextension_interface.h#L121)）；这三条 ScriptInstance 回调 + `ScriptInstanceToString` 全用**已初始化**那种（:578/:586/:595/:598）。⇒ 不写=回 NIL；写=在活对象上就地构造，**安全条件是该槽当前为空/NIL**（NIL 与空 String/空 Array 都没有资源要释放，`memnew_placement` 覆盖它们不留泄漏）；若某条路径交来的是带脏值的活对象，就地构造会**泄漏旧值**，合规写法是 `variant_destroy` 再构造——4.8-beta2 没有 `variant_assign`，所以"覆盖式赋值"在扩展侧不存在。
   * **丙、void 返回的语言虚方法**：`r_ret` 是 `nullptr`（spike 1 `[已验证]`）⇒ 什么都不写，也绝不能解引用。
4. **代码不改，理由改**：`variantWriteNil` 在错误分支/`returnVoid()` 上的调用保留——在已核实为 fresh NIL 的乙类槽上再构造一次 NIL 是无害的显式化；注释里"槽未初始化 ⇒ 不写就是 UB"的说法已按上面三条改写（[Marshalling.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/Marshalling.kt)、[KotlinScriptMethods.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/KotlinScriptMethods.kt)、[KotlinScriptProperties.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/KotlinScriptProperties.kt)）。**这不是"改了又改回去"**：本批没有任何一次行为变更，只有归因与注释。
5. **遗留的待查项（小、可判定）**：枚举引擎把 `Variant &` 传进 `ScriptInstanceExtension::get`/`callp`/`property_get_revert` 的全部调用点，确认有没有哪一处交来的是可能带值的槽（已核实 `Object::get` 与 `Object::callp` 是 fresh `Variant ret;`）。**在查出反例之前**，现有"就地构造"写法成立；查出反例则乙类槽的写法要改成 destroy+construct。这条属于 §6.4 **一类**（我方实现尚未核完的前置条件），不是接口缺口。
6. **对下游的影响**（复核者提的这点最要紧）：属性通路、容器辅助、指针调用三处都引用过"槽未初始化"这句话当依据。**甲/乙/丙三分类是后续所有 `*Ptr` 槽写法的唯一依据**，任何新 helper 必须先判定它拿到的目的地属于哪一类，再决定"构造 / 先析构再构造 / 不写"。

`[已验证 2026-11-01]` **M2-F 源码断点探针实测结论（在 Godot 进程里断进我们自己的 Kotlin 代码，支持范围逐条量出来）**。判据不是"能不能挂调试器"，而是 §4 M2-F 那三件：**源码断点命中、调用栈、查看实际业务变量**。载体 = 仓库里的 7 个 LLDB harness [binding/spikes/m2f-source-breakpoint/f1.lldb](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/spikes/m2f-source-breakpoint/f1.lldb)…[f8.lldb](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/spikes/m2f-source-breakpoint/f8.lldb)（`f1/f3/f4/f5/f6/f7/f8`，无 `f2`；含完整复现步骤）× 一次真实 headless 运行（`/tmp/GodotDebug.app/Contents/MacOS/Godot --headless --path test-project --quit-after 600 res://scene/phase1e.tscn`，dylib `2a2106f9da7f1f6cdb3e43cab3345422` + 同 UUID 的 `.dSYM`）。读数在 `logs/m2f-f1-plain-lldb.log`、`logs/m2f-f1-debugserver-denied.log`、`logs/m2f-f3-hit-and-locals.log`、`logs/m2f-f4-lambda-locals.log`、`logs/m2f-f5-business-value.log`、`logs/m2f-f6-konan-lldb.log`、`logs/m2f-f7-field-inspection.log`、`logs/m2f-f8-raw-memory.log`，另有 `logs/m2f-editor-import-with-dsym.log`（第 6 条①的导入器共存实测）。

1. **源码断点命中 + 调用栈：成立** `[已验证]`。`breakpoint set -f KotlinScriptMethods.kt -l 264`（`PlayerObject` 的 `_ready` override 体）在 Godot 进程内命中，`frame info` 报 `kfun:godot.binding.PlayerObject#_ready(_this=0x…){} at KotlinScriptMethods.kt:264:9`；`bt` 里 Kotlin 帧**逐个带文件行号**，并一路显示引擎怎么调进来的：`playerScriptClass$1.invoke#internal at KotlinScriptMethods.kt:416:18` → `siCall#internal at KotlinScript.kt:858:19` → `buildScriptInstanceInfo$si#internal` → `…_knbridge1` → Godot 帧。Godot 侧帧是 `___lldb_unnamed_symbol_*`（官方发行版 stripped，`[已验证]` 而非推断），不影响 Kotlin 侧可读。同一次带 15 次断点命中的运行里 `PHASE1E_RESULT failures=0` ⇒ **挂调试器不改变绑定行为** `[已验证]`。F-3 共 7 次 `_ready` 命中（两实例 × 生命周期 + 显式再调）。
2. **表条目里的内联 lambda 是行断点的死角** `[已验证]`：请求 `-l 452`（`self.bumps += amount`）解析出的唯一位置落在 `$init_global$KotlinScriptMethods.kt`，停下来的 `frame info` 报 **461:9，一行注释**；而 `-r 'kfun:godot.binding.playerScriptClass.[0-9]+..<bridge-DNCC>invoke'` 命中 8 个真实 lambda、15 次调用全部停在正确函数里（`playerScriptClass$1/$2/$5/$6`）。**⇒ 这条直接给 #17 生成器定了形：每个方法生成**具名函数**（`fun kotlin_bump(self: PlayerObject, frame: ScriptCallFrame)`），不要内联 lambda，否则用户在 IDE 里点行号会落到别处。**DWARF 侧的对应事实：lambda 的 `DW_AT_decl_line` 是它**声明起始行**（446），不是体内语句行。
3. **LLDB 正则的两条拼写事实** `[已验证]`：`\d` 不支持（要 `[0-9]`）；模式**中部的 `$` 会被当行尾锚**，所以 `…playerScriptClass\$\d+\.\$<bridge…` 与 `…$[0-9]+.$<bridge…` 都是 0 位置，把 `$` 写成 `.` 通配才得到 8 位置。且这类拼写**不需要引擎就能测**：`lldb -b -o "breakpoint set -r …" -- <dylib>` 直接回位置数（本条就是这么定下来的）。另外 `breakpoint set --regex/--use-regex` 在这台 LLDB 上不存在（"unknown or ambiguous option"），正解是短选项 `-r`。
4. **业务值可读——基元类型可以** `[已验证]`：停在 `kfun:godot.binding.ScriptObject#<set-bumps>(kotlin.Long){}` 时 `frame variable` 给出 `(long) <set-?> = 3`，第二次 `= 7`，与 phase1e 自己断言的 `bumps=3`/`bumps=7` 对得上；`ScriptCallFrame#longArg` 处 `(int) index = 0`；`frame info` 连参数值一起显示（`argumentCount=0`、`level=2`）。名字有个坑：属性 setter 的入参在 DWARF 里叫 `<set-?>`，不是源码里的 `value`。
5. **业务值不可读——对象字段是硬限制** `[已验证]`：DWARF 把 `ObjHeader` 只写成 `DW_TAG_structure_type` + `DW_AT_declaration = 0x01`（前向声明，无字段布局），于是 `p _this->bumps` 两重失败——"Expression evaluation in pure C not supported. Ran expression as 'ISO C++'"（compile unit 的 `DW_AT_language` 是 `DW_LANG_C89`，没有 Kotlin 表达式求值器）与 "member access into incomplete type 'ObjHeader'"；`frame variable -A -D 2` 不展开任何子字段。导入官方助手 `~/.konan/kotlin-native-prebuilt-macos-aarch64-2.4.21/tools/konan_lldb.py` 后，`ObjHeader *` 的 summary/synthetic 注册成功，对象至少**带类型名与身份**：`(ObjHeader *) _this = godot.binding.PlayerObject@c479050`；但它的 `type_by_address` 只回 `DEBUG: []`，字段仍未展开 `[已验证]`。原始字节确实在（F-8 `x/14gx _this`，两次命中差分可见一个词从 `0x0` 变 `0x3`，与 `bumps` 的写入时序一致 ⇒ **可差分定位，不可命名**）。今天要看业务状态，可用的路子仍是调对象自己的 `kotlin_state()`（各驱动脚本就是这么打的）。
6. **三条前置条件，缺一不可，且都属于发布/构建流程** `[已验证]`：① **dSYM 要与 dylib 同目录**——K/N 在 Darwin 把 DWARF 放进同名 `.dSYM`（dylib 自身 `.debug_info` 为空、`otool -l` 无 `__DWARF` 段；dSYM 的 DWARF 容器 1,196,091 B，UUID `058C8643-6EF2-35B5-A6D5-7E6FEC5C69FB` 与 dylib 一致），所以"能调试的构建产物"是**两个文件**（`.dSYM` 放在引擎实际加载的目录里**不会**干扰导入器：`tools/Godot.app --headless --editor --path test-project --quit` 在 `bin/debug/` 同时有 dylib 与 `libgodot_kotlin_binding.dylib.dSYM` 的状态下 exit=0、0 条 ERROR、日志里没有一条提到 `.dSYM` ⇒ 无需 `.gdignore`，`logs/m2f-editor-import-with-dsym.log`）；② **Xcode 的 LLDB**——CommandLineTools 的 debugserver 在这台机器连我们自己的 `ktProbe.kexe` 都无法暂停（"attached to process, but could not pause execution"，对照实验 ⇒ 与 Godot、与 Kotlin 都无关），换成 `/Applications/Xcode.app/Contents/Developer/usr/bin/lldb` 立即可用；③ **引擎必须允许 attach**——官方 `tools/Godot.app` 是 Developer ID 签名 + hardened runtime（`flags=0x10000(runtime)`），entitlements 里**没有** `com.apple.security.get-task-allow`，于是 LLDB 报 "Not allowed to attach to process"。本次做法：`ditto` 一份副本到 `/tmp/GodotDebug.app` + `codesign -s - --force --entitlements binding/spikes/m2f-source-breakpoint/get-task-allow.plist /tmp/GodotDebug.app`，副本运行版本仍是 `4.8.beta2.official.cafc17a19`，**原始 `tools/Godot.app` 未改动**。⇒ 官方发行版天然不可 native-attach，这条与"是不是 Kotlin"无关；官方 C# 走的是 Mono 软调试器（进程内、不经 `task_for_pid`），**这是推断还是事实未测**，归 M2.0。
7. **调试信息的完整画像** `[已验证]`：单个 compile unit（`DW_AT_producer("kotlin-compiler: 2.4.21")`）、3,346 个 subprogram、1,651 个 `DW_TAG_variable`（`self` 19 处、`frame` 18 处、`amount` 1 处）、line table 的 `include_directories[2]` 就是我们的 `src/nativeMain/kotlin/godot/binding`。⇒ 行号与变量名是**齐的**，缺的是**类型/字段布局**与**表达式求值**，这两项决定第 5 条而不是第 1 条。
8. **harness 坑（写下来避免重复踩）**：`breakpoint command add … DONE` 块里**任何一条命令失败会中止后续所有命令，包括 `continue`**（F-1 的会话就是这么被杀掉的：`p amount` 报错 ⇒ 进程停在断点上被 batch 结束）。`-C <command>` + `-G true` 的自动继续与命令列表相互独立，且 `-G` 让探测性命令（`p`、`x`）失败也不会挂住会话——F-4/F-5/F-7/F-8 都用的这个形状。
9. **归因**：第 5 条 = **§6.4 二类**（K/N 后端不产出 Kotlin 类型信息、无表达式求值；换任何非 JVM 运行时都会遇到，与 Godot 版本无关）；第 6 条② = 环境（本机 debugserver），第 6 条①③ = 构建/发布约定与发行版签名策略，**都可由流程消除**；第 2 条 = **一类**（表的内联 lambda 形状是我们自己写的）。**没有一条属于第三类** ⇒ M2-F 至今**不授权任何引擎补丁、不触发 M4**。
10. **本行仍未开始的**（别把探针完成当成 M2-F 完成）：Godot **内置调试器协议**方向——`debug_get_stack_level_count`/`debug_get_variable_*` 等语言虚方法一个都没实现，`EditorAdapter` 转发链路未碰；IDE 集成路线（Android Studio/CLion/VSCode 谁承担 LLDB 前端）未定；热重载（R1 重启 vs 换机器码）仍未测；此前挪到本行的两条可观测性缺口 `get_owner_func`（引擎调用点只有 `remote_debugger.cpp:509/:613`）与 `Ref<Script>` **入参**读取仍然开着。



### M3 — 编辑器体验 + 三端导出

- 编辑器：模板生成（`make_template`）、补全（`complete_code`/`lookup_code`）、global class 列表（`get_global_class_name` → "New Class" 对话框能看到 Kotlin 类）。
- 导出：macOS / Android `.so` / iOS `.a`。iOS 走 apple_embedded 路径，`[已验证]` 引擎导出器自己生成 `register_dynamic_symbol` 垫片并加 `-Wl,-U,_game_library_init`（`editor/export/gdextension_export_plugin.h:145-163`），所以 Kotlin 侧只需保证 `@CName` 符号名一致。
- 版本升级：只维护当前新版本基线的注册接口与 cinterop；不实现 4.7.2 的注册接口探测、旧 typedef 分支或回退。升级引擎后重生成绑定并验证 Debug/Release 与目标平台产物。
- 真机：Android 设备 + iPhone 各跑通一个含 Kotlin 脚本的最小场景。

### M4 —（可选，需触发条件）引擎内 `modules/kotlin`

只有 §6.2 的硬边界被**实测**撞到才启动。届时基线按 §2 计：胶水 ~17.7k C++ 行起步，且要长期跟随主干。

---

## 5. 构建与复现

```sh
# 不需要 sudo，不需要改 Xcode 全局激活
export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer   # Xcode 27.1 (27A9275)
# Gradle 自带 provisioning 的 Temurin 24；系统里没有其它 JDK，`/usr/libexec/java_home` 找不到
export JAVA_HOME="$HOME/.gradle/jdks/eclipse_adoptium-24-aarch64-os_x.2/jdk-24.0.1+9/Contents/Home"

cd godot-kotlin/binding
./gradlew linkDebugSharedMacosArm64                    # 产物 build/bin/macosArm64/debugShared/
cp build/bin/macosArm64/debugShared/libgodot_kotlin_binding.dylib \
   ../test-project/addons/godot-kotlin/bin/debug/
# 只有源码级调试需要这一步（M2-F 实测）：Darwin 上 K/N 的 DWARF 不在 dylib 里，在同名 .dSYM 里
# 不需要 .gdignore：.dSYM 与 dylib 同目录时 --editor --quit 仍 exit=0、0 ERROR（logs/m2f-editor-import-with-dsym.log）
cp -R build/bin/macosArm64/debugShared/libgodot_kotlin_binding.dylib.dSYM \
      ../test-project/addons/godot-kotlin/bin/debug/

G=../tools/Godot.app/Contents/MacOS/Godot              # 4.8.beta2.official.cafc17a19
$G --headless --path ../test-project --editor --quit   # 生成 .godot/extension_list.cfg
$G --headless --path ../test-project --quit-after 2000 # M1 NativeHello 驱动
$G --headless --path ../test-project res://scene/phase1b.tscn   # M1B 六项，exit=0 即全绿
```

ABI 复核工具（不是猜测类型/成员名的替代手段）：

```sh
# cinterop 生成的 Kotlin 类型
~/.konan/kotlin-native-prebuilt-macos-aarch64-<ver>/bin/klib dump-abi \
    binding/build/classes/kotlin/macosArm64/main/cinterop/godot-kotlin-binding-cinterop-godot
# Kotlin/Native stdlib 运行时 API（GC、MemoryUsage、StableRef 统计）
~/.konan/kotlin-native-prebuilt-macos-aarch64-<ver>/bin/klib dump-abi \
    ~/.konan/kotlin-native-prebuilt-macos-aarch64-<ver>/klib/common/stdlib
```

`dump-metadata` 对 `klib/common/stdlib/default` 会报 "Not a Kotlin library"——klib 根是 `klib/common/stdlib`，`default/` 只是它的 target 分层目录。

坑（均已实测）：
1. `.godot/extension_list.cfg` 不存在时，`--path` 直接跑游戏**不会加载任何 GDExtension**，且**不报错**——只表现为 `ClassDB.class_exists()` 为 false。必须先跑一次 `--editor`。
2. cinterop 找不到头文件：`gdextension_interface.h` 必须与 `.def` 同目录，并在 `build.gradle.kts` 里 `includeDirs(cinteropDir)`。
3. 所有引擎回调必须顶层函数（§3.1 第 5 条）。
4. `tools/`（680 MB 引擎发行包）与 `test-project/.godot/` 已进 `.gitignore`；`godot-api/` 的 API 快照**保留入库**，它是 ABI 回归的唯一对照物。
5. **改了 Kotlin 代码但忘了 `cp` dylib**，引擎报的是运行期旧符号（如 `Nonexistent function 'phase1b_unregister' in base 'NativeHello'`），完全看不出是没复制。B7 第一次"失败"就是这么来的。在 M2-E 做成一键构建之前，任何"接口不存在"的报错都要先核对 `bin/debug/` 里 dylib 的 mtime 和大小。
6. **调试用的三个"不报错但什么都断不到"**（M2-F 实测，`logs/m2f-f1*`）：①忘带 `.dSYM` ⇒ LLDB 有函数名但没有行号和变量名；②用 CommandLineTools 的 `lldb` ⇒ 连本项目自己的可执行文件都暂停不了，必须 `DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer /Applications/Xcode.app/Contents/Developer/usr/bin/lldb`；③拿官方 `tools/Godot.app` 直接 attach ⇒ "Not allowed to attach to process"（Developer ID + hardened runtime，无 `get-task-allow`）。③ 的可复现做法是**不动原件**：`ditto tools/Godot.app /tmp/GodotDebug.app && codesign -s - --force --entitlements binding/spikes/m2f-source-breakpoint/get-task-allow.plist /tmp/GodotDebug.app`。
7. **LLDB 断点拼写**（同一批实测）：`breakpoint set` 没有 `--regex`/`--use-regex`，只有短选项 `-r`；`-r` 的正则里 `\d` 无效、模式**中部的 `$` 被当行尾锚**（K/N 符号满是 `$`，要用 `.` 通配）；`breakpoint command add … DONE` 块里一条命令失败会连 `continue` 一起中止（会话被杀），探测性命令要用 `-C <cmd>` 配 `-G true`。

---

## 6. 风险与止损

### 6.1 风险登记

| 风险 | 影响 | 缓解 | 状态 |
|---|---|---|---|
| K/N GC 与引擎所有权互不知晓 | 随机崩溃、UAF | B2/B6 早测；必要时对象只由引擎持有、Kotlin 侧仅存 `StableRef` 句柄 | **已缓解**（B2：refcount 全权引擎；B6：18,000 实例 create==free、GC 后 `stableReferences` delta=0） |
| K/N 运行时线程模型 vs Godot 多线程 | 跨线程调用崩 | 实现 `thread_enter`/`thread_exit`；M2 强制 | **回调通路已通**（spike 1：编辑器一轮 `thread_enter=5 thread_exit=5`、`frame=2`，是引擎自己调的）；**线程内跨语言调用仍未测** |
| **`.kt` → `Script` 资源无通路**（曾判为 `ResourceFormatLoaderExtension` 不存在 + `ScriptLanguageExtension` 无 `_load` + `PackedStringArray` 返回槽填不了） | **已撤销：通路存在**（spike 4）。仅剩"`PackedStringArray` 写不出"一条，影响面缩到**编辑器按扩展名认领看不到 `kt`**；加载主路径不依赖它（`_recognize_path` 早退） | 不需要补丁：`ResourceFormatLoader` 本身在 4.8-beta2 可实例化，自己派生 `KotlinFormatLoader` + `ResourceLoader.add_resource_format_loader()` 即被引擎识别（GDScript 版与 Kotlin 版同结果）。若 M3 的"编辑器新建 `.kt`"确实要非空扩展名列表，按 §6.4 规则 2 提**补 `packed_string_array` new/append proc** 的窄补丁（比补 loader 基类更小） | **已排除**（spike 4，2026-11-01）`logs/spike4-phase1f.log`+`logs/spike4-phase1g.log`；见 §6.4 记录区第一行与 `docs/M2_SCRIPT_LANGUAGE_ABI.md` §6 |
| K/N 二进制体积（M1B dylib debug 未 strip 1811856 字节；spike 1 后 1912096 字节；spike 2 后 2000496 字节；spike 3 后 2102144 字节；spike 5 后 2197184 字节，+95 KB 是方法表 + 实例注册表 + `RefCounted` 引用桥 + 格式 loader，不是回归） | 移动端包体 | release + `-Xbinary=...` 调优；量级可接受 | 待测（M3） |
| 无上游先例（K/N→GDExtension 语言集成） | 踩坑无人参考 | M1 已自建先例；`godot-dotnet` 证明 GDExtension 语言层路线本身成立 | 部分缓解 |
| 4.8 beta ABI 再变 | 重编 | API 快照入库 + proc 名运行时探测 | 已缓解 |
| K/N 无 iOS 静态库 + Godot apple_embedded 组合的符号可见性 | iOS 导出失败 | M3 首项即测 | 未测 |
| 类级重注册不可用（B7 实测：重注册后 `can_instantiate=false`） | 编辑器内热重载做不到，只能整库卸载/重启 | M2 的 reload 走 `ScriptExtension.reload`（脚本实例级），不碰 ClassDB 类注册 | **已证实，需绕开**（分类：§6.4 第一类，注册时机用法问题，不是接口缺口） |
| K/N 编译产物不能原位换码（旧函数指针仍指向旧 dylib 的代码页） | R3 级热重载不可能，M2-E 只能做到 R1 | 先按 R1 定义验收；R3 不做承诺（§0.3 第 2 条） | **未测**，预期为**第二类（工具链限制）** |
| StringName/String 生命周期误用（曾两处 UB） | 随机崩溃、检查器脏数据 | §3.1 第 7/8 条已固化；注册结构体统一由 `NativeMethodRegistration` 释放 | 已修 + B7 覆盖 |
| Kotlin↔Godot 双向引用成环 / 信号闭包捕获对象 | 提前释放或永久泄漏，M2-C 直接失败 | 复用 B6 的批次测量法；`GC.lastGCInfo.rootSet.stableReferences` 前后差为主指标 | **未测**（B2 不覆盖，见 §0.3 第 3 条） |

### 6.2 启动 M4（fork）的**触发条件**——必须是实测失败，不接受"感觉不行"

1. `ScriptLanguageExtension` 无法让 `instance_create` 返回的 ScriptInstance 在 `add_child` 路径上正确收到 `_ready`（B1/B5 失败且确认是桥接层缺失，不是我们的实现 bug）；或
2. `GDExtensionScriptInstanceInfo3` 的 refcount 回调不足以让 RefCounted 与 K/N GC 共存（B2 失败且给出最小复现）；或
3. 编辑器 `--editor --quit` 崩溃被证明只在使用 GDExtension 语言时出现且无法绕过；或
4. iOS 静态 GDExtension 无法承载脚本语言（M3 实测）。

`[已验证]` 2026-10-31 M1B 结束时：条件 1、2 未触发（B1/B5/B2 全绿），条件 3 未复现（补上反注册后 editor-quit 8/8 rc=0）。M4 仍然只是备选项。
`[已验证]` 同日 spike 1（真正的脚本语言注册）结束时：**条件 3 仍未复现**——注册了 `KotlinScriptLanguage` 之后 `--headless --editor --quit` 连续 6 次 exit=0，无 `ObjectDB instances leaked`、无 `still registered`、无崩溃/重复释放（`logs/spike1-editor-{1..6}.log`）。条件 1、2 涉及 `instance_create`/脚本实例，spike 1 未触及，仍待 M2-A 第二 spike。**目前没有任何一条触发条件成立，M4 与引擎补丁都还没被授权。**
`[已验证 2026-11-01]` spike 2 把条件 1、2 也测了：同一脚本对象反复挂/摘三次（`instance_create=3 instance_free=3 instance_create_fail=0`）、`add_child` 路径上 `ready=1 last_notification=13`、RefCounted 宿主丢弃后 `ref_dec=1` 且实例释放、退出计数 `created=2 freed=2 base_live=0`，六次编辑器起停 exit=0 无泄漏告警（`logs/spike2-run-final.log`、`logs/spike2-editor-{1..6}.log`）⇒ **条件 1、2、3 全部未成立**。剩下的第三类候选只有 `.kt` 导入通路，而它"已尝试的绕过"这件已补齐且成立（§6.4 记录区第一行）⇒ **到目前为止，没有任何一条实测证据授权 M4 或引擎补丁**。
`[已验证 2026-11-01]` spike 3（按脚本实例查方法表）没有改变这个结论：两实例反复挂/摘、显式再调 `_ready`、int 参数跨边界累积，全程 `null_instance=0`、`dispatch_error=0`、`instance_create_fail=0`，摘完 `instances_alive=0`、退出 `created=2 freed=2 base_live=0`，六次编辑器起停 0 ERROR（`logs/spike3-phase1e.log`、`logs/spike3-editor-{1..6}.log`）。期间唯一一次崩溃是**我方** `arguments_metadata=NULL` 的 ABI 用法错误（§6.4 记录区，第一类，已修）⇒ **条件 1、2、3 连续三轮 spike 均未成立**。
`[已验证 2026-11-01]` spike 4 + spike 5 之后同样没有一条成立，而且**方向是继续收窄**：spike 4 把唯一剩下的第三类候选（`.kt` 无法变成 `Script` 资源）实测**撤销**了——`ResourceFormatLoader` 在 4.8-beta2 对扩展可实例化、可注册、可加载；spike 5 修的两处（实例存裸指针、loader 不还构造引用）都是 §6.4 **第一类**，官方接口本来就够用。条件 1、2 的反向证据也更硬了：`instance_create_fail=0`、`null_instance=0`、`ref_take_fail=0`、`ref_bind_fail=0`，两实例在外部引用丢弃后照常工作、最后一个实例销毁才释放脚本（`logs/spike5-phase1h.log`），14/14 回归 exit=0、六次编辑器起停 0 ERROR（`logs/spike5-regression-editor-{1..6}.log`）。**结论：M4 与引擎补丁至今没有任何一条实测授权；`PackedStringArray` 一条如果将来在 M3 变成真实体验缺口，也只需要比"补 loader 基类"更小得多的窄补丁。**

**注意本表与 §6.4 的关系**：§6.4 的"第三类：引擎接口缺口"先落到**窄范围补丁**，不直接触发 M4。M4 的判据是"补丁已经多到影响跟主干"或本表四条之一成立。

### 6.3 项目级止损

- 若 M1B 的 B2 + B4 两项在 **两周内** 无法同时通过，暂停 Kotlin 路线，把游戏逻辑退回 GDScript/C#，Kotlin 侧只保留已验证的类绑定层作为工具库。
  `[已解除 2026-10-31]` B2 与 B4 同时通过（`failures=0`，exit=0），该止损线未触发。
- 任何时候出现"需要改引擎源码才能继续"的结论，先按 §6.4 归因，再复核 §0.2 的 123 个接口清单是否真的用尽，最后才决定是否进 M4。

### 6.4 阻碍归因三分类 `[本规格新增决策规则]`

M2 的每一项卡住时，必须先归类再决定手段——**这一条是为了防止"用 fork 消除自己的实现欠债"**：

| 类别 | 定义 | 判据 | 允许的手段 |
|---|---|---|---|
| 一、实现未完成 | 官方接口够用，是我们的绑定层/语言层还没写或写错 | 能指出缺哪个已导出的虚方法/回调，且别人（如 godot-dotnet）用同一接口做成功了 | **禁止**申请任何引擎改动 |
| 二、Kotlin/Native 工具链限制 | 接口够、引擎侧没问题，是 K/N 本身（无热换码、调试信息、静态库符号、GC 停止点） | 换一个语言运行时就会消失；与 Godot 版本无关 | 语言层绕过（如 R1 重启代替 R3 换码）。**fork 通常也解决不了**，先证明这点 |
| 三、Godot 扩展接口缺口 | 需要的能力在 C ABI / `extension_api.json` 里根本没有暴露路径，且内置模块能直接访问 | 给出具体符号/文件行号，证明该信息对扩展不可达；**并且**证明窄范围补丁无法避免 | 允许**窄范围引擎补丁**（只加导出面/转发，不动架构）；补丁累积到影响主干维护时才升级 M4 |

规则细则：
1. 每个"第三类"结论必须附**最小复现 + 具体不可达符号 + 已尝试的绕过**三件，缺一不进决策。
2. 第三类成立时**先写窄补丁，不写完整模块**。窄补丁的成本是"每次引擎升级要 rebase 几行"，M4 的成本是 §2 的 17.7k 行起步 + 长期跟主干，两者不能混谈。
3. "不 fork"不是产品目标之上的约束；但 fork/补丁也不是第一顺位手段——**判据始终是 §4 M2 的 7 项流程实测结果**。
4. 分类结论写进本表下方的记录区，随 commit 一起提交。

记录区：

| 阻碍 | 类别 | 证据 | 处置 |
|---|---|---|---|
| M2-F 变量查看：断点能命中、栈能符号化，但**对象字段读不出来**（`p _this->bumps` 失败） | **二类**（Kotlin/Native 工具链限制，不许可任何引擎补丁） | K/N 2.4.21 的 DWARF 把 `ObjHeader` 只写成 `DW_TAG_structure_type` + `DW_AT_declaration = 0x01`（无字段布局），compile unit 的 `DW_AT_language` 是 `DW_LANG_C89`；实测两条错误："Expression evaluation in pure C not supported" + "member access into incomplete type 'ObjHeader'"（`logs/m2f-f7-field-inspection.log`）。官方助手 `konan_lldb.py` 导入后只到"类型名+身份"（`godot.binding.PlayerObject@c479050`），`type_by_address` 回 `DEBUG: []`（`logs/m2f-f6-konan-lldb.log`）。同批另记两条**非阻碍**的环境事实：CommandLineTools 的 debugserver 连本项目自己的 kexe 都暂停不了（对照实验，`logs/m2f-f1-debugserver-denied.log`）；官方 `Godot.app` 是 Developer ID + hardened runtime 且无 `get-task-allow` ⇒ native attach 被拒，本次用**未触碰原件**的 `ditto`+`codesign` 副本测（`logs/m2f-f1-plain-lldb.log` 头部） | 接受为二类的**范围限制**并在文档里写死：M2-F 的支持范围 = 具名函数的文件行断点 + Kotlin 帧调用栈 + 基元值与对象身份可读，字段级展开不可读。规避手段按性价比排序：①业务对象自带 `kotlin_state()` 之类的打印方法（已验证可用，各驱动就这么打）；②用**差分**在 `x/Ngx` 里定位（可定位不可命名，F-8）；③把表条目从内联 lambda 改成**具名函数**以消除第 2 条那一类（#17 生成器判据，属一类欠债）。**不因此升级 M4**：Godot 内置调试器协议（`debug_get_stack_level_*`）是我们尚未实现的第一类欠债，它才是 C# 级"在编辑器里看变量"的正路 |
| K/N 没有反射枚举面 ⇒ "运行时扫编译好的类来生成脚本方法/属性/信号表"做不到（spike 6，#17「表从哪来」的第一道测量） | **二类**（Kotlin/Native 工具链限制，**不是**接口缺口，不许可任何补丁） | 判据是编译器而不是引擎：`import kotlin.reflect.full.*` 整条不可解析（5 次 `Unresolved reference 'full'`），`KClass.members`/`functions`/`properties`/`declaredMembers`/`constructors`/`supertypes`/`annotations`/`cast`、`KCallable.call`、`KFunction.parameters`/`kind`/`visibility` 逐条 unresolved，共 46 行错误（载体 `binding/spikes/kn-reflection-probe/KotlinReflectionProbeEnumerating.kt`，故意编译不过；证据 `logs/spike6-ktprobe-compile-errors.log` GRADLE_EXIT=1）。同一 harness 的正半区证明**非枚举**那一半可用：`::bump.name = bump`、`.returnType = kotlin.String/Unit/Float`、`(ProbePlayer::bump)(instance, 5)`、`ProbeBase::_ready` 配 `ProbeDerived` 接收者命中 override（`logs/spike6-ktprobe-reflection.log` exit 0）。按 §6.4 判据"换一个语言运行时就消失、与 Godot 版本无关"⇒ 引擎帮不上 | 语言层绕过（§6.4 二类允许的手段）：**表在构建期由源码生成**，运行时只按名字查表；派发层与 `ScriptInstanceInfo3` 那套回调一行不改。代价按类 ②记录：探针编进主 compilation 时 debug dylib +151,952 B（2,377,968→2,529,920，回滚后 md5 逐字节复原），增量已验证、**归因未测**（反射元数据 vs 死代码未裁），下一批做全引用表 vs 纯字符串表的 A/B |
| **`.kt` 文件路径无法变成 `Script` 资源** | **撤销**（spike 4 实测：不是接口缺口，是我们没找到路） | 三件套逐条被推翻或降级：①`extension_api.json`(4.8-beta2) 里 `ResourceFormatLoader` **本身** `is_instantiable=true`、`is_refcounted=true`、11 个 `_` 前缀虚方法（只 `_load` required）⇒ 扩展派生它再 `ResourceLoader.add_resource_format_loader()` 就被引擎识别；spike 4 用两个驱动分别证实（GDScript 版先回答"这是不是引擎能力"，Kotlin 版走同一路线）：`logs/spike4-phase1f.log`、`logs/spike4-phase1g.log` 都 `failures=0`+`### EXIT_CODE=0`，引擎调用顺序实测 `_handles_type`→`_get_recognized_extensions`→`_recognize_path`→`_exists`→`_get_resource_type`→`_recognize_path`→`_load`。②`PackedStringArray` 仍写不出（只有 `packed_string_array_operator_index{,_const}`），但**不在主路径上**：路径识别走 `_recognize_path`（[core/io/resource_loader.cpp:64-67](file:///Users/brian/projects/MMORPG/godot/core/io/resource_loader.cpp#L64) 早退），`_exists` 用引擎默认 ⇒ 加载成功。③绕过实验（spike 2 的 `set_script`）本来也成立 | **不开工 (a) 窄补丁，也不开工 (b) 改载体**。残余部分降级成"编辑器按扩展名认领看不到 `kt`"这一条 M3 观察项；若 M3 的"新建 `.kt`/补全列表"确实需要非空 `PackedStringArray`，届时的窄补丁是**补 `packed_string_array` 的 new/append proc**（比补 loader 基类小得多）。细节见 `docs/M2_SCRIPT_LANGUAGE_ABI.md` §6 |
| 脚本实例只存 `Script` 的**裸指针** ⇒ 外部引用一丢，挂着的脚本先于节点死亡（评审 P1） | **一类，已修**（spike 5） | 前提先在 4.8-beta2 源码核实，不是照单全收：`Object` 只存 `ScriptInstance *script_instance`（[core/object/object.h:451](file:///Users/brian/projects/MMORPG/godot/core/object/object.h#L451)），`set_script` 的 `Ref<Script>` 是局部量（[core/object/object.cpp:1050-1085](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L1050)）、`get_script()` 临时构造（:1089）、`_predelete()` 直接 `memdelete(script_instance)`（:150）；`ResourceCache` 是 `HashMap<String, Resource *>` 的**裸指针表**（[core/io/resource.h:197-200](file:///Users/brian/projects/MMORPG/godot/core/io/resource.h#L197)）⇒ `has_cached()` 为真不代表有人保命。修法照 GDScript 的模型（`Ref<GDScript> script`，[modules/gdscript/gdscript.h:350](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript.h#L350)）：扩展侧没有"持有一条 Ref"的 proc，改用 ClassDB 绑定的 `RefCounted.reference()/unreference()`（compat hash `2240911060`）经 `classdb_get_method_bind`+`object_method_bind_ptrcall`；`reference()` 回 false 即回滚创建，`unreference()` 回 true 才 `object_destroy`。`_load` 的构造引用放无锁 CAS 栈延迟到主线程 `_frame` 归还（`_load` 可能在 WorkerThreadPool 线程上，`_frame` 保证主线程） | 判据全部实测（`logs/spike5-phase1h.log`，H-a…H-f）：`ref_take=2`、`script_refs_held=2`；外部引用置空后两节点仍 `pong`、`get_script()` 仍是 `KotlinScript`、实例状态逐字节不变；`set_script(null)` ⇒ `ref_release+1`、held 2→1、`ref_destroy=0`；最后一个实例销毁 ⇒ `script_refs_destroyed=2`、held=0、`instances_alive=0`；`ref_take_fail=0`、`ref_bind_fail=0`、`base_script_gone=0`、`pending_release` 跨帧归零。回归 phase1f/1g 全绿且 `ERROR: 1 resources still in use at exit` 消失（`created=5 freed=3` → `created=5 freed=5`） |
| 调用错误分支的 `CallError.expected` 填 `-1` ⇒ 诊断文本缺失，且 `dispatch_error` 不统计类型错/未知方法（评审 P2："等于零不代表没有"） | **一类，已修**（spike 5） | `GDExtensionCallError` 语义从源码读定：`INVALID_ARGUMENT` 时 `expected` 是 **Variant 类型**，两种 arity 错误时是**参数个数**（[core/callable.h:56-69](file:///Users/brian/projects/MMORPG/godot/core/callable.h#L56)）；`Variant::get_type_name` 对负数走 `default: {}` 返回空串（[core/variant/variant.cpp:195-199](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.cpp#L195)）⇒ GDScript 打成 `from String to .`（[modules/gdscript/gdscript_vm.cpp:122-154](file:///Users/brian/projects/MMORPG/godot/modules/gdscript/gdscript_vm.cpp#L121)） | 四条真实负例都经引擎消费且文本正确（类型错/参数不足/参数过多/方法不存在），错误调用不改实例状态（前后 `kotlin_state` 逐字节相等）；计数器按类拆分 `err_invalid_method/err_invalid_argument/err_too_few/err_too_many`，`dispatch_error` = 四者之和（实测 `42 = 39+1+1+1`）。**方法论结论**：聚合计数器必须能归因，所以新增 `miss_names=` 按名直方图（`variant_stringify` 是 4.8 里 StringName→文本唯一通路）——想直接断言"一次负例 ⇒ `err_invalid_method`+1"实测失败（+2），根因是 `Object::callp` 先问脚本实例再查 ClassDB（[core/object/object.cpp:883](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L883)） |
| ~~`call_func` 的四类错误分支与 `returnVoid()` **不写返回槽** ⇒ 引擎拿到未初始化的 `Variant`（M2-B 自查发现，非新增缺口）~~ | ~~一类，已修~~ **一类，归因撤回**（写入的 `variant_new_nil` 保留为显式化；既非第二类也非第三类——是我方把一段 C++ 读错了） | 撤回依据三条源码事实：`Variant` 的成员声明是 `Type type = NIL;`（[variant.h:168](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.h#L168)），构造函数是空体 `_FORCE_INLINE_ Variant() {}`（[variant.h:874](file:///Users/brian/projects/MMORPG/godot/core/variant/variant.h#L874)）——**空体不阻止默认成员初始化器执行**；两个引擎调用点都声明 `Variant ret;`（[script_language_extension.h:949-953](file:///Users/brian/projects/MMORPG/godot/core/object/script_language_extension.h#L949)、[object.cpp:271-275](file:///Users/brian/projects/MMORPG/godot/core/object/object.cpp#L271)）⇒ 交给我们的是**活的 NIL 对象**；4.8-beta2 头文件按类型名区分两种槽契约并警告混用后果（[gdextension_interface.h:121-138](file:///Users/brian/projects/MMORPG/godot-kotlin/godot-api/4.8-beta2/gdextension_interface.h#L121)），而 `get`/`property_get_revert`/`call` 的返回槽全是"已初始化"那种（:578/:586/:595）⇒ 原判据不成立；"不写"= 回 NIL。同批另一句"先析构再构造不可用，因为读没写过的字节是 UB"也随之改写：槽是活的，`variant_destroy` 再构造**语法上可用**，只是"活且 NIL"时直接就地构造即可，所以现行写法不变。证据：`logs/m2b-phase1i.log`、`docs/M2_SCRIPT_LANGUAGE_ABI.md` §5 #2/#16、本文 §4 末尾的"返回槽初始化契约更正" | **不改代码**（改动本身无害且已全量回归绿）。改为记录正确契约 + 一处**待查项**：是否存在把带脏值的 `Variant` 交进 `get_func`/`call_func` 的引擎路径（已核实的 `Object::get`/`callp` 都是 fresh NIL）；若查出存在，就地构造必须换成 `variant_destroy` + 构造 |
| 启动阶段（SCENE initialize 内）注销扩展类触发 `ERROR: Parameter "editor_help_remove_class" is null.` | 待定（暂计第一类候选） | [gdextension.cpp:1119](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension.cpp#L1119)，TOOLS 构建里非编辑器运行时 `GDExtension::_unregister_extension_class` 的 `editor_help_remove_class` 尚未就绪；只在 spike 1 的错误路径回滚（`logs/spike1-run-negative.log`）出现，退出阶段注销同一批类无此告警；不崩、不影响验收 | 观察项，不阻塞。**`[已验证 2026-11-01]` spike 2 的确认已做**：新增的 `KotlinScript` 类每轮都注册+注销（含 base 探针实例），四种运行形态（phase1/phase1b/phase1c/phase1d）+ 6 次编辑器起停的日志里这条 ERROR **一次都没出现**（`grep -c` = 0）⇒ 维持"仅启动期回滚路径"的定性，不需要补丁，继续观察 |
| 编辑器启动时引擎额外实例化一次 `KotlinScript`（`postinitialize=1`） | 待定（暂计一类，非阻碍） | spike 2 期间用临时构造日志定位（`logs/spike2-editor-probe.log` 第 12/14 行）：base 探针是我们自己 `classdb_construct_object3` 造的（`postinitialize=0`），第二个紧随 `registerKotlinScript()` 返回之后出现，走 `ClassDB::instantiate`，调用方未查明；`created=2 freed=2` 全部在 deinitialize 前释放（`logs/spike2-editor-{1..6}.log`），非编辑器运行只有一次（我们的探针）。**`[已验证 2026-11-01]` spike 3 复核：行为未变**，六次编辑器起停仍是 `created=2 freed=2`、`instance_create=0`（`logs/spike3-editor-{1..6}.log`） | 观察项，不阻塞验收。M2-B 前确认一次调用方：**若"注册类即被实例化"是通用行为，几百个 Godot 类自动生成后会直接变成启动成本**，届时按实测结果归类 |
| 注册**带参数**的扩展类方法时 `arguments_metadata=NULL` ⇒ `classdb_register_extension_class_method` 内 SIGSEGV（spike 3 期间崩在首次编辑器加载的 `initialize` 里） | **一类，已修**（我方 ABI 用法错误，不是接口缺口） | [core/extension/gdextension.cpp:211-215](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension.cpp#L211) 在 `argument_count` 循环里逐项读 `p_method_info->arguments_metadata[i]`（[:213](file:///Users/brian/projects/MMORPG/godot/core/extension/gdextension.cpp#L213)），**头文件与引擎都没有"有参数时可为 NULL"的容忍**；M1/1B/spike 1-2 注册的方法全部无参数，所以这条一直潜伏，直到 spike 3 加 `KotlinScript.instance_state(owner_id)` 才触发。修法：`arguments.isEmpty()` 才置 NULL，否则 `nativeHeap.allocArray` 填 `GDEXTENSION_METHOD_ARGUMENT_METADATA_NONE` 并随注册记录释放（[ClassRegistration.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/ClassRegistration.kt)）；修后 `logs/spike3-link-green.log`+`logs/spike3-editor-{1..6}.log` 全绿 | 结论固化进 `docs/M2_SCRIPT_LANGUAGE_ABI.md` §3bis。**对 API 自动生成（1069 类）的硬约束：绑定器必须默认生成 metadata 数组**，否则第一次批量注册就崩 |
| spike 1 期间列出的三个 ABI 未知项（非 scalar 返回槽语义、`RequiredParam<T>` ptrcall 编码、register/unregister 共用 hash） | **一类，已消除** | 全部实测落定：`[已验证]` 就地构造合法（`Engine.register_script_language` 返回 0、`probe_state` 读回正确、6 次编辑器起停无泄漏告警）；参数槽是裸 `T*`；共用 hash 无歧义（同进程两个方法各自取 bind，分别得到 `0` 与 `32`）。见 `docs/M2_SCRIPT_LANGUAGE_ABI.md` §3bis | 结论固化进 §3.1 宽度表与 M2 写法规范，无需补丁 |

---

## 7. 许可合规

| 来源 | 许可 | 用法 |
|---|---|---|
| Godot 引擎 / `gdextension_interface.h` / `extension_api.json` | MIT | 直接依赖，头文件原样入库 |
| `kingg22/kogot` | **无授权** | 禁止复制任何文件；仅其 issue 列表作为公开风险清单 |
| `godot-rust/gdext` | MPL-2.0 | 本方案不使用；若未来使用需按文件级 MPL 义务处理 |
| Gradle wrapper 脚本 | Apache-2.0 | 从 kogot 仓库复制的仅是 Gradle 官方 wrapper 工具文件，非其实现代码 |
| 本项目产物 | 待定 | 建议 MIT，与引擎一致 |

---

## 8. 待办（按优先级）

1. ~~M1B 六项（B2/B4 为判据）~~ — `[已完成 2026-10-31]`，六项全绿，`failures=0`
2. ~~归因 editor-quit SIGSEGV~~ — `[已消除]` 反注册补齐后 8/8 rc=0；根因结论仍标"未证实"，见 §4 M1 末尾复核
3. ~~两处 StringName/String 生命周期 UB~~ — `[已修 2026-10-31]`（§3.1 第 7/8 条），M1B 重跑仍全绿；B7 覆盖新增的释放路径
4. **M2 硬约束**：类必须在 `initialize` 回调内注册完；语言层的 reload 走 `_reload_scripts`/`_reload_tool_script`，不得重注册类（§3.1 第 9 条、§4 B7）
5. **M2.0 C# 基线测量**（§4）：需要用户装 mono 版 Godot 4.8-beta2 + .NET SDK；装好后逐条跑 §4 的 7 项，产出"对标"的真实数字。**M2-F 第 6 条那条"官方 C# 用进程内软调试器、不需 native attach"的推断也在这一批顺带量掉**，别再挂着。
5bis. **移动端最小验证：不排队到 M2 收尾**（§0.4 第 6 条；外部复核指出"发布"同时被叫作 M2-G 又被推到 M3，会持续后移）。最小判据只有一条：**`androidNativeArm64` 的 `.so`（已在 [build.gradle.kts](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/build.gradle.kts) 声明但从未产出过）能被 Android 真机上的 Godot 加载，并跑通 NativeHello 级的一跳**——它验的是 K/N 工具链与链接层（§6.4 二类风险），与 M2-B/M2-A 的表生成完全解耦，可以并行开工。iOS 的 `apple_embedded` 静态链接同理紧随其后。**当前状态：未开始，未产出过任何非 macOS 产物**。
6. M2 语言层骨架（`ScriptLanguageExtension` + `ScriptExtension` + `ScriptInstanceInfo3` 26 回调），按 §4 的 M2-A…M2-G 表逐项验收，卡住就填 §6.4 记录区
   6.1 ~~M2 spike 1~~ `[已完成 2026-10-31]`：`KotlinScriptLanguage` 注册 + 引擎主动回调 + 干净注销 + 错误路径回滚四条全绿（`logs/spike1-run-3.log`、`logs/spike1-editor-{1..6}.log` 每条都带 `### EXIT_CODE=0`；证据细节见 §4 的"spike 1 实测结论"）
   6.2 ~~M2 spike 2~~ `[已完成 2026-11-01]`：`KotlinScript : ScriptExtension` + `ScriptInstanceInfo3` 的 `instance_create`/`notification` ⇒ **`NOTIFICATION_READY(13)` 已打进 Kotlin**（M2-A 机制判据达成）；§6.4 要求的绕过实验（不经 `ResourceLoader` 直接 `set_script`）结论为**成立**；同批 `ref_set_object` 写 `Ref<Script>` 返回槽已落地（`base_calls=2 base_sets=1`）。证据：`logs/spike2-run-final.log`（`PHASE1D_RESULT failures=0`）、`logs/spike2-phase1{,b,c}.log` 回归、`logs/spike2-editor-{1..6}.log` 6/6 exit=0；细节见 `docs/M2_SCRIPT_LANGUAGE_ABI.md` §4 第 2 项与本文 §4 的"spike 2 实测结论"
   6.3 ~~M2 spike 3~~ `[已完成 2026-11-01]`：`has_method`/`call` 已从写死的两个探针方法名换成**按脚本实例查 Kotlin 方法表**（[KotlinScriptMethods.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/KotlinScriptMethods.kt)）⇒ `override fun _ready()` 由**引擎自己的** `GDVIRTUAL_CALL(_ready)`（node.cpp:279）经 `has_method`/`call_func` 命中 `Player` 的 override，语言侧不再二次派发；同脚本两实例各持独立状态、int 参数跨边界累积正确。证据：`logs/spike3-phase1e.log`（`PHASE1E_RESULT failures=0`）、`logs/spike3-phase1{,b,c,d}.log` 四条回归全绿、`logs/spike3-editor-{1..6}.log` 6/6 exit=0 且 0 ERROR、`logs/spike3-link-green.log`；细节见 `docs/M2_SCRIPT_LANGUAGE_ABI.md` §4 第 3 项与本文 §4 的"spike 3 实测结论"。**两个"顺带补验项"的实测处置**：`ref_get_object` 的读方向改在 `Ref<Script>` **返回槽**上验证成立（`ref_empty=1 ref_hit=1`），**入参**读取在 4.8-beta2 无扩展可达入口 ⇒ 挪 M2-F；`get_owner_func` 的引擎调用点只有 `remote_debugger.cpp:509/:613`，属性路径不问它 ⇒ 同样挪 M2-F（spike 2 结论第 5 条的推断已在原处标注作废）。**同批修掉一个第一类 ABI 用法错误**：带参方法注册必须给 `arguments_metadata` 数组（§6.4 记录区）。
   6.3bis ~~**下一个动作 = M2-B 属性通路**~~ `[已完成 2026-11-01，见 6.6]`（前置实测 6.4 已做完，通路存在）：`get_property_list`/`set`/`get`/`get_property_type`/`validate_property`/`property_can_revert`/`property_get_revert`/`get_property_state` 八条回调 + `@Export var speed: Float` 在 Inspector 可见、改值存盘重开恢复。spike 5 之后带进 M2-B 的四件：①~~`get_script_method_list`/`get_method_list_func` 需要**构造 `Array`/`Dictionary` Variant**（4.8-beta2 无 `variant_assign`，要按 §3bis 就地构造 + `array_*`/`dict_*` proc 走），这是 M2-B 的第一处新 ABI 面~~ `[M2-B 收尾实测推翻：方法表走 C 结构体数组，只有 Script 侧三条虚拟方法要构造容器，且 4.8-beta2 用 variant_construct + variant_set_keyed + variant_call("append") 写得出，无需补丁]`；②`get_owner_func` **不是** M2-B 前置（实测无调用方，见 spike 3 第 4 条），别再为它设计判据；③§5 表 #3/#4 的 `GDExtensionPropertyInfo` 数组所有权（`free_property_list_func` 里可释放）与 `hint_string` 宽度陷阱；④**用户可 override 的引擎虚方法必须真的进方法表**——`Object::callp` 先问脚本实例再查 ClassDB（object.cpp:883），实测 `_enter_tree`/`_draw` 这类名字现在是靠 `has_method` 答 no 才没被调，一旦声明就必须能在表里查到（spike 5 的 `miss_names=` 直方图就是这条的观测口）。`[已关闭@M2-B 收尾，见 6.7]`
   6.4 ~~M2-B 前置的第二级绕过实测~~ `[已完成 2026-11-01，spike 4]`：`_create_script` + 手工 `ResourceLoader` 注册**成功**——`ResourceFormatLoader` 在 4.8-beta2 对扩展可实例化，`KotlinFormatLoader` 被引擎识别并把磁盘上的 `res://scripts/player.kt` 加载成 `Script`（GDScript 版与 Kotlin 版同结果）⇒ **窄补丁与改载体都不必开工**，§6.4 记录区第一行的第三类候选撤销，`PackedStringArray` 那条降级为 M3 编辑器可见性观察项。证据：`logs/spike4-phase1f.log`、`logs/spike4-phase1g.log`（均 `failures=0`+`### EXIT_CODE=0`）、`logs/spike4-editor-import{,-2}.log`、`logs/spike4-link-green.log`；细节见 `docs/M2_SCRIPT_LANGUAGE_ABI.md` §4 第 4 项与本文 §4 的"spike 4 实测结论"
   6.5 ~~外部评审三件（P1 生命周期 / P2 错误分支 / loader 构造引用）~~ `[已完成 2026-11-01，spike 5]`：三个都是 §6.4 **第一类**，前提逐条回源码核实后才修。实现 [RefCountBridge.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/RefCountBridge.kt) + `KotlinScript.kt` + `KotlinScriptMethods.kt`；驱动 `phase1h.gd`（H-a…H-f）。评审要求的两条补验已实测成立：外部脚本引用全丢后两个节点照常工作、最后一个实例销毁才释放 Script；四条错误负例经引擎产出正确诊断且不改变实例状态。同批修正 `returnString()` 的注释（`variant_assign` 缺失不等于"只能覆盖构造"，已初始化槽可"先析构再构造"，M2-B 属性返回时实测）。证据：`logs/spike5-phase1h.log`（`PHASE1H_RESULT failures=0`、`### EXIT_CODE=0`）、`logs/spike5-regression-*.log`（phase1/1b/1c/1d/1e/1f/1g/1h + editor×6 共 14 条 exit=0，`logs/spike5-link-green.log`）；细节见 `docs/M2_SCRIPT_LANGUAGE_ABI.md` §4 第 5 项与本文 §4 的"spike 5 实测结论"。**评审同时确认"仍未证明"的一条继续算在 M2-B 账上**：本轮仍是手写编译类的派发验证，"用户写一个独立 `.kt` 就能自动生成注册信息并参与构建"还没被证明。
   6.6 ~~M2-B 属性通路（Inspector + 存盘重开）~~ `[已完成 2026-11-01]`：七条回调（`set`/`get`/`get_property_list`/`free_property_list`/`validate_property`/`property_can_revert`/`property_get_revert`）实现并实测，`get_property_state`/`get_property_type` 按源码判定**不需要**（理由与出处见 §4 的"M2-B 实测结论"第 4 条）。验收两端都取到实证：`logs/m2b-phase1i.log`（I-a…I-h `failures=0`、`### EXIT_CODE=0`、dylib `230c38b5a80803ec54de08ce6e8afc84`）证明元数据/顺序/隔离/拒写/revert/存盘文本/重开恢复；`logs/m2b-editor-probe.log` 证明**编辑器进程**里 `EditorInspector` 为该实例建出的行含 `speed`、`lives`（headless `--editor` + `EditorPlugin`，这是唯一无 GUI 也能跑到编辑器代码的通路）。回归 14/14 全绿且 ERROR 集与 spike 5 基线逐条相同（`logs/m2b-regression-*.log`），另有 `call_func` 各分支统一写 NIL 的显式化改动（当初记作"修掉一处未初始化返回槽的既有 UB"，2026-11-01 复核**撤回该归因**、改动保留，见 §4 末尾的更正块）。**~~下一个动作 = M2-B 收尾（信号半区）~~ `[已完成，见 6.7]`**；`variant_construct` 的属性强转对齐等用户拍板（见 §4 M2-B 行的第 ③ 条语义差）。
   6.7 ~~M2-B 收尾：方法/信号列表 + Connections 面板能选到 Kotlin 方法~~ `[已完成 2026-11-01]`：实例侧 `get_method_list_func`/`free_method_list_func`（C 结构体数组，按类常驻 + free 计数，与属性表同一条所有权规则）与 `Script` 侧 `_get_script_signal_list`/`_has_script_signal`/`_get_script_method_list` 三条 no-op stub 换成真答复，新增 [GodotContainers.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/src/nativeMain/kotlin/godot/binding/GodotContainers.kt) 负责往引擎给的活 `Array` 里追加 `Dictionary`；`ScriptSignal`/`ScriptArg` 承载信号声明，`_enter_tree`/`_exit_tree`/`_get_property_warning`/`_is_read_only` 真的进表。判据取连接面板自己的三条通路（`si->get_method_list` / `get_script_signal_list` / `_filter_method_list` 的元数与类型算术）加 `connect`→`emit_signal`→`kotlin_state` 的语义级实证。证据：`logs/m2bj-phase1j.log`（J-a…J-e `failures=0`、`### EXIT_CODE=0`、dylib `2a2106f9da7f1f6cdb3e43cab3345422`）、回归 10/10 驱动 `logs/m2bj-main.log`+`logs/m2bj-phase1{b..j}.log` 全 exit=0 且 `failures=0`（phase1i 里新加的 carry-forward 断言同批重跑）、6/6 编辑器会话 `logs/m2bj-editor-{1..6}.log` 0 ERROR 0 leak、构建 `logs/m2bj-link-green.log`；细节见 `docs/M2_SCRIPT_LANGUAGE_ABI.md` §5 表 #10/#11 与本文 §4 的"M2-B 收尾实测结论"。**未取到的实证只有一条**：面板 widget 的 GUI 渲染（headless 里 `ConnectionsDialog` 从不构造，`method_list=0`）⇒ 需要一次人工编辑器核对。**下一个动作 = M2-B 的"表从哪来"**：把 `playerScriptClass` 这 8 方法 + 2 属性 + 1 信号从手写常量改成由 `.kt` 编译产物生成（M2-A 判据里唯一没闭合的一条），并把 `Signal`/`Callable` 属性通道与 `_get_script_property_list`/`_get_property_default_value`/`get_method_argument_count_func` 三条残余按上面第 7 条的归属推进 M2-C。`[已拆分为 6.8（测量，已完成）+ 6.8 末段（生成器实现，进行中）]`
   6.8 ~~spike 6：K/N 反射能力测量（6.7 末尾"表从哪来"的第一道测量）~~ `[已完成 2026-11-01]`：**结论 = §6.4 第二类，路线 = 构建期从源码生成表，派发层不动**。载体 [KotlinReflectionProbe.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/spikes/kn-reflection-probe/KotlinReflectionProbe.kt)（可编译的正半区，34 行读数 exit 0）与 [KotlinReflectionProbeEnumerating.kt](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/spikes/kn-reflection-probe/KotlinReflectionProbeEnumerating.kt)（**故意编译不过**的负半区，46 行 unresolved），两者都放在所有 source set 之外、靠临时拷贝运行，`binding/build.gradle.kts` 净变更为零。证据：`logs/spike6-ktprobe-reflection.log`、`logs/spike6-ktprobe-compile-errors.log`；结论细节见 §4 末尾的"spike 6 实测结论"与 §6.4 记录区的新行。**下一批（#17 的实现）判据**（外部复核给定的验收条款，逐条要量，不接受"看起来生成了"）：`.kt` 源码 → Gradle 期生成器 → 生成的 `ScriptMethod`/`ScriptProperty`/`ScriptSignal` + 分派表，删掉 `playerScriptClass` 的手写常量，新增 `phase1k` 驱动。判据八条：①**新增、改名、删除** Kotlin 方法后引擎列表同步变化，且**旧生成文件不残留**；②属性默认值、可写性、类型与信号参数**来自源码**；③生成代码**实际调用用户类**，不再执行另一份手写镜像逻辑；④**Kotlin 编译失败时构建失败**，不能继续部署旧 dylib 还显示成功；⑤干净构建与增量构建**都能复现**；⑥生成器**明确声明支持的 Kotlin 语法范围**——只用文本匹配抓声明不足以支撑完整 Kotlin 类型系统，范围外的写法要报错而不是静默漏掉；⑦按 M2-F 第 2 条的实测：**每个方法生成具名函数**（不是内联 lambda），否则行断点落不准；⑧顺带做一次全引用表 vs 纯字符串表的体积 A/B（上面第 4 条那个 +151,952 B 的归因还没量）。
   6.9 ~~M2-F 源码断点探针（外部复核要求"现在就做，不要只写可提前"）~~ `[已完成 2026-11-01]`：**判据部分成立**——具名函数的文件行断点命中、Kotlin 帧调用栈全符号化、基元业务值可读（`<set-bumps>` 处 `(long) <set-?> = 3/7`，与 phase1e 的断言对齐）；**对象字段不可读**（DWARF 只前向声明 `ObjHeader`、无表达式求值）⇒ §6.4 **二类**，另加两条环境前置（Xcode 的 LLDB；引擎要允许 attach，官方发行版需重签名副本）。同时量出两条流程要求：Darwin 的 DWARF 在 `.dSYM` 里 ⇒ **dylib 与 dSYM 必须一起部署**（已写进 §4 M2-G 行与本节 §5）；表条目的**内联 lambda** 会让行断点落到 `$init_global`/注释行 ⇒ **生成器必须出具名函数**（已写进下面 6.8 末段的判据）。证据：`logs/m2f-f1-plain-lldb.log`、`logs/m2f-f1-debugserver-denied.log`、`logs/m2f-f3-hit-and-locals.log`（7 次 `_ready` 命中 + `PHASE1E_RESULT failures=0`）、`logs/m2f-f4-lambda-locals.log`（15 次 lambda 命中）、`logs/m2f-f5-business-value.log`、`logs/m2f-f6-konan-lldb.log`、`logs/m2f-f7-field-inspection.log`、`logs/m2f-f8-raw-memory.log`；harness 与复现步骤 [binding/spikes/m2f-source-breakpoint/](file:///Users/brian/projects/MMORPG/godot-kotlin/binding/spikes/m2f-source-breakpoint/)（`f1/f3/f4/f5/f6/f7/f8.lldb`，净变更为零：不进 source set）；结论全文见 §4 末尾"M2-F 源码断点探针实测结论"。**本行没做完的部分要说清**：Godot 内置调试器协议（`debug_get_stack_level_*`/`debug_get_variable_*`、`EditorAdapter` 转发）仍未实现，IDE 前端路线未定，热重载未测，`get_owner_func` 与 `Ref<Script>` 入参读取两条缺口仍挂在 M2-F。
7. M1B 遗留的测量缺陷：`gc_heap_bytes` 批间复读。若 M2 需要逐批堆趋势，改为读 `GC.lastGCInfo.epoch` 前后差，或在每批后强制 `collect_garbage()`
8. K/N 二进制体积：release link + strip 后重新量一次（当前 debug 2,377,968 B = md5 `2a2106f9…`，M2-B 收尾后实测，不是发布数据；spike 6 另测得"把一个反射探针编进主 compilation"要 +151,952 B，见 §4 spike 6 结论第 4 条——归因未测，自动生成器铺开引用前必须先量这一条）
9. 本地引擎源码在 `../godot`（`4.7-stable-3417-g95c0fa5fe8`）。查机制可以用，但**每次引用都要重新区分"这份 checkout 的写法"和"4.8-beta2 的实测行为"**，不要混为一谈
10. 远端仓库：`git@github.com:privchat/godot-kotlin.git`（2026-11-05 用户指定并授权推送 `main`）；只有实际推送并核对远端提交后才能声称已备份。
