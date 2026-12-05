# Godot Kotlin

用 **Kotlin** 在 Godot 中编写游戏逻辑、场景脚本和编辑器工具。项目以 Kotlin/Native 和 GDExtension 将绑定与游戏脚本编译为原生库。游戏运行和导出产物无需 JVM，构建机使用 JDK 和 Gradle。

**当前为集成预览，支持 macOS Apple Silicon。** 构建与验收基线为官方 **Godot 4.8-beta3**（引擎提交 `c51ff06e8`），由 [工具锁](tools.lock.json) 固定。可以在这一配置下开发、测试及无头导出游戏。与 Godot C# 的对标以已验证的用户工作流为准，剩余范围见 [C# 能力矩阵](docs/CSHARP_PARITY_MATRIX.md) 和 [TODO](TODO.md)。

- [快速开始](#快速开始)
- [按模块查看能力](#按模块查看能力)
- [与 Godot C# 对比](#与-godot-c-对比)
- [接入自己的工程](#接入自己的工程)
- [验证与发布](#验证与发布)

## 快速开始

准备 Apple Silicon Mac、Xcode 工具链、Python 3 和 JDK 17+。把 [工具锁](tools.lock.json) 指定的官方编辑器和导出模板归档放进同一目录，再在仓库根目录执行以下命令。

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

以下目录覆盖游戏开发、编辑器工具和交付。表内列的是当前可用的工作流。涉及特殊签名、具体回调或线程时，可以顺着证据查看可用范围、拒绝条件和复现命令。

- [脚本、类型绑定与运行时](#脚本类型绑定与运行时)
- [游戏玩法、呈现与数据](#游戏玩法呈现与数据)
- [Godot 编辑器与扩展](#godot-编辑器与扩展)
- [Kotlin 源码工具与调试](#kotlin-源码工具与调试)
- [Git、构建与交付](#git构建与交付)

### 脚本、类型绑定与运行时

| 模块 | 开发者可以做什么 | 参考 |
| --- | --- | --- |
| 脚本注册与场景生命周期 | 给 Node、Resource 和工具对象挂载 `.kt`，用资源路径加载脚本和实例化场景。覆盖进出场景树、`_ready`、逐帧与逐物理帧回调，以及已绑定的通知、输入和绘制虚方法。 | [脚本 ABI](docs/M2_SCRIPT_LANGUAGE_ABI.md)、[虚方法调用点](docs/API_SURFACE.md#已复核的虚方法调用点) |
| 脚本声明与互调 | 继承 Godot 类型或 Kotlin 脚本类，声明 `@GlobalClass`、`@Icon`、`@Tool`、`@Export`、`@Signal`、`@Rpc`。支持已覆盖的默认参数、变参和参数数量区间互不重叠的引擎侧重载。GDScript 可通过引擎调用已注册成员。 | [源码与生成](docs/CSHARP_PARITY_MATRIX.md#2-kotlin-源码与生成) |
| 类型化引擎 API | 生成类型化类、方法、属性和枚举，另有手写绑定。可以调用节点、资源、单例和服务器，并使用 `Vector*`、变换、`Color`、`StringName`、`NodePath`、RID 和位标志。当前生成清单为 **1,058 类、15,700 个方法、4,264 个属性**，清单另列跳过项和原因。 | [API 清单](docs/API_SURFACE.md) |
| Variant、容器与事件 | 在已支持签名中交换可空值、打包数组、Kotlin `List`／`Map`、类型化 Array／Dictionary 及其已覆盖的嵌套形状。用 `Callable` 和信号连接、发射与断开回调。 | [容器、枚举与信号](docs/CSHARP_PARITY_MATRIX.md#1-类型化-godot-api自动生成) |
| 所有权、线程与错误边界 | 通过借用句柄访问节点，通过拥有句柄管理 RefCounted 资源。对应入口覆盖脚本替换、旧句柄失效、回调异常、容器交接、资源释放和后台信号的主线程投递。引擎 API 仍遵循 Godot 的线程约束。标准精度基线及不兼容双精度 ABI 的启动拒绝均有记录。 | [安全与生命周期](docs/CSHARP_PARITY_MATRIX.md#6-安全与生命周期)、[精度探针](logs/development/abi-precision.json) |

### 游戏玩法、呈现与数据

| 模块 | 开发者可以做什么 | 参考 |
| --- | --- | --- |
| 场景、输入与 UI | 搭建节点树和 HUD，实例化与切换场景，读取输入动作并处理快捷键和事件。使用 Controls、布局容器、按钮、列表、菜单、文本和主题。OptionButton 与 PopupMenu 可设置、读回和清理已验收的类型化元数据。 | [Kotlin Dodge 示例](examples/kotlin-dodge/README.md)、[菜单元数据验收](logs/development/beta3-p0-main-regression-gate-coverage/manifest.json) |
| 2D／3D 物理与导航 | 使用碰撞信号和射线、点、形状查询，读取路径和导航地图，使用 AStar、TileMapLayer 和 GridMap 的已绑定入口。导航探针会等待异步地图发布再读取几何或路径。 | [API 清单](docs/API_SURFACE.md)、[导航地图验收](logs/development/beta3-p0-main-nav-map-synchronization/manifest.json) |
| 渲染、网格与着色器 | 管理相机、灯光、纹理、材质、网格和绘制辅助对象。使用已覆盖的网格索引、材质槽、VisualShader 和自定义绘制回调。GPU 像素读回、XR VRS 和部分 MultiMesh 设备结果仍待独立验收。 | [API 清单](docs/API_SURFACE.md)、[GPU 待办](TODO.md#第二组--环境与引擎入口) |
| 动画、骨骼与媒体 | 驱动 AnimationPlayer、AnimationTree、混合和状态机。已覆盖 VALUE／METHOD 关键帧、部分骨骼修改器及动画资源的保存重载。可播放音效、操作音频流和使用已验收的视频扩展回调。真实视频像素另有设备验收要求。 | [已验收能力](docs/COMPLETED_CAPABILITIES.md)、[复合关键帧对照](logs/development/beta3-p0-main-cleanup-exits-builder-watch-animation-values-git-utf8/manifest.json) |
| 资源、文件与存档 | 通过 ResourceLoader／ResourceSaver 读写场景和资源，查询后台加载进度，通过 FileAccess／DirAccess 访问 `res://` 和 `user://`，保存和读取已覆盖的类型化 Variant。 | [API 清单](docs/API_SURFACE.md)、[文件与资源对照](docs/CSHARP_PARITY_MATRIX.md#1-类型化-godot-api自动生成) |
| 联机与本地化 | 使用已验收的多人联机数据包、RPC 和传输模式，读写已覆盖的翻译资源、消息键和本地化模板。 | [API 清单](docs/API_SURFACE.md)、[本地化模板与资源转换](docs/COMPLETED_CAPABILITIES.md#官方-beta3-的本地化模板与资源转换对照) |

### Godot 编辑器与扩展

| 模块 | 开发者可以做什么 | 参考 |
| --- | --- | --- |
| Inspector 与场景编辑 | 编辑导出的标量、枚举、位标志、节点、资源引用和已覆盖的容器。使用资源选择器、类型化剪贴板、属性回退、撤销／重做及场景保存重载。 | [编辑器集成](docs/CSHARP_PARITY_MATRIX.md#3-编辑器集成)、[集成契约](docs/SPEC.md#集成架构与契约) |
| 插件、菜单与编辑器脚本 | 编写 `@Tool` 脚本和插件，扩展菜单、命令面板、Inspector、场景树和主屏幕。使用已验证的 Filesystem 右键菜单、EditorScript、语法高亮器与 Gizmo 工厂。真实 Gizmo 拖拽仍待窗口复验。 | [编辑器集成](docs/CSHARP_PARITY_MATRIX.md#3-编辑器集成)、[虚方法调用点](docs/API_SURFACE.md#已复核的虚方法调用点) |
| 导入、转换与预览 | 注册已覆盖的资源导入、Inspector 资源转换、场景后处理及 glTF 导入／导出回调。CPU 资源预览覆盖工作线程调度、脚本换代和注销清理。GPU 交付另行验收。 | [资源预览](docs/KOTLIN_RESOURCE_PREVIEW.md)、[已验收能力](docs/COMPLETED_CAPABILITIES.md) |
| 导出适配 | 扩展导出选项和已覆盖的回调。Kotlin Pack 可生成数据包或独立应用。官方引擎可导出全部资源，独立应用的场景／资源筛选使用对应 beta3 引擎补丁。 | [独立应用实跑](logs/development/custom-standalone-app.json)、[筛选模式验收](logs/development/p5-229-standalone.json) |

### Kotlin 源码工具与调试

| 模块 | 开发者可以做什么 | 参考 |
| --- | --- | --- |
| 源码项目模型 | 在 Godot CodeEdit 中分析项目脚本、已授权的 Gradle 源集、打开的未保存缓冲区和匹配的 Native KLIB 源码。Kotlin PSI 提供源码结构，K2 提供语义。Native K2/FIR 是默认路径，独立 Analysis API 路径另有专项验收。 | [编辑器架构](docs/SPEC.md#godot-内置-kotlin-编辑器)、[编译器工具配置](binding/compiler-tools/editor-completion/README.md) |
| 补全、导航与声明预览 | 使用类型推断、成员和扩展补全、命名实参、定义跳转和声明提示。实参重载导航覆盖已验证的接收者、别名及构造调用。超预算时，跳转要求影响解析的候选和类型依赖完整。缺失、歧义、不可见或过期的目标会被拒绝。 | [P1–P4 验收](docs/COMPLETED_CAPABILITIES.md#kotlin-源码分析和导航的-p1p4-验收)、[接收者与拒绝](logs/development/beta3-p0-main-receiver-contracts/manifest.json) |
| 断点、单步和 Watch | 在真实 Godot 远程调试会话使用作者源码映射、断点和条件断点，检查调用栈、局部值及已支持的 Watch 快照。覆盖已验收的续行表达式、分支、循环与回调。 | [调试验收](docs/CSHARP_PARITY_MATRIX.md#5-调试)、[Watch 回归](logs/development/beta3-p0-main-regression-gate-coverage/manifest.json) |
| 性能分析与外部附着 | 使用脚本性能采样和已验收的自定义性能分析器。macOS 开发签名副本支持 LLDB 和已复验的 LLDB DAP 附着。实际 VS Code CodeLLDB 窗口及部分混合调试流程仍待复验。 | [性能分析相关验收](docs/COMPLETED_CAPABILITIES.md#官方-beta3-自定义性能分析器)、[IDE 附着证据](logs/development/beta3-ide-attach/README.md) |

### Git、构建与交付

| 模块 | 开发者可以做什么 | 参考 |
| --- | --- | --- |
| Git 面板与缓冲区差异 | 检查工作树、历史、索引、逐行差异和未保存文本。通过原生 VCS 面板执行已覆盖的暂存与撤销暂存。已验证跨读取块的 UTF-8 及经授权的未跟踪文件预览。 | [Git 工作流](logs/development/vcs-workflow.md)、[面板验收](logs/development/beta3-p0-main-regression-gate-coverage/manifest.json) |
| Git 远端、工作树与冲突 | 执行经授权的 Fetch／Pull，处理已覆盖的分叉、重命名和目录冲突，管理关联工作树与子模块。部分操作会核对引用、索引和路径，并在可证明的状态下恢复中断事务。 | [Git 工作流](logs/development/vcs-workflow.md)、[恢复条件](docs/LINKED_PULL_RECOVERY.md) |
| 构建、部署与编辑循环 | 用固定输入生成脚本绑定并通过 Gradle 构建。在编辑器触发重建，分阶段部署下一次启动用的原生库。已有构建失败回滚与受影响标签刷新证据。 | [构建与开发循环](docs/CSHARP_PARITY_MATRIX.md#4-构建与开发循环) |
| 原生产物、导出与实跑 | macOS Apple Silicon 支持 Debug／Release、无 Kotlin 源码 PCK 和独立应用。产物可以无头运行，支持 Native-only 检查、库摘要校验、dSYM UUID 对照和已验收的崩溃符号化。 | [macOS 核销表](docs/MACOS_SIGNOFF.md)、[正式十步回归](logs/development/beta3-formal-dc8-all-ten-steps/manifest.json)、[导出及示例实跑](logs/development/beta3-formal-dc8-exports-demo/manifest.json) |

## 与 Godot C# 对比

C# 对照使用同一 Godot 4.8-beta3 提交的官方 .NET 编辑器。已记录的 27 个共享探针包含 **272 条相同的行为输出**，也记录了两端各 31 条独有输出。这个数字描述该批探针的结果。完整签名、场景覆盖和未验证范围见 [C# 对照证据](docs/COMPLETED_CAPABILITIES.md#c-共享驱动扩面记录) 和 [逐项能力矩阵](docs/CSHARP_PARITY_MATRIX.md)。

| 工作流 | godot-kotlin | Godot C# | 迁移时需要核对 |
| --- | --- | --- | --- |
| 运行时与依赖 | Kotlin/Native 原生扩展，构建与编辑器分析使用 JDK 工具链，导出游戏无需 JVM。 | 官方 .NET 编辑器、.NET SDK、托管程序集和运行时。 | 使用 Kotlin/Native 支持的依赖。检查第三方库是否包含项目目标平台的 Native 产物。 |
| 核心玩法与类型化 API | 节点生命周期、场景互动、输入、物理、动画和资源文件等已有共享实测。类型绑定提供签名级覆盖清单。 | 官方 .NET Godot API 和托管脚本生命周期。 | 常见玩法可参照共享探针。高级渲染、XR 和虚方法按所用签名查 API 清单。 |
| 脚本声明与重载 | 支持脚本继承、类型化参数及已有的默认实参和变参协议。引擎跨语言按方法名和实参数量分派。 | C# 项目使用 Roslyn、Godot 源生成器及 `partial class`。 | C# 的 `partial class` 应拆为 Kotlin 脚本与辅助类。同参数数量的 Kotlin 重载可在 Kotlin 代码内解析，导出到引擎的重载形状受注册契约限制。 |
| Inspector、容器与属性 | 支持 `@Export`、`@Signal`、`@GlobalClass`，已覆盖的签名可以使用 Kotlin `List<T>` 和 `Map<K,V>`。非空容器元素拒绝空槽，枚举序号需有效。 | 对应属性为 `[Export]`、`[Signal]`、`[GlobalClass]`，类型化引擎容器使用 `Godot.Collections.Array<T>` 和 `Dictionary<TKey,TValue>`。 | 对照容器、枚举和资源引用的往返及失败语义。部分方法默认值、变参元数据和引用时机有已知差异。 |
| 源码分析与导航 | Godot 内置 CodeEdit 提供 PSI/K2 补全、跳转和声明预览。 | Godot 官方建议使用外部 .NET IDE 取得补全、导航和调试能力。 | Kotlin 的跨项目导航依赖 Gradle 模型、授权源码和库源码映射。复杂项目超限及实际窗口悬停见 TODO。 |
| 调试与性能分析 | Godot 远程断点、单步、Watch、脚本性能采样，以及开发签名副本的 LLDB 附着。 | 外部 .NET IDE 提供托管调试工作流。 | 核对所用 IDE、混合调用栈、断点位置和 Watch 对象类型。 |
| 编辑器扩展 | 支持已验收的工具脚本、菜单、Inspector、导入、资源转换、CPU 预览与导出扩展。 | 托管工具脚本和官方编辑器 API。 | 对照具体虚方法的注册、调用、注销和线程。如果工具依赖鼠标或显卡，用实际目标环境验证。 |
| 构建和代码更新 | Gradle 重新编译原生库，支持分阶段部署以及已验证的标签刷新和失败恢复。 | .NET SDK／MSBuild 构建托管程序集，使用官方 .NET 编辑器的重载流程。 | 评估运行中游戏换码和自动重建需求。分阶段部署的新库由后续进程加载。 |
| 版本控制 | 提供原生 VCS 集成、差异检查和带校验的 Git 工作流。 | 编辑器版本控制由项目选择的 Godot 插件提供，独立于 C#。 | 比较具体 Git 插件支持的协议、权限提示、冲突布局和恢复操作。 |
| 导出与发布 | 当前验收平台是 **macOS Apple Silicon**。Debug／Release 与 Kotlin Pack 已有产物实跑。Windows／Linux 和移动端记录属于历史验证。 | 官方 .NET 版支持 Windows、Linux 和 macOS，Android、iOS 为实验支持。当前 Godot 4 C# 不支持 Web 导出。 | 以目标平台的真实导出与运行结果做发布判断。macOS Developer ID、公证、私有远端 CI 和当前候选的统一验收状态见 TODO。 |

Godot 官方参考包括 [C#/.NET 平台支持](https://docs.godotengine.org/en/latest/tutorials/scripting/c_sharp/index.html)、[C# 编辑与调试](https://docs.godotengine.org/en/latest/tutorials/scripting/c_sharp/c_sharp_basics.html) 和 [编辑器版本控制](https://docs.godotengine.org/en/latest/tutorials/best_practices/version_control_systems.html)。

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

统一验收可追加 `--engine-source` 指定与工具锁一致的 Godot 源码，`--mono-archive` 纳入官方 .NET 对照，`--analysis-api-dir` 纳入固定的 Analysis API 探针。无头结果涵盖引擎回调与产物运行，窗口交互、GPU、签名及公证有各自的验收要求。已完成的专项和冻结提交的整轮结果均列在 [已验收能力](docs/COMPLETED_CAPABILITIES.md#官方-beta3-无头回归历史)。

Kotlin Pack 独立应用使用 Apple Silicon 导出模板。官方引擎已验收导出全部资源。需要选择场景、资源或包含排除规则时，使用对应的 [beta3 资源筛选补丁](patches/godot-4.8-beta3/editor-export-preset-resource-selection.patch)。配置可运行预设后，可从 **Project → Tools → Run Kotlin Pack App (Headless)** 验证包内场景。 [独立应用实跑](logs/development/custom-standalone-app.json) · [筛选模式验收](logs/development/p5-229-standalone.json)

### 参考文档

- [SPEC](docs/SPEC.md) · 版本、架构、语言契约与验收规则。
- [已验收能力](docs/COMPLETED_CAPABILITIES.md) · 各能力的原始探针及行为边界。
- [C# 能力矩阵](docs/CSHARP_PARITY_MATRIX.md) · 逐项比较，包括部分覆盖和引擎入口限制。
- [macOS 核销表](docs/MACOS_SIGNOFF.md) · 当前支持平台的复验命令和证据。
- [TODO](TODO.md) · 剩余缺口、待复验环境和发布条件。
- [原开发预览附录](https://github.com/privchat/godot-kotlin/blob/aba8573203747497025573813f4cd9e953add478/README.md) · iOS、Android 等历史试验配置及早期探针说明。当前支持范围以本 README 和 SPEC 为准。
