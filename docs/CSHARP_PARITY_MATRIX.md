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

C# 基线（在本地 4.8-beta2 源码读到的，标注为**[C#文档]**：未在本机跑过 .NET 编辑器，但文件与行号已核实）：为每一个 ClassDB 类生成强类型 C# 的是 **`modules/mono/editor/bindings_generator.cpp`**，它遍历**运行时 ClassDB**而不是任何 JSON —— `ClassDB::get_class_list`（:3867）、`ClassDB::classes.getptr`（:3891）、`Engine::get_singleton()->has_singleton`（:3896，单例）、`_populate_builtin_type_interfaces`（:4726，内置结构体）、`_populate_global_constants`（:5061，全局枚举/常量）、`_generate_cs_signal`（:3171，C# 事件），出口是 `generate_cs_api`（:2076）/ `generate_cs_core_project`（:1752）/ `generate_cs_editor_project`（:1929）。`extension_api.json` 是 GDExtension 与 GDScript 语言服务的产物，不是这条生成链的输入。
**`Godot.SourceGenerators`** 在 `modules/mono/editor/Godot.NET.Sdk/Godot.SourceGenerators/`（`ScriptPropertiesGenerator.cs`、`ScriptMethodsGenerator.cs`、`ScriptSignalsGenerator.cs`、`ScriptRegistrarGenerator.cs`、`ScriptSerializationGenerator.cs`、`ScriptPathAttributeGenerator.cs`），是**用户脚本编译期**的 Roslyn 生成器：把 `[Export]` 属性、`[Signal]` 事件、partial 方法与 `ScriptManager` 注册码生成出来，不生成引擎类绑定。此前本节把两者混写成"SourceGenerator 从 extension_api.json 生成所有绑定"，属无证据断言，已更正。

| 能力 | 触发动作 | C# 基线 | Kotlin 要求 | 状态 | 证据 / 缺口 |
|---|---|---|---|---|---|
| 1.1 生成器输入固定 API 描述 | 构建时读 `godot-api/4.8-beta2/extension_api.json` | [C#文档] C# 侧不读该 JSON：绑定生成器遍历运行时 ClassDB（见本节基线） | 同一文件为唯一来源，禁止手写镜像表 | 桌面验证 + iOS模拟器验证 | `binding/godot-api.gradle.kts` 是唯一的消费者：`apiVersion` 决定文件路径，头文件版本与 pin 不符直接失败；`verifyEngineApi` 把 `src/nativeMain` 里 **22 条手写 `(class, name, hash)`** 逐条与 dump 比对（不符 = 构建失败），`generateEngineApi` 被**每个目标的每个 compile task** `dependsOn` ⇒ 表漂移不可能部署出一个自洽的 dylib。dump 本身由本地 4.8-beta2 `--dump-extension-api` 产出并入库（1069 类，`version_full_name=v4.8.beta2.official`） |
| 1.2 类覆盖：Object/RefCounted/Node/Resource/Control | 用户 `class Mover : Node2D` 并能调用该类任意 public 方法 | 全类全方法 | 先覆盖 A 级（Node/Resource/Control/2D/3D），逐类报告覆盖与不支持原因 | 桌面验证(9 类) + iOS模拟器验证 | **`desktop:api_probe@34e092b7399cb608` + `ios:probes:api_probe`**：`godot.api` 现产出 **9 个引擎类的成员面**（`Object/RefCounted/Node/Node2D` 四条挂手写包装的扩展面 + `Resource/CanvasItem/Control/Label/Timer` 五个生成的类，附 `asXxx()` 运行时下转）、**171 方法 + 90 属性**（另 179 方法由属性覆盖）。逐类方法数 Object 24 / Node 62 / Node2D 5 / Resource 9 / CanvasItem 14 / Control 49 / Label 5 / Timer 3；**`RefCounted` 贡献 0**（它那 4 条按规则全归手写包装的引用计数，报告里逐条留名）。`.kt` 脚本现在能写 `timer.waitTime=`、`label.text`、`branch.findChild(p)`、`res.resourcePath`。验收是**双通道**：同一值经生成的 Kotlin 成员读一次、经 GDScript 自己的属性/方法对同一只对象读一次，逐格相等。缺口：其余 1060 类、`Vector2/Color/Rect2/Transform2D/NodePath/Packed*/Variant` 族（= 262＋51 条具名拒绝的主族）、static 方法、virtual 覆盖。工厂承诺未变：`Godot.instantiate("Object")` 仍报 `is not a Node`（C-i @`81f9fc13259d40d1`） |
| 1.3 2D/3D 节点与变换类型 | `position/rotation/scale/globalPosition`；`Node3D` + `Transform3D` | 全 | Vector2/Vector3/real_t 编组已实测（float32 快照），3D 类未覆盖 | 桌面验证(子集) | `desktop:creation_smoke`、`desktop:regression-1i`；`[C#实测]` 未做 |
| 1.4 数学/内置结构体 | `Vector2 + Vector2`、`Rect2`、`Color`、`Transform3D` | 全 ~40 个 builtin | 至少 Vector2/Vector2i/Rect2/Color/Transform2D/Transform3D 可跨界、可作属性 | 未开始 | 现仅 `Vector2`（作返回值/加法已实测）；`Vector2` 作方法参数/返回以外的面未测；`docs` §3.1 记录 real_t=float |
| 1.5 动画 | `AnimationPlayer`、`play()`、`current_animation` 读写 | 全 ClassDB 面 | 至少 Animation/AnimationPlayer/AnimatedSprite2D 类型化可用 | 未开始 | 无用例 |
| 1.6 物理 | `Area2D.body_entered` 连接、`PhysicsDirectSpaceState` 查询 | 全 | 信号参数为对象的引擎声明信号已能接收（S 组测非物理信号）；物理信号实测缺 | 实现中 | `desktop:signal_args_probe` S 组证明引擎信号接收形状；2D 物理信号对象参数 `[未验证]` |
| 1.7 音频 | `AudioStreamPlayer.play()`、`AudioStream` 资源加载 | 全 | 类型化 + 资源路径加载实测 | 未开始 | — |
| 1.8 输入 | `Input`/`InputEventKey`、`_input/_unhandled_input` 虚方法 | 全 + 事件类型化 | 虚方法派发已通（生命周期），输入事件对象跨界未测 | 实现中 | 生命周期 override 有 `desktop:regression-1i`；`_input(event: InputEvent)` 无条目 |
| 1.9 文件与资源 | `ResourceLoader`/`FileAccess`/`DirAccess` | 全 | 类型化入口 + 主线程约束写明 | 未开始 | 现有 `.kt` loader 是语言自身通道，不是用户 API |
| 1.10 容器 API | `GodotArray<T>`/`GodotDictionary` | 是（且 `List<T>` 直用） | Kotlin `List/Map` 已双向；元素规则封闭（4 标量 Long/Double/Boolean/String + 4 对象类 Node/Node2D/RefCounted/GodotObject，共十六种拼写） | 桌面验证 | `desktop:array_probe`、`desktop:object_list_probe`；缺口见 1.11 |
| 1.11 容器扩展 | `List<Object>`、`StringName` 跨界、嵌套容器 | 是 | `StringName` 声明类型 + `List<Object>`（引擎基类作元素类）+ 类型化 `Array[Node2D]` 参数断言 | 桌面验证 + iOS模拟器验证 | `desktop:boundary_probe@eabd11ccdd7eb0a8`、`ios:probes:boundary_probe`（A–O，`failures=0`、8 条预期 ERROR、清理归零）；**嵌套容器仍缺**（生成器拒 `List<List<Long>>`），归 1.10/1.11 尾项 |
| 1.12 枚举 | 每个 Godot 枚举是 C# 枚举并可用于方法/属性 | 全 | 至少常用枚举（`Side`、`HorizontalAlignment`、`Error`、`Variant.Type`）有 Kotlin 表示与跨界规则 | 实现中(半个) | B4 给了**属性槽**这一半：dump 把枚举属性声明为 `enum::X`，生成器按引擎自己的 INT 跨界，`desktop:api_probe` 双通道实测 `horizontal_alignment`、`focus_mode`、`mouse_filter`、`cursor`、`timer.process_callback` 五格读写与 GDScript 同名属性逐格相等（`align=1`/`focus=2`/`filter=1`/`cursor=4`/`callback=1`）。**没有 Kotlin 枚举类型**（仍是 `Long`），且**方法参数/返回里的枚举被生成器拒**（`argument side: enum::Side` 等 7 类，`return type enum::Error` 5 类）⇒ 本行不升"已验证" |
| 1.13 StringName / Callable / Signal 类型 | `SignalName`、`Callable`、`signal += handler` | 是 | **实测范围是标量面**：`Callable` 与 `StringName` 作方法参数、返回值、信号参数已跑通；`StringName` 另在**方法/信号签名元数据**（`get_method_list`/信号表公布的参数槽 `Variant.Type`，B1 §5septiesdecies N 组）里可读回。范围到此为止，三处别读成已支持：① `Callable` 的**元数据槽**没断言过，只在值面测（返回、参数、`typeof==TYPE_CALLABLE`）；② **`@Export` 属性一侧这两个类型都没有**——属性值通道目前只承载 Long/Double/Boolean/String，签名元数据跟属性元数据是两条不同的表，本行说的"元数据双向"只指前者（属性侧属 3.3/3.4 与 B3）；③ 作**容器元素两者都不支持**——`script-tables.gradle.kts:59-66` 明确拒绝 `List<StringName>`/`List<Callable>`/`Map<String, Callable>`（`GodotContainers` 只读标量与对象 id，`Callable` 元素还需要标量参数那条生命周期规则），生成器不会为它们产出表项；`StringName` 与 `Callable` 只出现在 `engineTypes` 的标量集合里。引擎 `Signal` 对象作值未开始 | 桌面验证(标量面) + iOS模拟器验证(标量面) | `desktop:callable_probe`、`desktop:boundary_probe@eabd11ccdd7eb0a8`（`StringName` 参数+返回+发射+元数据四格）、`ios:probes:boundary_probe`；`Godot.connect` 的 target 已放宽到 `GodotObject`（对应 C# `GodotObject.Connect`）。缺口：容器元素（含 1.11 的嵌套容器）→ 与 B4 生成器改造同批 |
| 1.14 单例 | `Engine.TimeScale`、`OS`、`ProjectSettings` | 全 | 类型化单例访问入口 | 未开始 | `global_get_singleton` proc 已在 `Gd`，无用户 API |
| 1.15 虚方法/override | `override void _Draw()`、`_Process(double)` | 全部 ClassDB virtual | `@ScriptMethod`-级：已支持声明的 4 个生命周期；其余靠方法表匹配 | 桌面验证(子集) | `_ready/_process/_enter_tree/_exit_tree`；`_input/_draw/_notification` 未 |
| 1.16 覆盖率与不支持原因报告 | 构建产物 | C# 无（全生成），本项目要求有 | 每类/每方法：已生成、跳过原因、待办 | 桌面验证 + iOS模拟器验证 | `logs/development/api-coverage.json`（`:generateEngineApi` 每次构建重写）：`dump/apiVersion/handWrittenHashesChecked` + 逐类 `wrapper/wrapperKind/inherits/methods{total,generated,coveredByProperty,skipped{原因→条数}}/properties{同}` + `totals`。**报告不是只给人读的**：同一趟把数字编进二进制的 `EngineApiStats`，`desktop:api_probe` 打印 `API_STATS=classes=9 methods=171 properties=90 skipped=313`，`dev.py` 逐格与 JSON 比对，不符即失败 ⇒ "用一张表建 dylib、用另一张表验收"这台戏法被回归抓住。262＋51 条跳过全部带**具名原因**（`argument of type Vector2`/`virtual (an override, not a call)`/`return Window has no wrapper yet`/…），所以扩面时先能看到能收回多少 |

## 2. Kotlin 源码与生成

C# 基线：Roslyn 语义分析 + source generator，支持任意 C# 语法；`partial class` 跨文件、继承 Godot 类链、重载、默认参数、泛型、属性访问器、`[GlobalClass]`/`[Tool]`/`[Icon]`/`[Export]`/`[Signal]`/`[Rpc]`。

| 能力 | 触发动作 | C# 基线 | Kotlin 要求 | 状态 | 证据 / 缺口 |
|---|---|---|---|---|---|
| 2.1 声明来源 | 编译用户脚本 | Roslyn 语义 | **源码分析**：先分词、再按声明语法读（`script-tables.gradle.kts` 的 `tokenize`/`Cursor`/`parseScriptFile`/`resolveChain`/`buildScript`/`mergeInherited`），逐行文本子集已退役；类型解析仍归 Kotlin 编译器（同一份 `.kt` 编进同一个二进制，体内不解析的调用＝编译失败而非生成期猜测） | 桌面验证 | `desktop:syntax_probe`（第 20 份源，表由它自己的声明生成）、`desktop:verify-generator`（**37 条拒绝**带 `文件:行:规则` ＋ **五条正向控制** ＋ 一条走完整 `dev.py build`）。**换读者的判据是先对拍**：既有源在旧/新解析器下的表 `diff -rq` 到 IDENTICAL，之后才加新形状（B5a 19 份、B5b 20 份各一次）。**仍不是** Roslyn 全量语义：需要类型解析才能回答的问题一律点名拒绝（接口/第二个基类、泛型）；**脚本继承链、默认参数与按 arity 的重载都已不再是拒绝项**，见 2.4/2.5/2.6 |
| 2.2 每文件一行列约束 | `items.sortedBy { it.key }` | 无 | "每行至多一个 `{` 或 `}`"、字符字面量整份文件被拒、插值含引号被拒、签名/注解必须单行——这四类**逐行规则**随旧读者一起消失 | 桌面验证 | `desktop:syntax_probe` C（`map/filter/sorted/joinToString` 三颗 seed 的整串文本比对）、D（`','` ＋ `"value=\"${secret}\""` ＋ 三引号串）、E（表达式体的值就是 `{`）、B（三行参数列表含尾随逗号）、F（`for` ＋ 一行 `try/catch` ＋ 顶层与 `private` 辅助调用）；表项本身仍生成**具名函数**（#17 的断点死区结论，与"用户能写 lambda"是两件事） |
| 2.3 多文件一个类 / partial | `partial class` | 是 | **明确不支持，且是跑过的拒绝**：一个 `.kt` ＝ 一个脚本类 ＝ 一张表。两份文件声明同一个类名在生成期点名拒绝并**同时报两处 `文件:行`**——引擎的脚本类注册表按**类名**键控且名字不带包，两个包里的同名类在引擎侧就是一个类 ⇒ 任何“各自合法”的 partial 拼法都会在注册表里撞车。`partial` 的两条动机各有通路：跨文件复用**成员**走脚本继承链（2.4），按 arity 分发的同名方法走 2.5 | 桌面验证(拒绝) | | `desktop:verify-generator:class-name-collision`（主文件 `tmp_class_name_collision.kt:7` ＋ companion `tmp_class_name_collision_b.kt`，措辞 `is declared here and in`，退出非 0 且已部署库与脚本逐字节不变；B5c/#52，机制见 `docs/M2_SCRIPT_LANGUAGE_ABI.md` §5vigintitres）；`desktop:regression-1l` 反向断同一件事（每份部署的 `.kt` 都必须报**自己**的类名，两份文件不得解析到同一个类） |
| 2.4 脚本继承链 | `class A : B() where B : Node2D` | 是 | **脚本类可以导自另一个脚本类**：生成器读**整个脚本源目录**，`resolveChain` 沿类名表走到链根取**引擎基类**（`GodotScript`→`Object`、`Node2D`→`Node2D`，所以 `Node`/`Node2D` 导出规则自动从根流到叶子），`mergeInherited` 按**近者优先**把祖先的方法/属性/信号并进子类的摊平表；`override`/`open` 由源码回答，**运行时零改动**（叶子的表发 `state.user.<name>(args)`，虚分发由 Kotlin 保证）。链上形状仍在生成期点名拒绝：父类不在文件集、父类非 `open`、链成环、重声明不带 `override`、`override` 父类 final 成员、**同名两条的 arity 窗重叠**、**`override` 把祖先的默认值重抄一遍**（默认值由 `carryInheritedDefaults` 从祖先搬到叶子的表项上，见 2.6）、继承导出改形状、继承导出重复声明不带 `override`、`override` 父类 final 导出；`abstract`/`sealed` 脚本类另拒（生成的状态要 `pkg.X()` 实例化） | 桌面验证 + iOS模拟器验证 | `desktop:chain_probe@15dadbdd454dd87d`（A–J，`CHAIN_RESULT failures=0`，本场无 `expected_errors` 白名单＝零意外 ERROR：A 三份快照逐字节（叶子 `script=ChainChild script=ChainMiddle script=ChainBase … greet=child … note=middle hits=0 extra=0`）、B 并集与 per-class 缺席＋继承方法的 `get_argument_count()==1`（`arity_ok=2`）、C `base_tagged()` 经**继承来的体**虚分发到叶子的 `greet`（`tier=1/child` vs 根的 `tier=1/base`）、E 继承导出与根**逐格**同元数据且 `val` 仍只读（`prop_set_ok=8`/`prop_set_fail=1`，判据取账本差值）、F 继承 `@Signal` 在叶子上 connect→发射→disconnect、G 祖先 `private fun` 在三处列表都不出现、H 继承的 Node/容器/RefCounted 导出走同一套属性租约（−1→2→1→−1）、J 尾态七格归零并经 `probe_result.finish` 暴露给移动端，`ios:probes:chain_probe` 通过）、`desktop:verify-generator`（上述九条 + `abstract-script-class`，实测行 `tmp_chain_*.kt:7/8`，`logs/development/generator-refusals.json` 26 键）、`desktop:verify-generator:accepted-chain`（正向控制 `TmpAcceptedChainChild(3 methods, 2 properties, inherits TmpAcceptedChainRoot)`——数字就是判据，漏并或误并私有辅助都过不了）、`desktop:regression-1l`（链上三类各报自己的类名，两个文件不得解析到同一个类）。**对拍在先**：20 份既有源在 HEAD/新读者下产表 `diff -rq` ⇒ IDENTICAL，此后才加链源。缺口：Inspector/`.tscn` 存盘重开对**继承导出**的 GUI 面未点鼠标；`get_base_script()` 答引擎基类而非脚本父类（表已摊平，编辑器若靠脚本链推导继承属性会对不齐）；链上同名不同 arity 现已按窗口分发（`desktop:arity_probe` H：继承的 `base_pair()` 0..0 与叶子自己的 `base_pair(a)` 1..1 各答各的），见 2.5/2.6；深链/菱形只验到三级线性链 |
| 2.5 重载 | 同名不同参 | 是 | **一个名字、多条表项，按调用 arity 选体**：分发改为 `resolve(name, count)`，每条项带自己的窗口 `requiredCount..argumentCount`，只有**窗口互不相交**才合法（同 arity 必然相交 ⇒ 生成期拒绝）；引擎的 `ScriptInstanceExtension::callp` 把 `p_args/p_argcount` 原样转发（`core/object/script_language_extension.h:950-958`），所以选体的责任在语言侧无处可推。窗口外是 **arity 错误**而非“没有这个方法”：`ArityAnswer.OutOfWindow(min,max)` 照 GDScript 自己的两个数报 `TOO_FEW`/`TOO_MANY`（`modules/gdscript/gdscript_vm.cpp:526-534`：少了答 `argument_count - default_arg_count`，多了答 `argument_count`）。继承链上的重载同样合法（叶子与祖先的窗口不相交即可） | 桌面验证 + iOS模拟器验证 | `desktop:arity_probe@b05bfae90d99e666`（F 组：`arity_over()`/`(a)`/`(a,b)` 三条窗口在 0/1/2 各答各的体、3 越界；G 组：`arity_window()` 0..0 与 `arity_window(a, b=2)` 1..2——第二条窗口是**默认参数造出来的**，不是第二次声明；H 组：`base_pair()`（根）与 `base_pair(a)`（叶子）跨文件共存；C 组：11 次越界调用**每条一个帧**跑完，账本 `err_too_few=4 err_too_many=7`，且 `store.call(...)`／直接调用／`obj.method` 句柄／`callv` 四条通道分别断言（只有第一条会另加一次 `err_invalid_method`，因为 `Object::call` 先按名字问脚本表），`ARITY_RESULT failures=0`）、`ios:probes:arity_probe`、`desktop:verify-generator`（`overload-windows-overlap`/`overload-same-arity`/`overload-identical-signature`/`chain-overload-windows-overlap` 四条拒绝 ＋ `accepted-chain-windows` 正向控制 `TmpAcceptedChainWindowsChild(3 methods, 0 properties, inherits TmpAcceptedChainWindowsRoot)`：根 1..2、叶子 3..3）。缺口：`Script::get_script_method_argument_count` 只按名字键（`core/object/script_language.cpp:122-136`），一个名字多条时只能答其中一条，已由新格 `arity_ambiguous` 记账（实测 1）而不是静默；Connections 面板/Inspector 如何列出同名多条未点鼠标 |
| 2.6 默认参数 / vararg | `fun f(a: Long = 1)` | 是 | **默认参数有两半，缺一半就是静默语义错误**：① 元数据半——`MethodInfoTable` 公布真实的 `default_arguments`（`Variant` 块按引擎 `sizeof(Variant)` 步长排，本构建为 3 个 8 字节 long）；② 替换半——生成的调用点在 `frame.hasArgument(i)` 为假时写回声明的字面量，引擎不会替脚本实例补任何值。规则：**只允许尾随、只允许字面量**（Long/Double/Boolean/String，普通串而非插值串，负数字面量可以），`@Signal` 参数一律不许带默认值（`Object::emit_signalp` 从不看声明，无处可填）；默认值之后的必选参数、表达式/对象/容器/`StringName` 默认值在生成期点名拒绝。`override` 不许重抄祖先的默认值，由 `carryInheritedDefaults` 把祖先的字面量搬到叶子的表项上（Kotlin 自己的规则，且摊平的表只能有一个来源）。vararg 仍按名字拒绝 | 桌面验证 + iOS模拟器验证 | `desktop:arity_probe`（B 组逐值：`arity_default_sum(3)`→8、`arity_greet()`→“hi!”、`arity_negative()`→“step=-2 marker=- on=false”（负字面量与“内容就是减号”的串默认值同场）、`arity_mixed(2.0)`→“x”/true；D 组按 `DEFAULT_SHAPES` 逐格比 `get_script_method_list()` 公布的 `required/width/defaults`；E 组经 `Object.get_method_list()` 读回内联 `Variant` 数组（INT/FLOAT/BOOL/STRING 混排，3-long 步长错一格就答邻格）；H 组 `base_sum(1)` 在根答 8、在叶子答 9，而两条都用的是祖先的 `b = 7`；账本 `defaults_applied=21` 与驱动手数的 `omitted_calls` 逐场相等＝替换半真跑过，C/I 组另断“被拒的调用一格 `defaults_applied` 都不加”），`desktop:verify-generator`（`default-not-trailing`/`default-object-type`/`default-container-type`/`default-stringname-type`/`default-expression`/`default-interpolated`/`default-wrong-literal`/`default-int-as-double`/`default-on-signal`/`override-restates-default` 十条拒绝 ＋ `accepted-defaults` 正向控制 `TmpAcceptedDefaults(8 methods, 0 properties)`）、`desktop:verify-rebuild`、`ios:probes:arity_probe`。缺口：`Int`/`Float` 作参数类型仍拒绝（矩阵 1.x），所以 INT32 默认值拼不出来；Inspector 里“默认参数怎么显示/能否编辑”未点鼠标；C# 侧对照需 .NET 编辑器（见「C# 对照环境状态」） |
| 2.7 泛型 | 泛型方法/类 | 受限（`[Export]` 对泛型有约束） | 泛型类与泛型方法由解析器**按名字**拒绝（引擎按名分发，无法在调用处命名类型参数）；边界类型仍封闭 | 未开始 | `desktop:verify-generator:generic-class`、`:generic-method` |
| 2.8 可空性与 null 语义 | 参数传 null | 引用类型可 null | 现对象参数 null ⇒ `INVALID_ARGUMENT` 拒绝；需与 C# 行为对齐或说明更严格 | 桌面验证(现状) | `desktop:refcount_probe` R-g；对齐结论待写 |
| 2.9 属性访问器 | `public int X { get; set; }` | 是 | `@Export var` 已有；计算属性（getter/setter 体）未支持 | 实现中 | `desktop:editor-placeholder-check` |
| 2.10 注解支持面 | `[Tool]`、`[GlobalClass]`、`[Icon]`、`[Rpc]` | 是 | `@Export`/`@Signal` 有；其余缺，但**拼错的注解现在会点名拒绝**而不是被忽略（`@Exportt` 的静默版本是"Inspector 少一行"），`@Suppress`/`@Deprecated` 作为惰性注解放行 | 实现中 | `desktop:verify-generator:annotation-typo`、`:unknown-annotation`；见 3.9/3.10 |
| 2.11 跨脚本调用 | `other as Enemy` / `GetNode<T>` | 是 | 生成的 `asPlayer()/asEnemy()` + `getNodeOrNull` 已实测 | 桌面验证 | `desktop:typed-node`、`desktop:regression-1i` |
| 2.12 拒绝静默回退 | 未编译路径挂载 | 是 | 路径注册表精确匹配，miss 即失败 | 桌面验证 | `desktop:revision_probe`、`desktop:automatic_loader` |
| 2.13 业务类真编入库 | 构建 | 是 | `src/scripts/kotlin` 进 `nativeMain` 源集，生成表调用同一声明 | 桌面验证 | 生成器头注 + 全部探针 |
| 2.14 `obj.method_name` 属性形态取句柄 | GDScript 里 `store.kotlin_add` / `store.kotlin_pinged.connect(…)` | [C#文档] 是——`CSharpInstance::get` 依次给属性 trampoline → `Signal(id,name)` → `Callable(id,name)` → `_get`（`modules/mono/csharp_script.cpp:1522-1582`，本地源码逐行核对，未在 .NET 编辑器里跑对照） | `siGet` 在属性之后按**信号先于方法**造真实 `SIGNAL`/`CALLABLE` Variant；arity 由脚本表回答、未声明即 `not valid` 让 ClassDB 回答 | 桌面验证 + iOS模拟器验证 | `desktop:member_probe@81f9fc13259d40d1`（A–M，`MEMBER_RESULT failures=0`，跨帧 J、死宿主 K、换装既有句柄 L、bind 与 CONNECT_PERSIST **flag 位** M（存盘重开后的持久连接不在本行，见 6.11 与 3.3/3.4 的 `.tscn` 往返））、`ios:probes:member_probe`；机制见 `docs/M2_SCRIPT_LANGUAGE_ABI.md` §5octiesdecies。**继承方法经这条通道也答 arity**（`desktop:chain_probe` B：叶子上 `base_only` 的句柄 `get_argument_count()==1`，`arity_ok=2`）。一个名字多种 arity 已经走同一通道由窗口 dispatch 回答（见 2.5，`desktop:arity_probe` A–J）。缺口：`_get` 兜底无对应通道；`Callable` 其余方法面 |

## 3. 编辑器集成

C# 基线：新建/挂载 `.cs`、Inspector 对全部导出类型（标量、对象、资源、数组、字典、枚举、`Callable`? ）、hint 与默认值、UndoRedo、保存重开、Connections dock 可连脚本方法并可真实调用、`[Tool]` 脚本在编辑器执行与预览、`[GlobalClass]` 出现在类型选择器、外部 IDE（Rider/VS）补全与诊断、错误在编辑器可见。

| 能力 | 触发动作 | C# 基线 | Kotlin 要求 | 状态 | 证据 / 缺口 |
|---|---|---|---|---|---|
| 3.1 从编辑器创建 .kt | Script > Attach / New Script | 是 | 模板生成合法 `.kt`（当前子集内） | 未开始 | TODO A4 line-63 |
| 3.2 Inspector 标量属性 | 编辑 speed/lives/title/active | 是 | 已实测（占位实例路径） | 桌面验证 | `desktop:editor-placeholder-check`（无 GUI 外观/鼠标实测） |
| 3.3 Inspector 对象/资源属性 | 拖一个 Node/Resource 进槽 | 是 | **属性通道已承载对象**：`Node2D?`/`Node?` 与 `RefCounted?` 标量导出、`List/Map` 的节点与资源元素，元数据逐字对齐 GDScript 孪生 `@export`（`type/hint/usage/hint_string/class_name` 四格双向钉死），存盘/销毁原场景/重开后节点引用指向**新场景**的节点；`RefCounted` 属性按"一层一条租约"持有，替换/置 null/换装/宿主销毁各自归还 | 桌面验证(机器) | `desktop:export_probe@4801105586574fb9`（b/d1/d2/e1–e6/f/g/h/j 八组，`EXPORT_RESULT failures=0`）；**槽位的鼠标拖放仍未 GUI 实测**，见 3.8 的同一边界 |
| 3.4 Inspector 容器属性 | 数组/字典行编辑 | 是 | 生成器接受的容器拼法是 **14 种**（`List<T>`/`Map<String,T>`，T ∈ {Long, Double, Boolean, String, Node, Node2D, RefCounted}），本批**实测 6 种**——`List<Long>`（`queue`）、`Map<String,Double>`（`rates`）、`List<Node2D>`（`allies`）、`List<RefCounted>`（`pack`）、`Map<String,Node>`（`buddies`）、`Map<String,RefCounted>`（`styles`），元素规则逐条拒绝并保留旧值与旧租约；重开后类型化容器把 `NodePath` 解析回新节点 | 桌面验证(机器，子集) | 同上（e1–e6、f 组）；数组/字典**行编辑控件的 GUI 点击**未测；`List<String>`/`List<Boolean>`/`List<Double>`/`Map<String,Long>` 等其余八种拼法**已生成但未跑**（同名规则在方法参数面已测） |
| 3.5 提示与默认值 | range/enum/placeholder，默认值可 revert | 是 | range 已有（仅 UI 提示），默认值=revert 基线已实测 | 桌面验证 | `desktop:editor-placeholder-check` |
| 3.6 撤销重做 | Inspector 改值后 Ctrl-Z | 是 | 已通过编辑器 UndoRedo 探针 | 桌面验证 | 同上；GUI 鼠标路径未测 |
| 3.7 保存重开 | 存盘→重开→值仍在 | 是 | 已实测 | 桌面验证 | 同上 |
| 3.8 Connections 面板 | 面板里选 Kotlin 方法并连接、真实调用 | 是 | `siGet` 方法回退与 arity **已完成并实测**（2.14），面板的输入数据齐了：合并方法列表含 `kotlin_add`（两参 `left`/`right`）与 `kotlin_hello`、信号列表含 `kotlin_pinged`、属性句柄可直接 `connect`。**剩下的只有鼠标路径**——面板 listing 与 connect 按钮的真实点击（#18） | 实现中 | `desktop:member_probe@81f9fc13259d40d1` I/E/M 组（机器读，**不等于 GUI 通过**）；`desktop:editor-*` 无面板点击；TODO #18 仍开 |
| 3.9 工具脚本 | `[Tool]` 等价 + 编辑器执行 | 是 | 全部 Kotlin 脚本为非工具脚本 | 未开始 | TODO A4 line-60 |
| 3.10 全局类识别 | `[GlobalClass]` 进类型选择器 | 是 | `global_script_class_cache.cfg` 有生成，实际编辑器识别未验收 | 实现中 | `.godot/global_script_class_cache.cfg` 存在 |
| 3.11 外部 IDE 入口 | Rider/VS 打开、补全、诊断 | 是 | Gradle/Kotlin/Native 工程可被 IDE 打开；无补全/诊断接入说明 | 未开始 | — |
| 3.12 编辑器内错误定位 | 编译失败显示文件:行 | 是 | `build` 输出真实 `.kt:行号` | 桌面验证 | `desktop:verify-failure` |

## 4. 构建与开发循环

| 能力 | 触发动作 | C# 基线 | Kotlin 要求 | 状态 | 证据 / 缺口 |
|---|---|---|---|---|---|
| 4.1 干净目录一键初始化 | clone → build → run | `dotnet build` + 编辑器 | `dev.py build/run/check` 一条命令；含首次扩展导入 | 桌面验证 | `dev.py check`（本机 52 场 @`ea0391c54ebc1ca4`）；干净克隆复现待做（C-7） |
| 4.2 增量构建 | 改一个脚本 | 是 | Gradle 增量 + 生成表 wipe/regen | 桌面验证 | `dev.py build` 两轮 |
| 4.3 失败保留旧部署 | 编译错误 | 是 | 已实测；**同一判据现在也覆盖生成期拒绝**：一条被挂载契约拒掉的声明同样让 `dev.py build` 停下，且已部署库与脚本逐字节不变 | 桌面验证 | `desktop:verify-failure`（编译器两类错误）、`desktop:verify-generator`（二十五条拒绝 + 两条正向控制 + 全流水线一条，`logs/development/generator-*.log`） |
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
| 6.2 换装/回收 | `set_script` 换脚本 | GC 处理 | 旧 incarnation 凭证失效、按脚本身份回收；**既有 `(object, name)` 句柄在换装后按名字解析到新脚本**（与 C#/GDScript 的标准句柄语义一致） | 桌面验证 | `desktop:defect_probe`（443 断言）、`desktop:member_probe` L 组（`hello`→`hello-from-b`，`set_script(null)` 后属性与调用双双无答案） |
| 6.3 闭包/Callable/信号所有权 | 连接、断开、宿主先死 | 事件 + GC | 三态（借/留存/手发）+ `siFree` 回收；属性通道产出的 `Callable`/`Signal` 只持 `ObjectID`：跨帧有效、宿主 `free()` 后 `is_valid()==false` 且调用被**引擎**拒，本层不留任何 keep | 桌面验证+iOS | `desktop:closure_probe`、`desktop:callable_probe`、`desktop:member_probe` J/K 组、`ios:probes` |
| 6.4 异常边界 | 用户代码抛出 | C# 异常上抛到 GDScript | 四个入口全部 `userBoundary` 守卫 | 桌面验证 | `desktop:fault_probe` |
| 6.5 后台加载线程 | `load_threaded_request` | 引擎侧线程限制 | 共享表 + 进程级互斥；`_load` 确在 worker 线程实测 | 桌面验证 | `desktop:threaded_load` |
| 6.6 线程支持边界 | 用户自起线程调引擎 | 禁止（main thread checks） | 文档禁止 + 跨线程引用四类实测；**并发**取还未测 | 桌面验证(子集) | `desktop:thread_ref`（串行交错）；`[未验证]` 并发 |
| 6.7 跨线程信号发射 | worker 上 `emit_signal` | 引擎报 main-thread 违规 | 未支持，需明确拒绝或安全投递 | 未开始 | TODO A3 line-54 |
| 6.8 重复造拆/场景切换 | 长跑 | GC | 600 轮 + 100 换装 + 200 孤儿；账本增量与闭合等式 | 桌面验证 | `desktop:stress_probe`；碎片/Release/移动端未测 |
| 6.9 退出顺序与残留 | 忘记 `free()` | GC | 六种残留逐数核对（引擎报告条数 + 尾态） | 桌面验证 | `desktop:leak-*`（6 case）；`deinitialize` 之后销毁路径未证明 |
| 6.10 ABI 见证 | 双精度构建 | 无此问题 | `reportAbiWitness()` 查 `CaretInfo`，双精度拒绝注册 | 代码完成 | 拒绝分支本身未实测（无 double 构建） |
| 6.11 bind/CONNECT_PERSIST 尾参 | `connect(cb, flags)` 带绑定参数 | 是 | 三个面各自独立，不要合并：**(a) 已实测** `store.kotlin_add.bind(2, 40).call()`==42 且 `is_valid()`；**(b) 已实测到存盘重开**——带 `CONNECT_PERSIST` 的连接经 `SceneState::pack` 进 `.tscn`，**释放 `PackedScene`、销毁整个原场景、`load()`+`instantiate()` 重开后仍然发射命中**（`hits` 5→8），没带这一位的连接保持 0；`get_signal_connection_list` 的 `flags` 位同样保住（`desktop:member_probe` M 组只到这一层）；**(c) 未测** bind 过的连接在发射时把绑定尾参追加进同一个 `p_args`、从而进 Kotlin 闭包的 `SignalArgs`（§5quaterdecies 那条 `[假设]` 仍未消）；`bind_dead`/`bind_interrupt`/`call_deferred` 亦未测 | 桌面验证(子集 a+b) + iOS模拟器验证(flag 位面) | `desktop:member_probe@81f9fc13259d40d1` M 组、`desktop:export_probe@4801105586574fb9` f 组（存盘重开）、`ios:probes:member_probe`；`(c)` 与编辑器 GUI 里的"勾选 Persist 后点 Connect"另测 |

## 7. 发布

| 能力 | 触发动作 | C# 基线 | Kotlin 要求 | 状态 | 证据 / 缺口 |
|---|---|---|---|---|---|
| 7.1 macOS 可运行应用 | 导出+产物内运行 | 是 | 官方导出模板导出 `.app`；dylib 由导出器放进 `Contents/Frameworks`（共享库不进 PCK，运行时靠 `os_macos.mm:390-405` 的 basename 回退被 `dlopen` 找到）；产物自己的二进制加载扩展、跑完游戏预览与十一场同源探针 | 桌面实测(产物内) | `dev.py export-macos` + `logs/development/macos-export.json`（模板 zip 与官方 TPZ 的 SHA-256、dylib `LC_UUID` 对上 `deployment.json`、`codesign --verify --deep --strict` 与 `disable-library-validation`、**PCK 内 0 份 `.kt` 源码**（`packed_script_sources=[]`，配 `deployed_script_sources=26` 作正向对照，防止"扫出 0"什么也没证明）、每场 `failures=0` + `PROBE_CLEANUP` + 七项清理账本归零）；**负例**：把 `.gdextension` 指向不存在的库，导出仍退出 0、只有日志说真话，`macos-export-without-library.log`。缺口：双击打开的窗口外观与鼠标交互未验；符号化（7.8）未做（Release 变体已由 7.6 补上，两变体各跑一次这张账） |
| 7.2 iOS Simulator 应用 | 导出+安装+启动 | 不支持模拟器（C# 桌面/移动真机） | 已实测：双脚本、互调、信号、属性重读、按钮、逐帧 | iOS模拟器验证 | `ios_simulator.py run/check` + 截图 + JSON |
| 7.3 iOS 完整探针 | 十一场同源探针在模拟器 | — | defect/Callable/对象容器/信号参数/边界/成员句柄/引擎API面/语法/继承链/默认参数与arity/去源码加载 十一场全绿，每场 `failures=0` 且七项清理账本归零 | iOS模拟器验证 | `logs/development/ios-probes.json`（ARM64 模拟器同一份生成表）；清单与 7.1 共用 `dev.PROBES` 一份，不再各维护一份；**模拟器装的也是导出包**（`KotlinPreview.app/KotlinPreview.pck` 397,396 B，`Storing File:` 里只有 `.gdc`/`.gd.remap`、grep 不到 `package game`，场内更直接印 `PACKED=1 FILE_PRESENT=0 REGISTRY=1`），所以"磁盘上没有源码仍能加载"这一半在 iOS 上同样成立，不只是 macOS 产物；`export_probe` 尚未进探针集；不等于系统终止时的完整 shutdown |
| 7.4 iOS 真机 | 设备安装运行 | 是 | 需设备+签名 | 外部阻塞 | 缺项：已配对 iPhone 设备（`devicectl` 无设备）与开发者签名 |
| 7.5 Android APK 运行 | 构建+安装+运行两个脚本 | 是 | `.so` 链接通过，APK 未运行 | 代码完成(仅库) | `logs/development/android-reference-fixes.log`；缺 APK 集成与设备/模拟器实测 |
| 7.6 Release 构建 | Debug/Release 两套 | 是 | 两套都是真产物：`:deployReleaseMacos` 编译并部署 `bin/release/libgodot_kotlin_binding.dylib`（4,262,896 B 对 debug 7,196,944 B），`--export-release` 出的 `.app` 加载的就是这一行（产物 dylib `LC_UUID` `B91094EA-9CFF-387E-A14C-56474CBEE6A8` ＝ `deployment-release.json.release_uuid` ＝ 其 dSYM，且**不等于** debug 的 `F4B248E1-…`），并在产物内跑完与 debug 同一张 11 场账 | 桌面实测(两变体，产物内) | `dev.py build-release` / `dev.py export-macos-release` + `logs/development/macos-release-export.json`；库选择的两处依据都有源码（导出侧 `EditorExportPlatform::get_features` 按旗标塞 `debug`/`release`，运行侧 `OS::has_feature` + `find_extension_library` 取最长标签）；**两变体交叉断言**：`pck_bytes` 与 `pck_sha256` 都相同（`0e4c4278…`，变体旗标不许伸手进打包）、发布 UUID 不得等于 debug 的、两个 macOS preset 除 `name`/`export_path` 外逐键相同；**负例**：把 manifest 的 `bin/release/…` 指向不存在的名字，导出仍退出 0 且 `Contents/Frameworks` 空，但诊断换了形状（`LipO/MachO: Can't open file` 而非 `Can't open dynamic library`），判据因此钉"该行点名被破坏的文件"；**口径变化**：release 模板不生成 `SCRIPT ERROR:` 调用拒绝文本（`GDScriptFunction::_get_call_error` 整段在 `#ifdef DEBUG_ENABLED`），11 场引擎行数 42→9，拒绝证据改由场景自己的账承担（`dev.RELEASE_ERROR_LINES` 逐场量得）。缺项：Windows/Linux（7.10）、iOS 的 release 模板（模拟器至今装 debug） |
| 7.7 去源码包 | 移除 `.kt` 后场景仍可加载 | C# 用 dll | `_exists` 改由编译进二进制的路径注册表回答（`exists ⇔ loadable`，代价是引擎的 `FileAccess::exists` 兜底一并失去），`include_filter=""` 让 PCK 只剩 `.gdc`/`.gd.remap` | 发布验证(导出产物+iOS模拟器) | `desktop:check@5ffb309e95251021` 55 场含 `sourceless_probe`（19 条断言，`SOURCELESS_EXISTS player=true enemy=true absent=false`、`load_unbound 0->1`）；**三处在进程内自证是哪一行**：`PACKED/FILE_PRESENT/REGISTRY` 桌面 `0/1/1`、macOS 产物 `1/0/1`、iOS 模拟器 `1/0/1`（`OS.has_feature("template")` 只在非 TOOLS 构建为真）；`macos-export.json` 的 `packed_script_sources=[]` 配 `deployed_script_sources=26` 作正向对照；`ios-sourceless_probe: passed`；**负例**：未注册路径 `exists()` 与 `load()` 双双被拒，`phase1l` L-d 拆成"磁盘真话由 `FileAccess` 问、加载真话由注册表问"两格。缺项：Android APK、编辑器 GUI 对"磁盘有文件但注册表没有"的显示（`--export-release` 已验：发布产品同样印 `PACKED=1 FILE_PRESENT=0 REGISTRY=1`、`assertions=19`、PCK 内 0 份 `.kt`） |
| 7.8 符号化崩溃 | 崩溃栈可解析 | 是 | 两变体的 dSYM 都已与库同目录部署并互校 UUID（debug `F4B248E1…`、release `B91094EA…`）；实测两变体的导出包旁都**没有** `.dSYM`（`debug/export_debug_symbols=1`＝仅 Debug 且只针对模板二进制），所以符号只在 `bin/<variant>/*.dSYM` 这一份上；实际符号化一次发布产品崩溃未做 | 未开始 | `logs/development/deployment.json` 与 `deployment-release.json` 的 UUID 字段；B6d 待办：在发布包里造一次崩溃、用 `macos-release-export.json.product_dylib_uuid` 走归因链 |
| 7.9 启动耗时与包体 | 记录 | 是 | Debug 产物 `78,417 KB`（模板可执行 72,615,104 B ＋ dylib 7.1 MB）、Release 产物 `73,240 KB`（模板可执行 70,231,072 B ＋ dylib 4.1 MB），PCK 两者**同一个 sha256** `397,348 B`（去源码前是 `530,312 B`，那 26 份 `.kt` 值 132,964 B）；产物从冷启动到跑完游戏预览 Debug `0.97 s`、Release `0.82 s` | 桌面实测(数字，两变体) | `logs/development/macos-export.json` 与 `macos-release-export.json` 的 `app_kb`/`binary_bytes`/`pck_bytes`/`pck_sha256`/`smoke_seconds`；口径是 headless、秒表含进程启动与退出，**不是**窗口出现的感知启动时间；真机与 Windows/Linux 未测 |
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
2. **B2 `siGet` 方法回退（3.8 前置 / 2.14）——已完成（2026-11-03，机器侧）**：`obj.method_name` 在 Kotlin 脚本对象上产出真实 `Callable`、`obj.signal_name` 产出真实 `Signal`（信号先于方法，与 `CSharpInstance::get` 逐字对齐），`get_method_argument_count` 由脚本表回答、未声明即 `not valid` 交回 ClassDB。跨帧有效、宿主死亡后由引擎拒绝、`set_script` 换装后既有句柄按名字解析、`Callable.bind` 与 `CONNECT_PERSIST` 一并实测。证据 `desktop:member_probe`（A–M，`failures=0`，49 场全绿，哈希 `81f9fc13259d40d1`）与 `ios:probes`（6 场）。**同批未闭合**：Connections 面板的**真实鼠标点击与保存到 `.tscn`**（#18，机器列表不等于 GUI）；bind 尾参进 `SignalArgs`（6.11 剩余一半）。
3. **B3 对象与容器作 `@Export`（3.3/3.4）——已完成（2026-11-03，桌面机器侧）**：属性通道承载 `Node2D?`/`Node?`/`RefCounted?` 与容器（生成器接受 14 种 `List/Map` 拼法，本批实测 6 种），元数据与同场派生的十三个 GDScript 孪生 `@export` 四格逐字比对；`RefCounted` 值按"一层一条租约"持有，替换/置 null/换装/宿主销毁全部归还；非法类型写入由 `prop_set_fail` 差值证明"不丢旧值也不丢旧引用"；节点引用经**存盘→释放 `PackedScene`→销毁整个原场景→`load()`+`instantiate()`** 证明指向新场景节点；`CONNECT_PERSIST` 按此路径实测到重开后仍发射命中。证据 `desktop:export_probe`（b/d1/d2/e1–e6/f/g/h/j 八组，`EXPORT_RESULT failures=0`，50 场全绿，哈希 `4801105586574fb9`）。**同批未闭合**：Inspector 槽位拖放与数组/字典行编辑的 GUI 点击（3.3/3.4/3.8，#18）；`Callable`/`StringName` 作导出属性；外部 `.tres`/`PackedScene`/`Script` 导出类型；`export_probe` 进 iOS/真机/Release。
4. **B4 API 自动生成地基（1.1/1.2/1.16）——已完成（2026-11-03，地基与双通道验收）**：`godot-api/4.8-beta2/extension_api.json` 成为唯一输入；`verifyEngineApi` 用 dump 校 **22 条手写三元组**（不符 = 配置期失败）、`generateEngineApi` 产出 **9 类 / 171 方法 / 90 属性**的 `godot.api` 面与 `logs/development/api-coverage.json`（逐类、逐原因），并被每个目标的 compile task 依赖。二进制自报 `API_STATS` 与报告逐格比对 ⇒ 表与产物不可能各说各话。验收为**双通道**（生成的 Kotlin 成员 vs 同一只对象的 GDScript 属性/方法），当场抓出并修好两处真缺陷，另由**复查记账**抓出第三处：`count("api_call_refused")` 记在一条**没有 default 的 `when`** 上，未登记的键名不报错、只是什么都不做 ⇒ 补成正式格并由 `L` 组断为 0，教训是**每个 `count()` 的键名都要有对应格**。原两处真缺陷（NIL 答案去取 Variant 转换函数 ⇒ 每次调用一条引擎 ERROR；"没有对象"与"对象已死"混记同一格 `obj_gone`，而这一格是 8 场已验收场景的判据）。证据 `desktop:api_probe`（A–L＋Bf/Fb，`API_RESULT failures=0`，**51 场全绿**，哈希 `34e092b7399cb608`）、`ios:probes:api_probe`（iOS 由 6 场增至 **7 场**）、三交叉目标 BUILD SUCCESSFUL。**任务书里"先落地一类真实资源/控件面（1.5/1.7/1.9 之一）"这一条未达成**：`AnimationPlayer`/`AudioStreamPlayer`/`ResourceLoader`/`FileAccess` 这些类本批没有 wrapper，1.5/1.7/1.9 保持未开始；`Control/Label/CanvasItem/Resource` 的类面已经可用，但那是 1.2 而不是那三行。**同批未闭合**：其余 1060 类、`Vector2/Color/Rect2/Transform2D/NodePath/Packed*/Variant` 类型族（= 262＋51 条具名跳过的主族）、方法签名里的枚举/`Error`、static 方法、`ptrcall` 快路径与调用开销数字。
5. **B5 语义源码分析（2.1/2.2/2.3/2.4/2.5/2.6）——B5a/B5b/B5c 全部完成（2026-11-03）**：**B5a [已验证@2026-11-03]** 逐行文本子集退役（2.1/2.2）——`tokenize` + `Cursor` 声明解析取代行匹配，`stripComments`/`maskStrings`/`splitParameters`/`canonicalType` 与"每行至多一个花括号"禁令一起删除；判据是**先对拍再换形状**：19 份既有脚本源在新旧解析器下产表 `diff -rq` IDENTICAL，之后才加第 20 份 `syntax_store.kt`（内联 lambda、返回 lambda 的 lambda、`when` 带花括号、字符/三引号/插值内引号、跨行签名与跨行注解、值是 `{` 的表达式体、顶层与 `private` 辅助声明——A–J 十组逐组比**值**）；拒绝项同时从"头注里的话"变成**跑过的负例**：`python3 dev.py verify-generator` 十六条各断退出码非 0、`文件:行: 措辞`、已部署产物逐字节不变，并有正向控制与一条走完整 `dev.py build` 的部署拒绝。桌面 **52 场全绿**、部署哈希 `ea0391c54ebc1ca4`、iOS **8 场完整探针通过**、三交叉目标 BUILD SUCCESSFUL。**B5b [已验证@2026-11-03]** 脚本继承链（2.4）：`doLast` 变三趟（`parseScriptFile` 读头 → `resolveChain` 沿类名表走到链根取**引擎基类** → `buildScript` + `mergeInherited` 就近合并方法/`@Export`/`@Signal`），**运行时一行没改**（叶子拿扁平表、仍发 `state.user.<name>(args)`，虚分派归 Kotlin）；`scene/chain_probe.gd` A–J `CHAIN_RESULT failures=0`，含继承属性元数据逐格相等、`@Export val` 写失败由 `prop_set_fail` 增量证明、继承信号寿命、祖先 `private` 辅助三处列表都不出现、继承对象导出的引用账从 Kotlin 字段读（−1→2→1→−1）；对拍再量一次（20 份源 HEAD 读者 vs 新读者 IDENTICAL）；`verify-generator` **16→25 条拒绝、正向控制 1→2 条**（第二条是合法链，判据是 `3 methods, 2 properties, inherits …` 这串计数）；桌面 **53 场全绿**、部署哈希 `15dadbdd454dd87d`、iOS **9 场**、三交叉目标 BUILD SUCCESSFUL。**B5c [已验证@2026-11-03]** 默认参数与按 arity 的重载（2.5/2.6）**与多文件同一个类的结论（2.3）**：`ParsedArgument.default`/`requiredCount` 进声明层、`ScriptMethod` 带 `requiredCount`+`defaults`、`MethodInfoTable` 公布真实 `default_argument_count` 与按**引擎 `sizeof(Variant)`**（本构建 3 个 8 字节 long）排的默认值块、生成的调用点用 `frame.hasArgument(i)` 补值、分发从 `lookup(name)` 换成 `resolve(name, count)` 并返回 `Found`/`OutOfWindow(min,max)`/`Absent`（两个数照 `gdscript_vm.cpp:526-534`）；同名多条只在窗口不相交时合法，`override` 不许重抄祖先默认值（`carryInheritedDefaults` 把字面量搬到叶子表项），两份文件声明同一个类名报**两处 `文件:行`**。新格 `defaults_applied`（替换半的直接证据）与 `arity_ambiguous`（名字键控通道答不了多条）。`scene/arity_probe.gd` A–J `ARITY_RESULT failures=0`：默认值两半**分开**验收（D 逐格比公布元数据、E 经 `Object.get_method_list()` 走内联数组再读一次、`defaults_applied=21` 与驱动手数的 `omitted_calls` 逐场相等），11 次越界调用与 3 次值拒绝各占**一个 GDScript 函数帧**（`OPCODE_BREAK`＝`goto OPSEXIT`，一次调用错误会终止当前函数——第一版连写七条只跑出 `err_too_few=1`，其余六条从没执行），并按 `store.call`／直接调用／`obj.method` 句柄／`callv` 四条通道分别断账本差值；14 条引擎打印由白名单**按条数钉死**。B5b 的 `chain-arity-clash` 就地**退役**成正向控制（那条形状现在正是合法的链上重载）。`verify-generator` **25→37 条拒绝、正向控制 2→5 条**；桌面 **54 场全绿**、部署哈希 `b05bfae90d99e666`、iOS **10 场完整探针通过**、`verify-rebuild`/`verify-failure`/`verify-editor` 复跑、三交叉目标 BUILD SUCCESSFUL。**B5 到此收完（2.1/2.2/2.3/2.4/2.5/2.6）**。
6. **B6 发布（7.1/7.5/7.6/7.7/7.8）**：Android APK 运行、macOS 导出、Release 与去源码。
7. **B7 调试与编辑器循环（5.2/5.5/4.5/4.6/3.9）**。
8. **B8 C# 对照环境（矩阵 C# 列 [C#实测] 全部行）** — 缺 dotnet SDK 与 4.8-beta2 .NET 编辑器（下载），不阻塞 1–7。
