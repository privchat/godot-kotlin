# Godot Kotlin 集成规格

生效基线为 2026-11-09 的 macOS 开发预览。本文定义架构和验收规则。逐项状态、交付证据和计划分别维护在 [C# 对等矩阵](CSHARP_PARITY_MATRIX.md)、[已验收能力](COMPLETED_CAPABILITIES.md) 与 [TODO](../TODO.md)。

## 范围与版本

- 支持 **macOS Apple Silicon**。引擎和导出模板固定为官方 Godot **4.8-beta3**（引擎提交 `c51ff06e8`），Kotlin/Native 固定为 **2.4.21**。官方归档由 [工具锁](../tools.lock.json) 记录并校验。
- 集成目标是让标准 Kotlin 脚本参与 Godot 的节点生命周期、属性、信号、编辑器开发流程及原生导出。C# 用于对照引擎行为与开发工作流，.NET 生态和其他平台属于范围外。其他平台的历史证据随对应记录保留。
- 版本向前推进。升级时同步官方引擎、导出模板、GDExtension 头文件与 API dump，重跑 Debug、Release 和目标平台验收后再更新基线。Godot 4.7.2 和旧 ABI 兼容分支属于范围外。

## 集成架构与契约

| 层 | 设计与可观察行为 |
| --- | --- |
| 引擎接口 | 以官方 GDExtension 为默认载体。运行时核对必需的 ABI，发现不兼容时明确拒绝注册。见 [GDExtension ABI](GDEXTENSION_ABI_4.8-BETA2.md)。 |
| 编译与部署 | 游戏脚本与绑定编译进 Kotlin/Native 原生库。构建期生成脚本声明表和规范化路径注册表，未知路径明确失败。库、源码镜像和适用的 dSYM 同批发布，构建或部署失败保留上一份可用产物。 |
| 脚本与所有权 | `ScriptLanguageExtension`、`ScriptExtension` 和 `GDExtensionScriptInstanceInfo3` 承载脚本派发。按作用域区分借用与持有，过期对象与脚本代际必须被拒绝。拥有的资源由对应工厂或持有者清理，重复清理幂等，Kotlin 异常在 C 回调边界内处理。跨运行时引用环按显式生命周期收口。见 [脚本 ABI 与所有权](M2_SCRIPT_LANGUAGE_ABI.md)。 |
| 类型与编辑器 | 引擎 API 由固定 dump 生成，支持范围按签名和通道核对。工具脚本与普通脚本的编辑器生命周期分开验证。K2 编辑器分析使用有界源码和依赖索引，补全与跳转依照实际作用域和声明位置。见 [API 清单](API_SURFACE.md) 和 [编辑器编译器工具](../binding/compiler-tools/editor-completion/README.md)。 |
| 调试与发布 | 源码停点以真实执行路径、源行和副作用顺序为准。Debug 与 Release 使用各自的模板与库，导出包不包含 Kotlin 源码或编译器工具，产物运行无 JVM 依赖。发布检查需在真实导出产物中执行。 |

可选引擎补丁按各自的版本、构建和证据单独记录。遇到缺口时先区分绑定实现、Kotlin/Native 工具链限制和 Godot 扩展接口不可达。引擎改动需要最小复现、具体不可达接口与已尝试的绕过。优先采用窄范围补丁，正式引擎分叉另行评估维护成本与实测收益。

可写的直接 `List<Long?>`、`List<List<Long?>>`、`Map<String, Long?>` 和 `Map<Long, Long?>` 属性可用 `@Export(exactInt64Inspector = true)` 启用无损十进制编辑。直接可写的生成枚举或位标志可空列表、二维列表及字符串键、Int64 键可空值字典也支持该选项。枚举值接受有符号 Int64 十进制值和 `null`，保留未知枚举值和位掩码。Godot 元数据仍仅用于存储。启用 Kotlin 编辑器插件时，列表输入逗号分隔的整数或 `null`，字典逐行输入键和值，例如 `"score": 9007199254740993` 或 `9007199254740993: null`。字符串键使用 JSON 引号，整数键和值使用十进制文本，可空值也可写作 `null`。二维列表逐行输入一个方括号包围的列表，例如 `[0, null]` 或 `[]`。每次最多编辑 256 项或 256 行，每行最多 256 个单元。二维列表输入最多 8192 字符。可空生成枚举二维列表的方法及属性使用有界的分离行快照，空默认列表保持正确类型。String 或 Int64 键的可空生成枚举行字典支持有界方法及存储属性，方法和属性读出的行与来源分离。支持撤销、重做和保存。插件关闭时属性仅存储。

可写的 `Map<String, List<Long?>>` 和 `Map<Long, List<Long?>>` 也可用 `@Export(exactInt64Inspector = true)`。每行使用带 JSON 引号的字符串键或十进制 Int64 键，冒号后跟方括号包围的一行，例如 `"score": [9007199254740993, null]`。最多 256 项、每行 256 单元、8192 字符。重复键、越界整数和错型输入保留原值。清空后保留键与数组值的字典类型。撤销、重做和保存回读维持 Int64 精度。

可写的 `List<List<Long>>`、`Map<String, List<Long>>` 和 `Map<Long, List<Long>>` 也支持无损十进制编辑。非空行只接收有符号 Int64 单元，输入 `null` 时保留原值。空行、清空、保存回读均保留内部 `Array[int]` 和外层容器类型。

同一无损字典编辑器也支持 `Map<String, List<Enum?>>` 与 `Map<Long, List<Enum?>>` 中已生成的枚举或位标志类型。行内使用十进制 Int64 或 `null`，完整保留未知枚举值及位掩码。限制、类型化清空和保存语义沿用 Int64 行字典。

非空的生成枚举或位标志二维列表和 String、Int64 键行字典支持方法、存储及 `@Export(exactInt64Inspector = true)`。每行保留类型化 `Array[int]`，单元只接收真实 Int64。未知枚举值与位掩码按完整原值往返，NIL 或错型使整次调用或赋值失败。每个容器和行沿用 256 项上限。

可写的 `List<List<Boolean?>>`、`List<List<String?>>`、`List<List<Boolean>>` 和 `List<List<String>>` 可用 `@Export(valueRowsInspector = true)` 启用逐行 JSON 编辑。每行输入一个数组，单元只接受声明的类型，可空单元另外接受 `null`。最多 256 行、每行 256 单元、8192 字符。非空 Boolean 行保留 `Array[bool]`，非空 String 行保留 `PackedStringArray`。空输入清空列表。超限现有值显示只读，错误输入保留原值。字符串 NUL 转义在解析前拒绝，合法 Unicode 转义和字面反斜杠文本按实际 JSON 字符串处理。支持撤销、重做、保存和默认值读取。

同一开关也接受 `Map<String, List<Boolean>>`、`Map<String, List<Boolean?>>`、`Map<Long, List<Boolean>>` 和 `Map<Long, List<Boolean?>>`，由既有无损字典编辑器接管：每行一个键加一个 JSON 布尔行，String 键写成带引号的 JSON 字符串，Int64 键写成十进制整数并按位比较，不经过浮点。重复键、越界键、未加引号的键、控制字符与 `\u0000` 转义在解析前拒绝；单元只接受 BOOL，可空行另外接受 `null`，非空行仍写出 `Array[bool]`。最多 256 个键、每行 256 单元、8192 字符，任一行不合格即整次拒绝并保留原值。空输入清空为对应的类型化字典。超限现有值显示只读，支持撤销、重做、保存和默认值读取。布尔行的 JSON 解析沿用列表编辑器同一个解析器，因此尾随逗号等该解析器接受的写法同样被接受。

非空 `List<List<Boolean>>` 的方法和存储属性使用有界的 `Array[Array[bool]]`，空单元或错型单元使整次操作失败。非空 `List<List<String>>` 的存储属性使用既有的 `Array[PackedStringArray]` ABI，方法继续遵循原有约定。两种新增存储形状最多 256 行、每行最多 256 单元，读写快照与来源分离，拒绝时属性保持原值。生成的存储元数据和默认值保留相应容器类型。

`Map<String, List<Boolean>>`、`Map<Long, List<Boolean>>` 及其可空单元形状支持方法参数、返回值和导出属性。未启用 Inspector 开关时属性只用于存储，保留 `PROPERTY_HINT_DICTIONARY_TYPE` 与 `int;Array`／`String;Array` 提示；显式启用 `@Export(valueRowsInspector = true)` 后改由上述无损字典编辑器接管，存储与方法 ABI 不变。键必须是 STRING 或原值 Int64。非空行写出类型化 `Array[bool]`，可空行允许 BOOL 和显式 NIL。最多 256 个键、每行最多 256 个单元。读写使用分离快照，错型或超限使整次操作失败。

生成 API 的属性访问器以引擎自己的属性通道为准。dump 会丢弃名字以 `_` 开头的非虚方法（`core/extension/extension_api_dump.cpp:1096-1098`），但属性条目仍指名它们（`:1245-1256`）；这类属性缺哪侧就路由哪侧到 `Object.get`／`Object.set`，由 `Object::get_native`／`set_native`（`core/object/object.cpp:395-427`、`:349-378`）转发到 dump 点名的同一个 MethodBind 并自动补上属性自己的 index，与 C# 发出的直接访问器调用同一条通道（`modules/mono/editor/bindings_generator.cpp:2792-2824`）。调用三元组保留属性自己的类而不是 `Object`，bind 经继承链找到（`core/object/class_db.cpp:1073-1103`），因此接收者类测试与编辑器类护栏不变。通道侧不认领已绑定那侧的访问器，方法拼写全部保留——C# 同样两种拼写都在，不抑制任何访问器。属性语法的前置问题仍是「读出的引用归谁」：RefCounted 类型属性没有 owner 形参时不得静默借用也不得提前释放，须先给出可证明的所有权入口，否则按名拒绝并保留访问器。属性的 Kotlin 类型取**访问器**而不是声明，与 C# 一致（`modules/mono/editor/bindings_generator.cpp:2732`），并要求 getter 返回类型与 setter 末参类型一致、index 类型一致（`:2723-2730`）。四类声明保留自己的类型：typed dictionary 形状、graph connections hint、`PROPERTY_HINT_RESOURCE_TYPE`，以及声明为对象类而访问器为容器的那 6 条——放开最后一类会让 `List<Any?>` 吞掉引擎的对象答案。行属性用写方的行类型，逐行逐元素带检查地读回。访问器方法一律与属性同时发出，属性不吞掉任何访问器：C# 对同类访问器只置 `is_hidden`（`modules/mono/editor/bindings_generator.cpp:4170-4176`），而 `is_hidden` 在方法体生成处只追加 `[EditorBrowsable(EditorBrowsableState.Never)]` 并仍发出 `public`（`:3077-3082`），是 IntelliSense 提示而不是删除；Kotlin 无等价属性，故两种拼写都公开。覆盖率报告的 `coveredByProperty` 因此恒为 **0**，`reconcile` 在任何成员回到该桶时使构建失败。

## Godot 内置 Kotlin 编辑器

内置编辑器采用 **Kotlin Compiler PSI + Kotlin Analysis API（K2）** 作为目标架构。分析工具在独立进程运行，通过 Godot 的 `ScriptLanguageExtension` 补全和符号跳转入口提供结果。游戏运行与导出不加载编辑器工具，导出包保持原生运行且无 JVM 依赖。

| 层 | 职责 |
| --- | --- |
| Godot 编辑器 | 保留已有快速补全。为精确补全、悬停和跳转传递光标、当前源码和可识别的未保存标签页。应用结果前重新核对请求及缓冲区。关闭编辑器或重载语言时取消请求。 |
| 项目模型 | 从 Gradle 发布的可信清单读取当前 Native 目标的源码集、生成绑定、KLIB 与源码附件。未保存缓冲区优先于磁盘。保留授权根、规范路径、文件与字节预算、截止时间和附件摘要检查。 |
| Kotlin PSI | 提供官方语法树，定位光标处表达式、声明、注释、字符串及精确源码范围。保留实际使用位置及 UTF-16 坐标。 |
| Kotlin Analysis API / K2 | 在目标模块与依赖中解析作用域、类型、实际重载和声明。跳转时保持 KLIB 与源码附件的唯一配对，并核对声明范围。缺少证据、有歧义或过期时拒绝跳转。 |

目前交付的独立分析器使用固定版本的 Native K2 编译器和现有查询协议。先在同一版本的 Analysis API Standalone 中核对 `macosArm64` 模块、实际 KLIB 和未保存缓冲区。迁移按功能逐项进行。某项只有在真实无头 CodeEdit 对照中通过类型、补全、准确跳转、拒绝分支、取消和时间预算后，才切到新后端。旧后端继续处理其已验收的功能。单独验证 Analysis API 无法提供的 Native 二进制源码坐标能力。项目的作用域和类型判断以 Kotlin 工具链结果为准。可选 Analysis API 已在有界 CodeEdit 会话验证局部无参调用，以及显式导入、最多两个 Int、Long、Byte、Short、Boolean、有限 Float 或 Double、无插值 String 字面量或由这类字面量直接初始化的同缓冲区局部 val 的顶层调用。显式导入可用唯一别名访问跨文件顶层声明。使用点保留别名，目标坐标指向原声明。可见导入名称发生碰撞时由 FIR 处理。跨文件顶层调用也可用紧凑的包限定名。预筛检查授权快照包含该包，K2 必须解析到同一包的唯一顶层声明并核对实际接收者语法。成员、安全调用、扩展接收者及包名段之间或最终点号前有空白的限定形状继续使用 FIR。数值实参可以包含单一的一元正号或负号，局部不可变值可直接由这类表达式初始化。解析核对编译器求出的常量、实参和形参类型。可解析的无后缀 Long、Byte 和 Short 支持该跳转，Long 最小值及未证明的形状继续交由 FIR。Char 字面量和由它直接初始化的不可变局部值也可跳转，核对合法的单字符、已覆盖的反斜杠转义或四位 Unicode 转义以及编译器解析出的非空 Char 类型。其余字符文本继续使用 FIR 恢复。带实参的跳转须由 K2 解析唯一调用、确认位置或命名实参与形参的映射并核对具体类型。位置变参元素可映射到同一形参，但每个元素须与 K2 给出的非空内置元素类型一致。实参和形参各最多两个，非尾部变参后的形参可按名提供。同一缓冲区的已初始化局部 `val` 若由 K2 确认声明、引用和初始化器与形参都具有同一个精确的 Kotlin 基本类型数组（`BooleanArray`、`CharArray`、`ByteArray`、`ShortArray`、`IntArray`、`LongArray`、`FloatArray` 或 `DoubleArray`）类型，可作为一次展开或命名变参数组。该形状可带一个普通实参，仍服从两个实参上限。可变变量、错型初始化器、混合展开与元素、未核实数组及无实参变参使用 FIR。可省略 K2 证明具有声明默认值的普通形参，包含位置实参省略尾部、命名实参省略前部和全部省略。提供的实参仍按上述类型与映射规则核对。局部零实参调用也可指向一到两个均有默认值的形参。缺少必填参数或映射无法证明时交由 FIR。接收者、泛型、上下文参数及 suspend 声明继续由现有后端处理。大型项目可显式启用扩展索引，依赖遍历最多 128 层，文件数、字节数和查询时限继续独立限制。跳转请求另按光标声明及其依赖闭包优先于普通档位选择索引，超预算闭包不再因目录顺序丢弃跳转目标，字节预算也先读该目标。声明读取允许类型参数列表跨换行，因此 `fun <T>` 单独成行后接函数名的候选同样被识别并种子化。每个 `fun` 的名称逐个结构化确认：类型参数列表（含带实参的注解）、接收者类型与可空标记按括号配对走完，取紧邻 `(` 的那个名字，因此 `fun <@Ann("x") T>` 不会把注解名当成函数名，跨行与单行两种写法一样。该优先仍在同一文件数、字节数和层级预算内，且只做词法选择：歧义、不可见与不存在的名字继续由 K2 拒绝。无法用单个标识符命名的查询范围（含反引号转义名）不做种子，保持原有顺序。扫描或预算丢弃任何内容后，跳转还须先证明语料本身能决定该调用：光标调用的名字本身、其实参、外围声明的形参与父类型名、缓冲区局部绑定的类型，以及每个候选文件的引用，按调用点可见的包逐一核对，凡走到被排除的声明即拒绝。被编译器预算排除的文件在独立的 16 MiB 证明读取额度内整文件读取，因此 16 KiB 头部之后的声明同样计入；额度耗尽、文件在扫描后变化或形状无法建模都拒绝。任一 `fun` 的名称无法这样确认时（例如匿名函数），该文件的声明不可枚举，证明直接拒绝：漏识别不得当作候选不存在，匹配数量相等也不能代替逐个确认。`fun interface` 声明的是分类器，不计入函数关键字。导入别名、解构声明、反引号转义名、引入自身接收者的表达式体或块实参，以及不是普通顶层 `fun` 的候选，各自拒绝。限定调用只有当限定部分是缓冲区中可读的单个局部 `val`/`var` 标识符、且其初始化器引用的名字一并纳入同一闭包时才可证明；包路径、安全调用、表达式接收者与无可读声明的接收者仍拒绝。索引超过 256 个文件时另有相关性过滤，只保留优先文件与调用点可见的包；它不会丢掉调用点可见的包，因此不算预算丢弃，也不触发该证明。扫描本身丢失文件时直接拒绝，因为存在无人枚举的声明。该证明仍是词法的：歧义、不可见与不存在的名字继续由 K2 拒绝。补全与悬停继续使用被截断的语料，因为它们列出候选而不指定唯一坐标。编译器的文件、字节、层级预算、扫描时限与取消路径不变。

扩展索引对超过 16 KiB 的文件，以相同大小和头部摘要筛选疑似镜像。完整内容摘要及读取前后的文件身份与时间信息一致时，才在依赖排序前去重。验证最多读取 16 MiB，计入已有四秒扫描时限。不同尾部和未核实的候选继续参与索引，编译器的文件数、字节数和依赖层级上限沿用原值。

Kotlin/Native 附件跳转校验唯一的 KLIB 与源码归档配对、内容摘要和 UTF-16 声明范围。词段之间以单个 ASCII 连字符连接的反引号声明可用普通别名定位，已验收函数重载、属性读取和构造器。验证使用完整声明 token，同宽错名和超出已验名称范围的标点拒绝预览。

Detekt `2.0.0-alpha.6` 用于可选代码质量检查。ktlint 用于可选格式化。两者独立于编辑器语义协议。参考 [Kotlin Analysis API](https://analysis-api.kotlinlang.org/) 和 [现有编辑器工具](../binding/compiler-tools/editor-completion/README.md)。

## 依赖与许可证

引擎接入以官方 Godot 的 MIT 头文件和 API 描述为基础。引入外部代码或依赖时记录来源、版本和许可证，发布时保留适用的许可与归属声明。引擎补丁同样纳入该检查。

## 已确认的行为边界

- 重载分派和引擎按名查询的元数据分别验收。按名查询当前只返回一个签名，这是**引擎接口形状，与 C# 平级**而非本绑定的缺口：`Script::get_script_method_argument_count` 先取 `get_method_info(p_method)` 再答 `mi.arguments.size()`，整个入口只有名字一个键（`core/object/script_language.cpp:122-136`）；C# 的同名覆写遍历 `methods` 并在**第一条名字命中处直接返回** `E.method_info.arguments.size()`（`modules/mono/csharp_script.cpp:2741-2762`），本绑定的 `lookup(name)` 同样返回表里第一条名字命中（`binding/src/nativeMain/kotlin/godot/binding/KotlinScriptMethods.kt:380-386`）。三者都只能答其中一条，`Callable.get_argument_count` 因此在重载集上不准，任何语言同样。本绑定比 C# 多做一件事：`nameMatches` 数出同名条数（`KotlinScriptMethods.kt:389-396`），由 `KotlinScript.kt:1772` 在 `> 1` 时记进 `arity_ambiguous` 格（`arity_probe` F 实测 1），把不准显式记账而不是静默。分派本身不受影响，仍按 arity 窗口选体。
- 非空对象容器拒绝空槽，是**Kotlin 非空类型契约，与 C# 平级**而非本绑定的缺口（P5-305）。`@Export …: List<W>`／`Map<String, W>`（W 为 Node 或 Resource 类）元素不可空：写入含 null 的容器整次拒绝，旧值与旧租约分毫不动；要允许空槽须声明可空元素 `List<W?>`／`Map<String, W?>`。三种语言发布**完全相同**的元数据，空性不进类型形状：Kotlin 生成器算元数据前剥掉元素 `?`（`binding/script-tables.gradle.kts:6113` `rawType.replace("?>", ">")`），把空性另存为 `elementNullable` 布尔（`:8159-8160`）；C# 数组 hintString 是 `元素VariantType/元素Hint:hint_string`、hint 恒 `TypeString`，同样不编码空性（`modules/mono/editor/Godot.NET.Sdk/Godot.SourceGenerators/ScriptPropertiesGenerator.cs:907-918`）。引擎层 OBJECT 类型化容器本就接纳 NIL（`core/variant/container_type_validate.h:59-62`），故 GDScript `Array[W]` 与 C# `Array<T>` 都保留 null 元素：GDScript 孪生在本驱动逐格实测（`test-project/scene/export_probe.gd` 的 `_null_slot_twin` n1/n2，`twin_allies: Array[Node2D]`／`twin_pack: Array[Resource]` 写 `[x, null]` 后 size==2、`[1]==null`、`is_typed` 且类型类不变；改前红把 n1 翻成「丢空槽」实证断言非空，见 `logs/qoder-parity/p5305-34-nullslot-negative-control.log` 与 `p5305-34-nullslot-after.log`）；C# 侧按源码裁定——`Array<T>` 索引器 setter（`modules/mono/glue/GodotSharp/GodotSharp/Core/Array.cs:1466-1486`）与 `Add`（`:1651-1658`）都无 null 检查，`VariantUtils.CreateFromGodotObject(null)` 折成 default NIL（`Core/NativeInterop/VariantUtils.cs:345-346`、`:336-339`），读回 `ConvertToGodotObjectPtr` 把 NIL 折成 `IntPtr.Zero`（`:493-497`），活 C# `Array<T>` 空槽驱动留待 P5-307 逐行实测。Kotlin 非空拒绝在绑定边界：`KotlinScriptProperties.kt:801-803` 按 `elementNullable` 选 `memberIds`／`nullableMemberIds`，`GodotContainers.kt:886 memberIds → :806 ids → scalars` 把不是 Instance 的 Nil 拒成 null，`readPropertyValue` 答 null 后 `siSet` 记 `prop_set_fail` 并在赋值前返回（`KotlinScript.kt:1990-1993`，拒绝不取租约）；可空拼写 `nullableMemberIds` 把 Nil 映成 `0L` 接纳（`GodotContainers.kt:896`）。n3/n4 在同一驱动逐格实测非空 `allies`／`pack` 拒 `[x, null]`（`prop_set_fail` 窗口 +1、存表不动），可空接纳另见 `container_export_probe.gd:202/210`、`base_probe.gd:239-249`。编辑器 Inspector 的「Add Element」对**两种**拼写都存 `[null]` 占位（`logs/qoder-parity/p5305-34-editor-gui.log:59/62`，`EDITOR_GUI_RESULT failures=0`），Kotlin 非空契约只在 Kotlin 运行处兑现：运行期 `looks=16 strict=0`（可空接纳并填充、非空拒空槽，`p5305-34-editor-gui-run.log:21`，`EDITOR_GUI_RUN_RESULT failures=0`）。GDScript `Array[W]` 与 C# `Array<T>` 运行期都允许 null，Kotlin 非空 `List<W>` 运行期拒绝，是比引擎默认更严的**非空类型契约**——要引擎默认的允许空槽行为，声明可空 `List<W?>` 即得，C# 以可空引用类型（`T?`）表达同一意图。这是语言契约差异，不是能力缺口；所有权回滚和清理仍按整个调用或写入验证。
- 引擎答案的 Dictionary 通用读路径只承载 String 键（`GodotContainers.kt` 的 `readDictionary`，`CValue.Entries` 键类型就是 `String`）。`Translation.messages` 的 Array 键读经 **P5-303 命名 opt-in** 解锁：生成器只对这一条属性发 `EngineCall.arrayKeyDictionary`，`readArrayKeyDictionary` 用引擎 `keys()` 的原始键 Variant 查值（重建会把 STRING_NAME 折成 String，`Array[String]` 与引擎 `Array[StringName]` 键不相等），Kotlin 面 Map 键仍是 `List<String>`；其余 String 键 Dictionary（`Image.data` 等）逐字未动，非 String 键写仍整次拒绝。C# 的 `Godot.Collections.Dictionary` 键是 `Variant`，不受此限。
- MultiMesh 的逐实例分量值在无头不可观测：dummy 渲染存储的 setter 是空实现、getter 返回默认值（`servers/rendering/dummy/storage/mesh_storage.h:196-199`、`:207-210`）。packed 数组是否越过以与渲染器无关的证据判定——`set_instance_transform_2d` 的 `changed` 发射计数（`scene/resources/multimesh.cpp:268`），并以 GDScript 自己写同样被丢弃作为对照。分量读回留待提供 RenderingDevice 的环境。
- 编辑器重载与运行中游戏状态迁移分别验收。运行中的游戏进程内换码是**引擎限制，本绑定不可修**：`GDExtensionManager::reload_extension` 在非 `TOOLS_ENABLED` 编译下直接 `ERR_FAIL_V_MSG(LOAD_STATUS_FAILED, "GDExtensions can only be reloaded in an editor build.")`，在 tools 编译下再要求 `Engine::is_extension_reloading_enabled()`，否则 `LOAD_STATUS_FAILED` 与 "GDExtension reloading is disabled."，恢复模式提示同样拒绝（`core/extension/gdextension_manager.cpp:161-169`）。该开关只在 `#ifdef TOOLS_ENABLED` 且 `if (editor)` 分支里被打开（`main/main.cpp:2210-2213`）；非 tools 编译的 setter 是空实现、getter 恒 `false`（`core/config/engine.h:189-190`，对照 tools 侧 `:177-178`）。`reload_limit_probe` 在运行中的游戏里直接调 `GDExtensionManager.reload_extension` 实证了这两条报文：源工程的游戏进程（tools 构建、非编辑器）得 "GDExtension reloading is disabled."，Debug/Release 导出产物得 "GDExtensions can only be reloaded in an editor build."，之后 Kotlin 库照常应答。GDScript 的运行中重载走解释器重新编译，GDExtension 语言没有对应入口；C# 有**自己的**同形门禁——`CSharpLanguage::reload_assemblies()` 在 `!Engine::is_editor_hint()` 时直接 return，注释写明「we can only reload assemblies in the editor」（`modules/mono/csharp_script.cpp:625`、`:631-635`），`reload_tool_script` 以 `CRASH_COND(!is_editor_hint())` 拒绝非编辑器调用（`:580`），所以运行中游戏不换码是两侧一致的边界。编辑器内的热重载不受此限，按上一条验收。
- 单例派生的物理服务器扩展（`PhysicsServer2DExtension`／`PhysicsServer3DExtension`）**按名拒绝**，不做可继承表示（P5-304，TODO 明许的「证明当前范围不可触发并点名拒绝」一支）。自定义服务器的注册→回调→注销链在**无头单进程不可触发，C# 同样**：活动服务器只在启动时由 `PhysicsServer2DManager::initialize_server`（`main/main.cpp:3893`，先于 `ScriptServer::init_languages` `:3902` 与任何游戏脚本）按 `physics/2d/physics_engine` 设置创建，创建回调只经 `new_server`／`new_default_server`（`servers/physics_2d/physics_server_2d_manager.cpp:142/154`）调用，而这两个入口都不向脚本绑定（`_bind_methods` 只绑 `register_server`／`set_default_server`，`:94-95`）；该设置 restart-if-changed（`:89`，默认 "DEFAULT"，`servers/register_server_types.cpp:322`），引擎也没有任何 `unregister_server`／`remove_server` API。运行期 `register_server` 只把 Callable 存进列表（重复名触发 `ERR_FAIL_COND(find_server_id != -1)` 证明已存），回调在本进程内永不触发，活动服务器仍是启动默认。X24（`api_probe` 的 `_physics_server_registration`）实测 `fired_on_register=false fired_on_default=false active_ok=true`、`boundary=0`、引擎错误行仍恰 4；改前红模拟回调触发证明断言非空（`API_FAIL X24`、`failures=1`、`PROBE_RC=1`，非崩溃），存储证明见 `logs/qoder-parity/p5304-registration-probe.log`。生成器拒绝点是 `binding/godot-api.gradle.kts` 的 `bulkCoreClasses.add`（父类在 `apiSingletons` 即拒），精确理由逐字记入 `docs/API_SURFACE.md`。可继承表示本身（C# 的 `<Name>Instance` 拆分，`modules/mono/editor/bindings_generator.cpp:4443-4454`）连同 334 条含原生指针出参（`RayResult*` 等）的虚方法 marshalling 留待可触发环境，不在当前范围；这是引擎范围限制下的诚实裁定，不是静默丢弃。
- 明确授权的本地文件远端支持大写百分号编码的非 NUL ASCII 控制字符及 UTF-8 编码的 C1 控制字符（U+0080–U+009F）。规范转义必须大写，拒绝原始控制字符、重复编码、非法 UTF-8、编码 NUL 和分隔符。
- 合并预览与应用使用精确路径，支持除 NUL、LF、CR 之外的 ASCII 控制字符及 C1。审查面板将制表符显示为 `\t`，其余控制字符显示为大写 Unicode 转义，提交使用原始路径键。官方编辑器的文件扫描缓存以换行为记录边界，LF 与 CR 路径继续拒绝。
- 续行断点对布尔形参、常量、可证明纯的内置比较及其纯 `&&`、`||` 或内置布尔 `!`、`and`、`or`、`xor` 组合选择且两臂可证明纯的内置 `if` 值刷新局部变量，已实测 Int 区间端点和 Char 的 `when` 主体、标签。含不透明选择器或分支回调时保留已有快照路径。无主体 `when` 值至少包含一个布尔守卫和 `else`，各守卫须由直接布尔形参、常量、已覆盖内置比较或其纯短路、内置布尔组合构成，各臂须可证明纯，按首个匹配分支执行。已实测 Int 与 Long 混合顺序比较、Char 顺序比较和 IEEE Double 相等。自定义比较保留回退。
- 未保存缓冲区差异对超过百万矩阵单元的输入先裁去相同开头。末尾换行状态一致时再裁去相同结尾，按原始行号返回变动。变动窗口仍超过矩阵预算时，用最多 128 次插入或删除、百万次行比较的 Myers 搜索处理稀疏差异。两个预算都无法处理时返回拒绝。仅变更末尾换行时保留最后一行的替换表示。
- 原生 Git 历史面板以首父差异为基准。Git 在 50% 相似度和 `-l256` 的检测设置下识别的重命名及复制保留源路径和目标路径，面板显示目标路径及改动行。二进制修改、可执行位变化和空文件新增也可显示路径，保持零文本区块。历史中的文件删除以原路径显示标题，文本删除仍保留真实行区块。Git 子模块指针的新增、更新和删除以短格式显示提交对象 ID，文件末尾换行的新增或删除将 Git 缺少末尾换行标记附于对应行。历史查询保持只读。
- 无头编辑器验收覆盖真实编辑器对象与调用路径。系统窗口、输入权限、GPU 和远端 CI 按各自环境留证。验收期间保持无头，除非另有授权与独立测试环境。

## 验收与发布

1. 从干净副本运行 `python3 ci.py --headless --tools <归档目录>`。核对工具安装、Native 构建、JVM 门禁、无头回归、Debug 导出、Release 导出和示例运行。
2. 对新增能力使用真实引擎入口和对应验收场景。记录退出码、成功标记、预期错误、拒绝后的状态和必要的清理计数。API 生成变更补跑 `python3 dev.py verify-generator` 与 `python3 dev.py verify-coverage`。
3. 核对两种导出产物各自的模板和库、PCK 内容与产物内用例。发布归档另外运行 `python3 release.py verify --headless --tools <归档目录>`。窗口、设备和远端工作流分别记录运行环境与结果。
4. 证据绑定功能提交、工具基线、运行方式和原始日志。逐条按 [C# 对等矩阵](CSHARP_PARITY_MATRIX.md) 的行为判据核销，并在 [macOS 核销表](MACOS_SIGNOFF.md) 中查对应证明。部分能力通过时记录已测范围，把剩余工作留在 TODO。

使用命令和当前示例见 [README](../README.md)。早期设计决策见 [语言集成 V2 历史稿](GODOT_KOTLIN_INTEGRATED_LANGUAGE_SPEC_V2.md) 和 [Fork 构建 V1 历史稿](GODOT_KOTLIN_NATIVE_FORK_BUILD_SPEC_V1.md)。
