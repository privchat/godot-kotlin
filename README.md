# Godot Kotlin

用 **Kotlin** 在 Godot 中编写游戏逻辑、场景脚本和编辑器工具。项目以 Kotlin/Native 和 GDExtension 将绑定与游戏脚本编译为原生库。游戏运行和导出产物无需 JVM，构建机使用 JDK 和 Gradle。

**当前为集成预览，支持 macOS Apple Silicon。** 构建目标为官方 **Godot 4.8-stable**（引擎提交 `6b1d9928d`），由 [工具锁](tools.lock.json) 固定。正式版验收进度见 [TODO](TODO.md)。下列工作流保留各自已验收的引擎版本和证据。这里按开发者工作流列出能力和适用范围。逐签名、逐回调的验收入口见 [API 清单](docs/API_SURFACE.md) 和 [C# 能力矩阵](docs/CSHARP_PARITY_MATRIX.md)。

- [快速开始](#快速开始)
- [按模块查看能力](#按模块查看能力)
- [与 Godot C# 对比](#与-godot-c-对比)
- [接入自己的工程](#接入自己的工程)
- [从 C# 迁移场景前检查枚举、整数和空槽](parity/scene-transfer/README.md)
- [验证与发布](#验证与发布)

## 快速开始

准备 Apple Silicon Mac、Xcode 工具链、Python 3 和 JDK 17+。把 [工具锁](tools.lock.json) 指定的官方编辑器和导出模板归档放进同一目录，再在仓库根目录执行以下命令。完整验收还需检出工具锁记录的 Godot 源码提交，默认读取相邻的 `godot` 目录，也可用 `ci.py --engine-source` 指向对应源码。

```sh
python3 dev.py setup --from /path/to/archives
python3 dev.py build
python3 dev.py run
```

`setup` 校验归档的 SHA-256，`build` 编译并部署 Kotlin 脚本和原生库，`run` 用无头 Godot 运行仓库的基础场景。需要查看项目时用 `python3 dev.py editor`，它会为编辑器发布 Kotlin 源码模型。

想先看一个完整小游戏，可以构建并自动游玩 [Kotlin Dodge](examples/kotlin-dodge/README.md)。它演示角色输入、碰撞、动画、音效、场景切换、HUD 和本地最高分。

```sh
python3 demo.py build
python3 demo.py play
```

## 按模块查看能力

表中列出已有实现和验收记录的工作流。每项适用范围以对应证据为准。新提交的专项验收与整轮验收按被测提交分别记录。

- [脚本、类型绑定与运行时](#脚本类型绑定与运行时)
- [游戏玩法、呈现与数据](#游戏玩法呈现与数据)
- [Godot 编辑器与扩展](#godot-编辑器与扩展)
- [Kotlin 源码工具与调试](#kotlin-源码工具与调试)
- [Git、构建与交付](#git构建与交付)

### 脚本、类型绑定与运行时

| 模块 | 开发者可以做什么 | 参考 |
| --- | --- | --- |
| 脚本注册与场景生命周期 | 给 Node、Resource 和工具对象挂载 `.kt`，用资源路径加载脚本和实例化场景。覆盖进出场景树、`_ready`、逐帧与逐物理帧回调，以及已绑定的通知、输入和绘制虚方法。 | [脚本 ABI](docs/M2_SCRIPT_LANGUAGE_ABI.md)、[虚方法调用点](docs/API_SURFACE.md#已复核的虚方法调用点) |
| 脚本加载与跨语言调用 | 运行多个已编译 Kotlin 脚本，按 `res://` 路径加载，在 Kotlin 与 GDScript 之间调用已注册方法、读取属性并连接信号。脚本替换后旧实例句柄失效。支持将[同类型打包数组](logs/development/stable-4.8-packed-rest/README.md)作为唯一的可变参数传入。 | [脚本 ABI](docs/M2_SCRIPT_LANGUAGE_ABI.md)、[跨脚本调用](docs/CSHARP_PARITY_MATRIX.md#2-kotlin-源码与生成) |
| 脚本声明与继承 | 继承 Godot 类型或 Kotlin 脚本类，声明 `@GlobalClass`、`@Icon`、`@Tool`、`@Export`、`@Signal`、`@Rpc`。支持已覆盖的默认参数、变参和参数数量区间互不重叠的引擎侧重载。 | [源码与生成](docs/CSHARP_PARITY_MATRIX.md#2-kotlin-源码与生成) |
| 类型化引擎 API | 生成类型化类、方法、属性和枚举，另有手写绑定。可以调用节点、资源、单例和服务器，并使用 `Vector*`、变换、`Color`、`StringName`、`NodePath`、RID 和位标志。当前生成清单为 **1,058 类、15,700 个方法、4,264 个属性**，清单另列跳过项和原因。 | [API 清单](docs/API_SURFACE.md) |
| Variant、容器与事件 | 在已支持签名中交换可空值、打包数组、Kotlin `List`／`Map`、类型化 Array／Dictionary 及其已覆盖的嵌套形状。用 `Callable` 和信号连接、发射与断开回调。 | [容器、枚举与信号](docs/CSHARP_PARITY_MATRIX.md#1-类型化-godot-api自动生成) |
| 所有权、线程与错误边界 | 通过借用句柄访问节点，通过拥有句柄管理 RefCounted 资源。对应入口覆盖脚本替换、旧句柄失效、回调异常、容器交接、资源释放和后台信号的主线程投递。引擎 API 仍遵循 Godot 的线程约束。标准精度基线及不兼容双精度 ABI 的启动拒绝均有记录。 | [安全与生命周期](docs/CSHARP_PARITY_MATRIX.md#6-安全与生命周期)、[精度探针](logs/development/abi-precision.json) |

### 游戏玩法、呈现与数据

| 模块 | 开发者可以做什么 | 参考 |
| --- | --- | --- |
| 场景与 UI | 搭建节点树和 HUD，实例化与切换场景，通过 Control、布局容器、按钮、列表、菜单、文本和主题构建界面。OptionButton 与 PopupMenu 可设置、读回和清理已验收的类型化元数据。 | [Kotlin Dodge 示例](examples/kotlin-dodge/README.md)、[菜单元数据验收](logs/development/beta3-p0-main-regression-gate-coverage/manifest.json) |
| 输入事件与动作配置 | 读取和设置已覆盖的 InputMap 动作、物理和逻辑按键、修饰键及手柄事件。使用节点输入和 Control GUI 回调处理游戏输入。 | [输入动作实测](logs/development/beta3-p0-input-action-bindings/result.json) |
| 2D／3D 物理与导航 | 使用碰撞信号和射线、点、形状查询，读取路径和导航地图，使用 AStar、TileMapLayer 和 GridMap 的已绑定入口。导航探针会等待异步地图发布再读取几何或路径。 | [API 清单](docs/API_SURFACE.md)、[导航地图验收](logs/development/beta3-p0-main-nav-map-synchronization/manifest.json) |
| 渲染、网格与着色器 | 管理相机、灯光、纹理、材质、网格和绘制辅助对象。使用已覆盖的网格索引、材质槽、VisualShader 和自定义绘制回调。独占空闲本地设备支持 [12 种格式逐级读回](logs/development/stable-4.8-metal-formats/README.md)，也可[逐面读取立方体贴图及数组](logs/development/stable-4.8-cube-faces/README.md)，包括[16 种 BC 压缩格式](logs/development/stable-4.8-cube-bc/README.md)。调用会等待 GPU 完成。官方窗口读回、XR VRS 和部分 MultiMesh 设备结果仍待独立验收。 | [API 清单](docs/API_SURFACE.md)、[GPU 待办](TODO.md#第二组--环境与引擎入口) |
| 动画、骨骼与媒体 | 驱动 AnimationPlayer、AnimationTree、混合和状态机。已覆盖 VALUE／METHOD 关键帧、部分骨骼修改器及动画资源的保存重载。可播放音效、操作音频流和使用已验收的视频扩展回调。真实视频像素另有设备验收要求。 | [已验收能力](docs/COMPLETED_CAPABILITIES.md)、[复合关键帧对照](logs/development/beta3-p0-main-cleanup-exits-builder-watch-animation-values-git-utf8/manifest.json) |
| 资源、文件与存档 | 通过 ResourceLoader／ResourceSaver 读写场景和资源，查询后台加载进度，通过 FileAccess／DirAccess 访问 `res://` 和 `user://`，保存和读取已覆盖的类型化 Variant。 | [API 清单](docs/API_SURFACE.md)、[文件与资源对照](docs/CSHARP_PARITY_MATRIX.md#1-类型化-godot-api自动生成) |
| 多人联机 | 用 `@Rpc` 声明远程调用，设置传输模式和通道。已验证多人联机数据包、Peer 回调及其参数位宽。 | [脚本与 RPC](docs/CSHARP_PARITY_MATRIX.md#2-kotlin-源码与生成)、[Peer 回调验收](logs/development/beta3-p0-multiplayer-peer-widths/result.json) |
| 本地化 | 使用翻译资源、消息键及复数列表。编辑器侧支持已验收的本地化模板回调。 | [本地化模板与资源转换](docs/COMPLETED_CAPABILITIES.md#官方-beta3-的本地化模板与资源转换对照) |

### Godot 编辑器与扩展

| 模块 | 开发者可以做什么 | 参考 |
| --- | --- | --- |
| Inspector 与场景编辑 | 编辑导出的标量、枚举、位标志、节点、资源引用和已覆盖的容器。生成的位标志可用 `@Export(exactInt64Inspector = true)` 开启[保留高位的复选框](logs/development/stable-4.8-inspector-flags/README.md)。使用资源选择器、类型化剪贴板、属性回退、撤销／重做及场景保存重载。 | [编辑器集成](docs/CSHARP_PARITY_MATRIX.md#3-编辑器集成)、[集成契约](docs/SPEC.md#集成架构与契约) |
| 插件、菜单与编辑器脚本 | 编写 `@Tool` 脚本和插件，扩展菜单、命令面板、Inspector、场景树和主屏幕。使用已验证的 Filesystem 右键菜单、EditorScript、语法高亮器与 Gizmo 工厂。真实 Gizmo 拖拽仍待窗口复验。 | [编辑器集成](docs/CSHARP_PARITY_MATRIX.md#3-编辑器集成)、[虚方法调用点](docs/API_SURFACE.md#已复核的虚方法调用点) |
| 导入、转换与预览 | 注册已覆盖的资源导入、Inspector 资源转换、场景后处理及 glTF 导入／导出回调。CPU 资源预览覆盖工作线程调度、脚本换代和注销清理。GPU 交付另行验收。 | [资源预览](docs/KOTLIN_RESOURCE_PREVIEW.md)、[已验收能力](docs/COMPLETED_CAPABILITIES.md) |
| 编辑器工作区 | 使用已验收的工作区状态、插件停靠面板和编辑器 Debugger 消息。消息可往返精确 Int64 和嵌套打包数据，超限请求会被拒绝。 | [工作区状态](logs/development/beta3-p0-editor-workspace-state/result.json)、[调试消息](logs/development/beta3-p0-editor-debugger-payload/result.json) |
| 导出适配 | 扩展导出选项和已覆盖的回调。Kotlin Pack 可生成数据包或独立应用。官方引擎可导出全部资源，独立应用的场景／资源筛选使用对应 beta3 引擎补丁。 | [独立应用实跑](logs/development/custom-standalone-app.json)、[筛选模式验收](logs/development/p5-229-standalone.json) |

### Kotlin 源码工具与调试

| 模块 | 开发者可以做什么 | 参考 |
| --- | --- | --- |
| 源码项目模型 | 在 Godot CodeEdit 中分析项目脚本、已授权的 Gradle 源集、打开的未保存缓冲区和匹配的 Native KLIB 源码。Kotlin PSI 提供源码结构，K2 提供语义。Native K2/FIR 是默认路径，独立 Analysis API 路径另有专项验收。 | [编辑器架构](docs/SPEC.md#godot-内置-kotlin-编辑器)、[编译器工具配置](binding/compiler-tools/editor-completion/README.md) |
| 跨行替换模板成员 | 在普通 .kt 脚本的字符串模板中，保留成员前缀，选中旧名称余部及接下来要删除的整行属性链，执行项目工具菜单的 `Replace Selected Kotlin Template Tail`。回车确认，Esc 取消。 | [选区示例与限制](logs/development/stable-4.8-template-tail/README.md) |
| 字符串模板补全 | 在内置编辑器启用 Kotlin 插件和 K2 宿主，打开已注册的 .kt 脚本。光标放在模板成员名中，使用项目工具菜单的 `Complete Kotlin Template`，从候选列表确认单行替换，可撤销。 | [官方无头编辑器验收及窗口限制](logs/development/stable-4.8-script-template/README.md) |
| 补全、导航与声明预览 | 使用类型推断、成员和扩展补全、命名实参、定义跳转和声明提示。实参重载导航覆盖已验证的接收者、别名及构造调用。超预算时，跳转要求影响解析的候选和类型依赖完整。缺失、歧义、不可见或过期的目标会被拒绝。 | [P1–P4 验收](docs/COMPLETED_CAPABILITIES.md#kotlin-源码分析和导航的-p1p4-验收)、[接收者与拒绝](logs/development/beta3-p0-main-receiver-contracts/manifest.json) |
| 断点、单步和 Watch | 在真实 Godot 远程调试会话使用作者源码映射、断点和条件断点，检查调用栈、局部值及已支持的 Watch 快照。覆盖已验收的续行表达式、分支、循环与回调。 | [调试验收](docs/CSHARP_PARITY_MATRIX.md#5-调试)、[Watch 回归](logs/development/beta3-p0-main-regression-gate-coverage/manifest.json) |
| 性能分析与外部附着 | 使用脚本性能采样和已验收的自定义性能分析器。macOS 开发签名副本支持 LLDB 和已复验的 LLDB DAP 附着。实际 VS Code CodeLLDB 窗口及部分混合调试流程仍待复验。 | [性能分析相关验收](docs/COMPLETED_CAPABILITIES.md#官方-beta3-自定义性能分析器)、[IDE 附着证据](logs/development/beta3-ide-attach/README.md) |

### Git、构建与交付

| 模块 | 开发者可以做什么 | 参考 |
| --- | --- | --- |
| Git 面板与缓冲区差异 | 检查工作树、历史、索引、逐行差异和未保存文本。通过原生 VCS 面板执行已覆盖的暂存、撤销暂存，以及 Split／Unified 冲突预览。已验证跨读取块的 UTF-8 及经授权的未跟踪文件预览。 | [Git 工作流](logs/development/vcs-workflow.md)、[面板验收](logs/development/beta3-p0-main-regression-gate-coverage/manifest.json)、[冲突预览](logs/development/beta3-p0-vcs-native-conflict-preview/manifest.json) |
| Git 远端、工作树与冲突 | 执行经授权的 Fetch／Pull，处理已覆盖的快进、分叉合并、重命名和目录冲突。关联工作树支持已验收的定向编辑器刷新和中断恢复。子模块支持经明确授权的部分 HTTPS／SSH 对端与网络配置。超出已验证的冲突布局和路径条件时会拒绝相应操作。 | [Git 工作流](logs/development/vcs-workflow.md)、[恢复条件](docs/LINKED_PULL_RECOVERY.md) |
| 构建、部署与编辑循环 | 用固定输入生成脚本绑定并通过 Gradle 构建。在编辑器触发重建，分阶段部署下一次启动用的原生库。已有构建失败回滚与受影响标签刷新证据。 | [构建与开发循环](docs/CSHARP_PARITY_MATRIX.md#4-构建与开发循环) |
| 原生产物、导出与实跑 | macOS Apple Silicon 支持 Debug／Release、无 Kotlin 源码 PCK 和独立应用。产物可以无头运行，支持 Native-only 检查、库摘要校验、dSYM UUID 对照和已验收的崩溃符号化。 | [macOS 核销表](docs/MACOS_SIGNOFF.md)、[正式十步回归与导出产物](logs/development/beta3-formal-f0c6096-all-ten-steps/manifest.json) |

### 保存带空位的队伍和资源列表

队伍、装备栏等需要固定槽位时，把可空标记放在元素类型上。例如 `@Export var squad: List<Node2D?> = listOf()` 和 `@Export var looks: List<LabelSettings?> = listOf()`。场景内引用的子节点需设置正确的 `owner`，才能随场景打包。读取空位时用安全调用，例如 `squad.getOrNull(index)?.name`。

Kotlin 的 `List<Node2D>` 收到含空位的数组会拒绝整次写入并保留旧值。从 C# 的 `Array<Node2D>` 迁移时，如果允许空位，请显式使用 `Node2D?`。[保存、重载与画面对照](logs/development/stable-4.8-slot-roundtrip/README.md)

**只实现一个还原回调时**，单独提供 `_property_get_revert` 不会让 Inspector 用它覆盖父场景值。单独用 `_property_can_revert` 声明无提示的 Int 可还原，点击会保存 0。若希望恢复父值，请省略两个钩子或让判断回调返回 false。[对照结果](logs/development/stable-4.8-inspector-single/README.md)

**工具脚本还原**。带 `@Tool` 的脚本未自定义还原时，点击 Inspector 还原图标会恢复父场景或实例来源的值。若要指定其他值，请配对实现 `_property_can_revert` 与 `_property_get_revert`。工具脚本的 setter 在编辑时就会执行，非法整数写入会保留原值。[场景和示例](logs/development/stable-4.8-inspector-tool/README.md)

**Inspector 整数警告**。编辑器可暂存超出 Kotlin 属性范围的整数。启用插件后，警告会列出属性、值及可写范围。请改成有效值或点属性旁的还原图标再保存。比如 `Int` 写入 `4294967296` 后直接保存，新实例会保留脚本默认值。范围取自最近编译的绑定，修改类型或枚举后请重新构建并重开编辑器。[双语保存和重载示例](logs/development/stable-4.8-inspector-revert/README.md)

启用 Kotlin 编辑器插件后，如果非空对象列表出现空位，Inspector 会标出第一个需要填写或删除的位置，例如 `strictLooks[1]` 表示第二格。编辑器仍允许暂存并保存。运行前请填满或删除空位，直到警告消失。修改元素的可空声明后需重新构建并重启编辑器，提示依据已加载的编译表。[界面与撤销示例](logs/development/stable-4.8-inspector-slot-warning/README.md)

### 用同一个方法连接和断开信号

需要用方法引用重新查找连接时，在主线程把脚本实例和未绑定方法一起传给 `Godot.methodCallable`。例如在脚本中为按钮和伤害事件提供回调。

```kotlin
import godot.scripting.Callable
import godot.scripting.Godot
import godot.scripting.GodotScript

class Player : GodotScript() {
    var hits = 0L
    fun onPressed() { hits++ }
    fun onDamage(amount: Long) { hits += amount }
    fun pressHandler(): Callable = Godot.methodCallable(this, Player::onPressed)
    fun damageHandler(): Callable = Godot.methodCallable(this, Player::onDamage)
}
```

当前支持无参或单个 `Long` 参数，返回 `Unit`。同一脚本实例的同一方法重复取回共享连接身份，可以用新取得的引用断开原连接。先断开再显式释放，释放会使所有共享引用失效。换脚本或销毁宿主后不要复用旧引用。需要独立闭包时仍用 `Godot.makeCallable` 或 `Godot.makeCallableArgs`。[实测范围](logs/development/stable-4.8-method-callback/README.md)

## 与 Godot C# 对比

对照使用同一 Godot 4.8-beta3 引擎提交的官方 .NET 编辑器。冻结版本 `f0c6096e5` 的十步无头验收全部通过，其中包括 **36 个共享探针**，Debug 和 Release 导出产物各运行 **64 个场景**。这些结果适用于该冻结版本。后续提交按专项记录。 [十步实跑证据](logs/development/beta3-formal-f0c6096-all-ten-steps/manifest.json) · [逐项能力矩阵](docs/CSHARP_PARITY_MATRIX.md)

| 工作流 | godot-kotlin | Godot C# | 迁移时需要核对 |
| --- | --- | --- | --- |
| 运行时与依赖 | Kotlin/Native 原生扩展，构建与编辑器分析使用 JDK 工具链，导出游戏无需 JVM。 | 官方 .NET 编辑器、.NET SDK、托管程序集和运行时。 | 使用 Kotlin/Native 支持的依赖。检查第三方库是否包含项目目标平台的 Native 产物。 |
| 核心玩法与类型化 API | 节点生命周期、场景互动、输入、物理、动画和资源文件等已有共享实测。类型绑定提供签名级覆盖清单。 | 官方 .NET Godot API 和托管脚本生命周期。 | 常见玩法可参照共享探针。高级渲染、XR 和虚方法按所用签名查 API 清单。 |
| 脚本声明与重载 | 支持脚本继承、类型化参数及已有的默认实参和变参协议。引擎跨语言按方法名和实参数量分派。 | C# 项目使用 Roslyn、Godot 源生成器及 `partial class`。 | C# 的 `partial class` 应拆为 Kotlin 脚本与辅助类。同参数数量的 Kotlin 重载可在 Kotlin 代码内解析，导出到引擎的重载形状受注册契约限制。 |
| Inspector、容器与属性 | 支持 `@Export`、`@Signal`、`@GlobalClass`，已覆盖的签名可以使用 Kotlin `List<T>` 和 `Map<K,V>`。非空容器元素拒绝空槽，枚举序号需有效。 | 对应属性为 `[Export]`、`[Signal]`、`[GlobalClass]`，类型化引擎容器使用 `Godot.Collections.Array<T>` 和 `Dictionary<TKey,TValue>`。 | 对照容器、枚举和资源引用的往返及失败语义。部分方法默认值、变参元数据和引用时机有已知差异。 |
| 源码分析与导航 | Godot 内置 CodeEdit 提供 PSI/K2 补全、跳转和声明预览。 | Godot 官方建议使用外部 .NET IDE 取得补全、导航和调试能力。 | Kotlin 的跨项目导航依赖 Gradle 模型、授权源码和库源码映射。复杂项目超限及实际窗口悬停见 TODO。 |
| 调试与性能分析 | Godot 远程断点、单步、Watch、脚本性能采样，以及开发签名副本的 LLDB 附着。 | 外部 .NET IDE 提供托管调试工作流。 | 核对所用 IDE、混合调用栈、断点位置和 Watch 对象类型。 |
| 对象所有权与线程 | 借用节点，显式管理已覆盖的 RefCounted 所有权。后台信号投递到主线程。 | 通过 .NET 托管包装器访问 Godot 对象，同样受引擎的线程与对象生命周期约束。 | 移植资源缓存、信号和异步代码时，核对引用交接、解绑及主线程边界。 |
| 编辑器扩展 | 支持已验收的工具脚本、菜单、Inspector、导入、资源转换、CPU 预览与导出扩展。 | 托管工具脚本和官方编辑器 API。 | 对照具体虚方法的注册、调用、注销和线程。如果工具依赖鼠标或显卡，用实际目标环境验证。 |
| 构建和代码更新 | Gradle 重新编译原生库，支持分阶段部署以及已验证的标签刷新和失败恢复。 | .NET SDK／MSBuild 构建托管程序集，使用官方 .NET 编辑器的重载流程。 | 评估运行中游戏换码和自动重建需求。分阶段部署的新库由后续进程加载。 |
| 版本控制 | 提供原生 VCS 集成、差异检查和带校验的 Git 工作流。 | 编辑器版本控制由项目选择的 Godot 插件提供，独立于 C#。 | 比较具体 Git 插件支持的协议、权限提示、冲突布局和恢复操作。 |
| 导出与发布 | 当前验收平台是 **macOS Apple Silicon**。Debug／Release 与 Kotlin Pack 已有产物实跑。Windows／Linux 和移动端记录属于历史验证。 | 官方 .NET 版支持 Windows、Linux 和 macOS，Android、iOS 为实验支持。当前 Godot 4 C# 不支持 Web 导出。 | 以目标平台的真实导出与运行结果做发布判断。macOS Developer ID、公证、私有远端 CI 和当前候选的统一验收状态见 TODO。 |

Godot 官方参考包括 [C#/.NET 平台支持](https://docs.godotengine.org/en/latest/tutorials/scripting/c_sharp/index.html)、[C# 编辑与调试](https://docs.godotengine.org/en/latest/tutorials/scripting/c_sharp/c_sharp_basics.html) 和 [编辑器版本控制](https://docs.godotengine.org/en/latest/tutorials/best_practices/version_control_systems.html)。

### 迁移前需要验证的工作流

| 如果项目依赖 | 当前适用范围 |
| --- | --- |
| 大型项目的高级补全或跳转 | 已验收的重载、接收者与库源码可导航。候选不完整时会拒绝。部分替换范围仍依赖 CodeEdit 提供引擎入口。 [源码待办](TODO.md#第一组--本地开发缺口) |
| 原生窗口与 GPU 输出 | CPU 无头探针覆盖部分菜单、Gizmo、预览和媒体回调。实际窗口悬停、拖拽、视频像素、GPU 读回、XR VRS 等工作流需要对应环境。 [环境待办](TODO.md#第二组--环境与引擎入口) |
| 热重载、自定义引擎入口或复杂 Git 恢复 | 已验证分阶段部署、部分引擎扩展及可证明的恢复布局。运行中替换原生库、缺公开入口的虚方法以及未覆盖的冲突与网络配置需逐项核对。 [能力矩阵](docs/CSHARP_PARITY_MATRIX.md) · [Git 恢复条件](docs/LINKED_PULL_RECOVERY.md) |
| 正式分发 | Apple Silicon 无头导出已有实跑。Developer ID 签名、公证、私有远端 CI 的产物追溯按发布待办验收。 [发布核销](docs/MACOS_SIGNOFF.md) · [发布待办](TODO.md#第三组--待执行的验收与发布) |

## 接入自己的工程

在 Kotlin 源目录写一个脚本，构建部署后将 `.kt` 挂到相应的 Godot 节点。仓库内置测试工程的作者源码位于 `binding/src/scripts/kotlin`，`test-project/scripts` 是构建部署后的副本。

```kotlin
package game

import godot.scripting.Node2D
import godot.scripting.Vector2

class Mover : Node2D() {
    override fun _ready() {
        setProcess(true)
    }

    override fun _process(delta: Double) {
        position = position + Vector2(100.0 * delta, 0.0)
    }
}
```

把 [扩展和编辑器插件模板](test-project/addons/godot-kotlin) 配置到自己的 Godot 项目中。自定义项目可以用绝对路径指定工程、源码和构建目录。

```sh
./binding/gradlew -p binding \
  -Pgodot.project=/path/to/game \
  -Pgodot.scripts=/path/to/game/kotlin \
  -Pgodot.buildDir=/path/to/game/kotlin-build \
  deployDebugMacos
```

Gradle 会将脚本部署到工程的 `scripts/`，并将库部署到 `addons/godot-kotlin/bin/`。可参考 [Kotlin Dodge 的工程设置](examples/kotlin-dodge/README.md) 配置 Kotlin Build 面板。要在 Godot 内编辑 Kotlin 文件，可以启用 `godot_kotlin/editor/use_builtin_editor`。编辑器宿主、源码目录授权和外部编辑器优先级见 [编译器工具设置](binding/compiler-tools/editor-completion/README.md)。

在 macOS 上启用 Kotlin 插件后，可在文件系统面板选中一个未注册的项目 `.kt` 文件，使用「项目 → 工具 → Edit Selected Kotlin Source」打开文本编辑器。支持不超过 2 MiB 的无 BOM UTF-8 文件，保留统一的 LF 或 CRLF。隐藏路径和符号链接不可用。保存前会比较磁盘原文，若有冲突请先复制修改再重新打开。全局保存遇到冲突时查看输出中的 `user://` 草稿路径。编辑不会把文件注册为可挂载脚本，也不会同步到 Gradle 上游，请勿直接修改会被部署覆盖的副本。此编辑器一次打开一个文件。启用内置 Kotlin 编辑器与编译器宿主后，脚本标签的 K2 补全和跳转会读取该窗口的当前草稿，关窗后恢复使用磁盘内容。草稿窗口支持 K2 补全。光标在标识符中间时，确认候选会替换整个目标词并保留后面的参数或模板边界，可一次撤销。只支持单光标且无选区。将光标放在符号内，点击「Go to Definition」可跳到本文件声明或只读预览跨文件源码。若其他未保存标签有无效调用，编译器可能无法提供候选。

### 调试时查询字符串

在断点处，若局部变量 `note` 为 `"local-note"`、`times` 为 4，终端输入 `p note?.rfind("n" + ("o" + "te"), times + 2)` 返回 6。首参拼接适用于 `find`、`rfind`、`findn`、`rfindn`、`begins_with`、`ends_with`、`contains`。只接受字符串字面量和已捕获的字符串值，混入数字会拒绝求值。字符串方法的整数参数须在 Int32 范围内。实参校验失败时不会读取接收者的 getter。[验收范围](logs/development/stable-4.8-watch-sums/README.md)

## 验证与发布

| 操作 | 仓库根目录命令 |
| --- | --- |
| 无头本地回归 | `python3 dev.py check --headless` |
| 源码分析与导航 | `python3 parity/editor_tooling.py --compiler` |
| Kotlin/Native 与运行时依赖检查 | `python3 dev.py verify-native-only` |
| Godot 断点与单步 | `python3 dev.py verify-debugger-break` |
| 脚本性能分析 | `python3 parity/script_profiler.py` |
| macOS Debug／Release 导出 | `python3 dev.py export-macos` ／ `python3 dev.py export-macos-release` |
| 固定输入的统一无头验收 | `python3 ci.py --headless --tools /path/to/archives` |

统一验收可追加 `--engine-source` 指定与工具锁一致的 Godot 源码，`--mono-archive` 纳入官方 .NET 对照，`--analysis-api-dir` 纳入固定的 Analysis API 探针。无头结果涵盖引擎回调与产物运行，窗口交互、GPU、签名及公证有各自的验收要求。专项与冻结提交的整轮结果均列在 [已验收能力](docs/COMPLETED_CAPABILITIES.md#官方-beta3-无头回归历史)。最新记录确认省略返回类型的表达式体局部函数导航、字符和无符号区间 Watch，以及 RenderSceneData 公开回调对照。 [最新三个专项](logs/development/beta3-p0-main-inferred-local-range-render-scene/manifest.json)

Kotlin Pack 独立应用使用 Apple Silicon 导出模板。官方引擎已验收导出全部资源。需要选择场景、资源或包含排除规则时，使用对应的 [beta3 资源筛选补丁](patches/godot-4.8-beta3/editor-export-preset-resource-selection.patch)。配置可运行预设后，可从 **Project → Tools → Run Kotlin Pack App (Headless)** 验证包内场景。 [独立应用实跑](logs/development/custom-standalone-app.json) · [筛选模式验收](logs/development/p5-229-standalone.json)

### 参考文档

- [SPEC](docs/SPEC.md) · 版本、架构、语言契约与验收规则。
- [已验收能力](docs/COMPLETED_CAPABILITIES.md) · 各能力的原始探针及行为边界。
- [C# 能力矩阵](docs/CSHARP_PARITY_MATRIX.md) · 逐项比较，包括部分覆盖和引擎入口限制。
- [macOS 核销表](docs/MACOS_SIGNOFF.md) · 当前支持平台的复验命令和证据。
- [TODO](TODO.md) · 剩余缺口、待复验环境和发布条件。
- [原开发预览附录](https://github.com/privchat/godot-kotlin/blob/aba8573203747497025573813f4cd9e953add478/README.md) · iOS、Android 等历史试验配置及早期探针说明。当前支持范围以本 README 和 SPEC 为准。
