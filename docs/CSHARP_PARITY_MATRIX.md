# Godot Kotlin ↔ Godot C# 能力对等矩阵

- 目标引擎：Godot 4.8-beta2（固定，官方编辑器 `tools/Godot.app`，引擎源码 `../godot`）。
- 参考基线：Godot .NET (C#) 语言集成。C# 是参考，不是上限：本项目可以要求更高，也不把 C# 的限制自动当作豁免。
- 范围：Godot 的引擎语言集成与开发/发布工作流，**不是**移植 .NET 生态（NuGet、LINQ、ASP.NET 不在矩阵内）。
- 平台：macOS ARM64（主线）、iOS Simulator ARM64、iOS ARM64 真机、Android ARM64、C# 另支持的 Windows/Linux 桌面目标（记录实际验证状态）。
- 本文件是唯一的完成判据来源。条目只有在"实现 + 对应平台实测证据"同时成立时才是 `完成`；没有证据不打勾；不把缺口移到未来、不改为"不适用"。

## 状态口径

| 状态 | 含义 |
|---|---|
| 未开始 | 无实现、无用例 |
| 实现中 | 有代码在推进，未达可回归状态 |
| 代码完成 | 编译通过、有驱动用例但未跑完整回归 |
| 桌面验证 | `dev.py check`/`verify-*` 对应会话实际通过（退出码 + 结果标记 + 尾态） |
| iOS模拟器验证 | `ios_simulator.py probes`/`check` 实际通过 |
| 发布验证 | Release/导出模板/去源码/真机其中之一实测通过（需注明是哪一项） |
| 外部阻塞 | 缺设备/签名/凭据/外部下载，已列出具体缺项 |
| 完成 | 该平台矩阵要求的全部证据齐备，且已写清未证明面 |

证据名：`desktop:check@<部署哈希>`＝桌面全回归第 N 场；`desktop:<会话名>`＝单场；`ios:probes`；`logs/development/*.log`。

## C# 对照环境状态

`dotnet` SDK 未安装，本机 `tools/Godot.app` 是 GDScript 版而非 .NET 版。C# 列的"实测"因此分两种标注：**[C#实测]** 需要在同版本 .NET 编辑器里跑对照工程才能填；**[C#文档]** 依据 4.8-beta2 引擎源码（`modules/mono/`、`CSharpLangSource` 生成器）与官方文档读出的行为，未在本机跑过。本矩阵在 C# 环境就绪前不接受"完成"以外的乐观标注；`TODO.md` C#-1 跟踪该环境。

---

## 1. 类型化 Godot API（自动生成）

C# 基线：`modules/mono/godotSharp/SourceGenerator` 从 `extension_api.json` 为**每一个** ClassDB 类生成强类型 C# 类（含 `new()`）、每一个单例、每一个内置结构体（`Vector2`/`Transform3D`/`Rect2i`/…）、每一个枚举、虚方法与事件信号；`Variant` 与强类型互转。

| 能力 | 触发动作 | C# 基线 | Kotlin 要求 | 状态 | 证据 / 缺口 |
|---|---|---|---|---|---|
| 1.1 生成器输入固定 API 描述 | 构建时读 `godot-api/4.8-beta2/extension_api.json` | [C#文档] 同一 JSON 驱动全部生成 | 同一文件为唯一来源，禁止手写镜像表 | 未开始 | 文件已在库内；尚无生成器消费它 |
| 1.2 类覆盖：Object/RefCounted/Node/Resource/Control | 用户 `class Mover : Node2D` 并能调用该类任意 public 方法 | 全类全方法 | 先覆盖 A 级（Node/Resource/Control/2D/3D），逐类报告覆盖与不支持原因 | 实现中 | 现仅手写 `Node/Node2D/RefCounted/GodotScript` 的少数方法（`NodeAccess`/`scripting/Node.kt`）；`desktop:creation_smoke` 只证明已有子集 |
| 1.3 2D/3D 节点与变换类型 | `position/rotation/scale/globalPosition`；`Node3D` + `Transform3D` | 全 | Vector2/Vector3/real_t 编组已实测（float32 快照），3D 类未覆盖 | 桌面验证(子集) | `desktop:creation_smoke`、`desktop:regression-1i`；`[C#实测]` 未做 |
| 1.4 数学/内置结构体 | `Vector2 + Vector2`、`Rect2`、`Color`、`Transform3D` | 全 ~40 个 builtin | 至少 Vector2/Vector2i/Rect2/Color/Transform2D/Transform3D 可跨界、可作属性 | 未开始 | 现仅 `Vector2`（作返回值/加法已实测）；`Vector2` 作方法参数/返回以外的面未测；`docs` §3.1 记录 real_t=float |
| 1.5 动画 | `AnimationPlayer`、`play()`、`current_animation` 读写 | 全 ClassDB 面 | 至少 Animation/AnimationPlayer/AnimatedSprite2D 类型化可用 | 未开始 | 无用例 |
| 1.6 物理 | `Area2D.body_entered` 连接、`PhysicsDirectSpaceState` 查询 | 全 | 信号参数为对象的引擎声明信号已能接收（S 组测非物理信号）；物理信号实测缺 | 实现中 | `desktop:signal_args_probe` S 组证明引擎信号接收形状；2D 物理信号对象参数 `[未验证]` |
| 1.7 音频 | `AudioStreamPlayer.play()`、`AudioStream` 资源加载 | 全 | 类型化 + 资源路径加载实测 | 未开始 | — |
| 1.8 输入 | `Input`/`InputEventKey`、`_input/_unhandled_input` 虚方法 | 全 + 事件类型化 | 虚方法派发已通（生命周期），输入事件对象跨界未测 | 实现中 | 生命周期 override 有 `desktop:regression-1i`；`_input(event: InputEvent)` 无条目 |
| 1.9 文件与资源 | `ResourceLoader`/`FileAccess`/`DirAccess` | 全 | 类型化入口 + 主线程约束写明 | 未开始 | 现有 `.kt` loader 是语言自身通道，不是用户 API |
| 1.10 容器 API | `GodotArray<T>`/`GodotDictionary` | 是（且 `List<T>` 直用） | Kotlin `List/Map` 已双向；元素规则封闭（4 标量 + 3 对象类） | 桌面验证 | `desktop:array_probe`、`desktop:object_list_probe`；缺口见 1.11 |
| 1.11 容器扩展 | `List<Object>`、`StringName` 跨界、嵌套容器 | 是 | `StringName` 声明类型 + `List<Object>`（引擎基类作元素类）+ 类型化 `Array[Node2D]` 参数断言 | 桌面验证 + iOS模拟器验证 | `desktop:boundary_probe@eabd11ccdd7eb0a8`、`ios:probes:boundary_probe`（A–O，`failures=0`、8 条预期 ERROR、清理归零）；**嵌套容器仍缺**（生成器拒 `List<List<Long>>`），归 1.10/1.11 尾项 |
| 1.12 枚举 | 每个 Godot 枚举是 C# 枚举并可用于方法/属性 | 全 | 至少常用枚举（`Side`、`HorizontalAlignment`、`Error`、`Variant.Type`）有 Kotlin 表示与跨界规则 | 未开始 | 现在方法签名只认 `engineTypes` 表内类型 |
| 1.13 StringName / Callable / Signal 类型 | `SignalName`、`Callable`、`signal += handler` | 是 | `Callable` 与 `StringName` 双向（参数/返回/容器元素/信号参数）已实测；引擎 `Signal` 对象未 | 桌面验证 + iOS模拟器验证 | `desktop:callable_probe`、`desktop:boundary_probe@eabd11ccdd7eb0a8`（`StringName` 参数+返回+发射+元数据四格）、`ios:probes:boundary_probe`；`Godot.connect` 的 target 已放宽到 `GodotObject`（对应 C# `GodotObject.Connect`）；引擎 `Signal` 对象作值仍未开始 |
| 1.14 单例 | `Engine.TimeScale`、`OS`、`ProjectSettings` | 全 | 类型化单例访问入口 | 未开始 | `global_get_singleton` proc 已在 `Gd`，无用户 API |
| 1.15 虚方法/override | `override void _Draw()`、`_Process(double)` | 全部 ClassDB virtual | `@ScriptMethod`-级：已支持声明的 4 个生命周期；其余靠方法表匹配 | 桌面验证(子集) | `_ready/_process/_enter_tree/_exit_tree`；`_input/_draw/_notification` 未 |
| 1.16 覆盖率与不支持原因报告 | 构建产物 | C# 无（全生成），本项目要求有 | 每类/每方法：已生成、跳过原因、待办 | 未开始 | 依赖 1.1/1.2 |

## 2. Kotlin 源码与生成

C# 基线：Roslyn 语义分析 + source generator，支持任意 C# 语法；`partial class` 跨文件、继承 Godot 类链、重载、默认参数、泛型、属性访问器、`[GlobalClass]`/`[Tool]`/`[Icon]`/`[Export]`/`[Signal]`/`[Rpc]`。

| 能力 | 触发动作 | C# 基线 | Kotlin 要求 | 状态 | 证据 / 缺口 |
|---|---|---|---|---|---|
| 2.1 声明来源 | 编译用户脚本 | Roslyn 语义 | 现逐行文本子集（`script-tables.gradle.kts`）；目标：编译器语义或等价源码分析 | 实现中 | README 已写明子集与拒绝项；无完整 Kotlin 语法 |
| 2.2 每文件一行列约束 | `items.sortedBy { it.key }` | 无 | 每行至多一个花括号 ⇒ 无内联 lambda（README 记录） | 未开始 | 这是 2.1 的第一块绊脚石，须随语义分析一起消失 |
| 2.3 多文件一个类 / partial | `partial class` | 是 | 需等价（多文件贡献同一注册类）或明确不支持理由 | 未开始 | — |
| 2.4 脚本继承链 | `class A : B() where B : Node2D` | 是 | 生成器现只认 `: GodotScript()` / `: Node2D()` 两种拼写 | 未开始 | `script-tables.gradle.kts:525` 的 `baseSuffix` 列表 |
| 2.5 重载 | 同名不同参 | 是 | 引擎按名查找（`ScriptClass.lookup`），需决定拒绝或按 arity 分发 | 未开始 | — |
| 2.6 默认参数 / vararg | `fun f(a: Long = 1)` | 是 | 现在生成期直接拒绝 | 未开始 | `parseMethod` 的两条 report |
| 2.7 泛型 | 泛型方法/类 | 受限（`[Export]` 对泛型有约束） | 至少支持用户脚本不因此不可编译；边界类型仍封闭 | 未开始 | — |
| 2.8 可空性与 null 语义 | 参数传 null | 引用类型可 null | 现对象参数 null ⇒ `INVALID_ARGUMENT` 拒绝；需与 C# 行为对齐或说明更严格 | 桌面验证(现状) | `desktop:refcount_probe` R-g；对齐结论待写 |
| 2.9 属性访问器 | `public int X { get; set; }` | 是 | `@Export var` 已有；计算属性（getter/setter 体）未支持 | 实现中 | `desktop:editor-placeholder-check` |
| 2.10 注解支持面 | `[Tool]`、`[GlobalClass]`、`[Icon]`、`[Rpc]` | 是 | `@Export`/`@Signal` 有；其余缺 | 实现中 | 见 3.x |
| 2.11 跨脚本调用 | `other as Enemy` / `GetNode<T>` | 是 | 生成的 `asPlayer()/asEnemy()` + `getNodeOrNull` 已实测 | 桌面验证 | `desktop:typed-node`、`desktop:regression-1i` |
| 2.12 拒绝静默回退 | 未编译路径挂载 | 是 | 路径注册表精确匹配，miss 即失败 | 桌面验证 | `desktop:revision_probe`、`desktop:automatic_loader` |
| 2.13 业务类真编入库 | 构建 | 是 | `src/scripts/kotlin` 进 `nativeMain` 源集，生成表调用同一声明 | 桌面验证 | 生成器头注 + 全部探针 |

## 3. 编辑器集成

C# 基线：新建/挂载 `.cs`、Inspector 对全部导出类型（标量、对象、资源、数组、字典、枚举、`Callable`? ）、hint 与默认值、UndoRedo、保存重开、Connections dock 可连脚本方法并可真实调用、`[Tool]` 脚本在编辑器执行与预览、`[GlobalClass]` 出现在类型选择器、外部 IDE（Rider/VS）补全与诊断、错误在编辑器可见。

| 能力 | 触发动作 | C# 基线 | Kotlin 要求 | 状态 | 证据 / 缺口 |
|---|---|---|---|---|---|
| 3.1 从编辑器创建 .kt | Script > Attach / New Script | 是 | 模板生成合法 `.kt`（当前子集内） | 未开始 | TODO A4 line-63 |
| 3.2 Inspector 标量属性 | 编辑 speed/lives/title/active | 是 | 已实测（占位实例路径） | 桌面验证 | `desktop:editor-placeholder-check`（无 GUI 外观/鼠标实测） |
| 3.3 Inspector 对象/资源属性 | 拖一个 Node/Resource 进槽 | 是 | 属性通道不承载对象（`exportable=false`） | 未开始 | TODO A3/A4；本矩阵第一批实现项 |
| 3.4 Inspector 容器属性 | 数组/字典行编辑 | 是 | 同上 | 未开始 | 同上 |
| 3.5 提示与默认值 | range/enum/placeholder，默认值可 revert | 是 | range 已有（仅 UI 提示），默认值=revert 基线已实测 | 桌面验证 | `desktop:editor-placeholder-check` |
| 3.6 撤销重做 | Inspector 改值后 Ctrl-Z | 是 | 已通过编辑器 UndoRedo 探针 | 桌面验证 | 同上；GUI 鼠标路径未测 |
| 3.7 保存重开 | 存盘→重开→值仍在 | 是 | 已实测 | 桌面验证 | 同上 |
| 3.8 Connections 面板 | 面板里选 Kotlin 方法并连接、真实调用 | 是 | 未支持（GUI）；需 `siGet` 方法回退 + 可调用性 | 未开始 | TODO A4 line-61 |
| 3.9 工具脚本 | `[Tool]` 等价 + 编辑器执行 | 是 | 全部 Kotlin 脚本为非工具脚本 | 未开始 | TODO A4 line-60 |
| 3.10 全局类识别 | `[GlobalClass]` 进类型选择器 | 是 | `global_script_class_cache.cfg` 有生成，实际编辑器识别未验收 | 实现中 | `.godot/global_script_class_cache.cfg` 存在 |
| 3.11 外部 IDE 入口 | Rider/VS 打开、补全、诊断 | 是 | Gradle/Kotlin/Native 工程可被 IDE 打开；无补全/诊断接入说明 | 未开始 | — |
| 3.12 编辑器内错误定位 | 编译失败显示文件:行 | 是 | `build` 输出真实 `.kt:行号` | 桌面验证 | `desktop:verify-failure` |

## 4. 构建与开发循环

| 能力 | 触发动作 | C# 基线 | Kotlin 要求 | 状态 | 证据 / 缺口 |
|---|---|---|---|---|---|
| 4.1 干净目录一键初始化 | clone → build → run | `dotnet build` + 编辑器 | `dev.py build/run/check` 一条命令；含首次扩展导入 | 桌面验证 | `dev.py check`（本机 47 场 @`e9131ee63a809b94`）；干净克隆复现待做（C-7） |
| 4.2 增量构建 | 改一个脚本 | 是 | Gradle 增量 + 生成表 wipe/regen | 桌面验证 | `dev.py build` 两轮 |
| 4.3 失败保留旧部署 | 编译错误 | 是 | 已实测 | 桌面验证 | `desktop:verify-failure` |
| 4.4 产物/源码/符号一致 | 部署校验 | 是 | 库 SHA-256、脚本字节、dSYM UUID | 桌面验证 | `dev.py build` 校验行 |
| 4.5 编辑器打开时重编译 | 编辑器不关重跑 | 支持（需允许重载） | 目前拒绝覆盖被占用库；安全重编译流程未验收 | 未开始 | TODO C-6 |
| 4.6 运行态换码 | 游戏运行中换码 | C# hot reload 有限制 | 逐项区分：重启 / 场景保留 / 运行态迁移 / 机器码换代；不以 `_reload` 存在当证据 | 未开始 | README 明确"每次运行是新进程" |

## 5. 调试

| 能力 | 触发动作 | C# 基线 | Kotlin 要求 | 状态 | 证据 / 缺口 |
|---|---|---|---|---|---|
| 5.1 用户源码断点 | Godot 调试器/IDE 下断 | 是 | 引擎加载库内 `.kt` 断点已实测 | 桌面验证(部分) | `docs` M2-F；`binding/spikes/m2f-source-breakpoint` |
| 5.2 单步 | step over/into | 是 | 未验收 | 未开始 | — |
| 5.3 调用栈 | break 时看栈 | 是 | 部分实测 | 桌面验证(部分) | M2-F 记录 |
| 5.4 参数/局部变量 | 读值 | 是 | 基元部分可读 | 桌面验证(部分) | M2-F：对象字段展开不算完成 |
| 5.5 对象字段展开 | 看 this 的字段 | 是 | 未支持 | 未开始 | TODO C-5 |
| 5.6 异常诊断 | 用户异常栈 | 是 | 边界捕获 + `boundary_sites` 直方图 + 一行报告 | 桌面验证 | `desktop:fault_probe` 四模式；栈信息未含 Kotlin 行号（缺口） |
| 5.7 Godot 调试器/IDE 路径 | 编辑器 debugger 面板看到脚本错误 | 是 | 未验收 | 未开始 | — |

## 6. 安全与生命周期

| 能力 | 触发动作 | C# 基线 | Kotlin 要求 | 状态 | 证据 / 缺口 |
|---|---|---|---|---|---|
| 6.1 引用责任 | 参数/返回值寿命 | GC + IDisposable | 借用为默认，持有必须显式且登记属主；环无自动救济 | 桌面验证+iOS | `desktop:refcount_probe`、`desktop:thread_ref`、`ios:probes` |
| 6.2 换装/回收 | `set_script` 换脚本 | GC 处理 | 旧 incarnation 凭证失效、按脚本身份回收 | 桌面验证 | `desktop:defect_probe`（443 断言） |
| 6.3 闭包/Callable/信号所有权 | 连接、断开、宿主先死 | 事件 + GC | 三态（借/留存/手发）+ `siFree` 回收 | 桌面验证+iOS | `desktop:closure_probe`、`desktop:callable_probe`、`ios:probes` |
| 6.4 异常边界 | 用户代码抛出 | C# 异常上抛到 GDScript | 四个入口全部 `userBoundary` 守卫 | 桌面验证 | `desktop:fault_probe` |
| 6.5 后台加载线程 | `load_threaded_request` | 引擎侧线程限制 | 共享表 + 进程级互斥；`_load` 确在 worker 线程实测 | 桌面验证 | `desktop:threaded_load` |
| 6.6 线程支持边界 | 用户自起线程调引擎 | 禁止（main thread checks） | 文档禁止 + 跨线程引用四类实测；**并发**取还未测 | 桌面验证(子集) | `desktop:thread_ref`（串行交错）；`[未验证]` 并发 |
| 6.7 跨线程信号发射 | worker 上 `emit_signal` | 引擎报 main-thread 违规 | 未支持，需明确拒绝或安全投递 | 未开始 | TODO A3 line-54 |
| 6.8 重复造拆/场景切换 | 长跑 | GC | 600 轮 + 100 换装 + 200 孤儿；账本增量与闭合等式 | 桌面验证 | `desktop:stress_probe`；碎片/Release/移动端未测 |
| 6.9 退出顺序与残留 | 忘记 `free()` | GC | 六种残留逐数核对（引擎报告条数 + 尾态） | 桌面验证 | `desktop:leak-*`（6 case）；`deinitialize` 之后销毁路径未证明 |
| 6.10 ABI 见证 | 双精度构建 | 无此问题 | `reportAbiWitness()` 查 `CaretInfo`，双精度拒绝注册 | 代码完成 | 拒绝分支本身未实测（无 double 构建） |
| 6.11 bind/CONNECT_PERSIST 尾参 | `connect(cb, flags)` 带绑定参数 | 是 | 尾部参数进 `SignalArgs` 未支持 | 未开始 | TODO A3 line-54 |

## 7. 发布

| 能力 | 触发动作 | C# 基线 | Kotlin 要求 | 状态 | 证据 / 缺口 |
|---|---|---|---|---|---|
| 7.1 macOS 可运行应用 | 导出 | 是 | 未做导出（只有编辑器运行） | 未开始 | 桌面目标实测缺口 |
| 7.2 iOS Simulator 应用 | 导出+安装+启动 | 不支持模拟器（C# 桌面/移动真机） | 已实测：双脚本、互调、信号、属性重读、按钮、逐帧 | iOS模拟器验证 | `ios_simulator.py run/check` + 截图 + JSON |
| 7.3 iOS 完整探针 | 四场同源探针在模拟器 | — | defect/Callable/对象容器/信号参数四场全绿 + 尾态归零 | iOS模拟器验证 | `logs/development/ios-probes.json`；不等于系统终止时的完整 shutdown |
| 7.4 iOS 真机 | 设备安装运行 | 是 | 需设备+签名 | 外部阻塞 | 缺项：已配对 iPhone 设备（`devicectl` 无设备）与开发者签名 |
| 7.5 Android APK 运行 | 构建+安装+运行两个脚本 | 是 | `.so` 链接通过，APK 未运行 | 代码完成(仅库) | `logs/development/android-reference-fixes.log`；缺 APK 集成与设备/模拟器实测 |
| 7.6 Release 构建 | Debug/Release 两套 | 是 | Release 未构建 | 未开始 | — |
| 7.7 去源码包 | 移除 `.kt` 后场景仍可加载 | C# 用 dll | 需保留路径/类映射，不打包完整源码 | 未开始 | TODO B line-83 |
| 7.8 符号化崩溃 | 崩溃栈可解析 | 是 | dSYM 部署与 UUID 校验有；实际符号化一次崩溃未做 | 未开始 | — |
| 7.9 启动耗时与包体 | 记录 | 是 | 未记录 | 未开始 | — |
| 7.10 其他桌面目标（Windows/Linux） | 导出 | 是 | 矩阵条目，状态如实：未开始 | 未开始 | Kotlin/Native 交叉目标另需评估 |

## 8. 可交付

| 能力 | 状态 | 证据 / 缺口 |
|---|---|---|
| 8.1 支持范围文档（API + 语言子集 + 平台） | 实现中 | README/TODO 已细，缺矩阵化的 1.x/2.x 缺口清单一致版本 |
| 8.2 端到端样例（可跑的示例游戏） | 桌面验证(子集) | `test-project` 示例 + `desktop:visual`；缺"教程式"最小样例说明 |
| 8.3 版本兼容检查 | 桌面验证 | `get_godot_version2` 校验 + 固定 extension_api（`dev.py`） |
| 8.4 干净构建可复现 | 未开始 | `tools/` 二进制不入库；iOS 模板构建命令已记录（README） |
| 8.5 验收脚本 + 持续集成 | 实现中 | `dev.py check`/`verify-*`/`ios_simulator.py` 齐；无 CI 配置文件 |
| 8.6 版本化发布包 | 未开始 | — |

---

## 缺口清单 → 依赖顺序

按依赖排序的可验收批次（每批 = 实现 + 驱动用例 + 桌面回归 + 关键批次 iOS 探针 + 文档 + 提交）：

1. **B1 边界类型补全（1.11/1.13）——已完成（2026-11-03）**：`StringName` 作声明类型（参数、返回、发射、元数据）、`List<GodotObject>`/`Map<String, GodotObject>`（引擎基类作元素类）、类型化 `Array[Node2D]` 参数的专门断言，外加 `Godot.connect` 的 target 放宽到 `GodotObject`。证据 `desktop:boundary_probe`（48 场全绿，哈希 `eabd11ccdd7eb0a8`）与 `ios:probes`（5 场）。**同批遗留**：嵌套容器（`List<List<Long>>`）仍在生成器处被拒 → 归 1.10/1.11 尾项，随 B4 一起看是否由生成器改造顺带解决。
2. **B2 `siGet` 方法回退（3.8 前置）**：`obj.method_name` 在 Kotlin 脚本节点产出真实 `Callable`；同批验证 Connections 面板可列可连。
3. **B3 对象与容器作 `@Export`（3.3/3.4）**：属性通道承载对象/资源/容器（含占位实例与编辑器路径）。
4. **B4 API 自动生成地基（1.1/1.2/1.16）**：`extension_api.json` → 类型化类生成器 + 覆盖率报告；先落地一类真实资源/控件面（1.5/1.7/1.9 之一）。
5. **B5 语义源码分析（2.1/2.2/2.4/2.5/2.6）**：去掉逐行子集（含每行一花括号禁令），支持继承链与内联 lambda。
6. **B6 发布（7.1/7.5/7.6/7.7/7.8）**：Android APK 运行、macOS 导出、Release 与去源码。
7. **B7 调试与编辑器循环（5.2/5.5/4.5/4.6/3.9）**。
8. **B8 C# 对照环境（矩阵 C# 列 [C#实测] 全部行）** — 缺 dotnet SDK 与 4.8-beta2 .NET 编辑器（下载），不阻塞 1–7。
