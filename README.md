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

下表覆盖当前能力模块。每行列出已验收的代表性入口，具体签名、调用边界和失败行为见对应文档。

| 模块 | 开发者现在可以做什么 | 能力详情 |
| --- | --- | --- |
| **原生脚本与生命周期** | 在场景节点、资源和工具对象上挂载 `.kt`。使用 `_ready`、`_process`、`_physics_process` 和已绑定的虚方法。按资源路径加载脚本和实例化场景。 | [脚本 ABI](docs/M2_SCRIPT_LANGUAGE_ABI.md) |
| **Kotlin 语言与脚本声明** | 使用脚本继承、全局类、导出属性、信号、RPC、默认参数、变参和已支持的重载形状。从 Kotlin 与 GDScript 调用已注册脚本方法。公开签名和导出默认值须满足生成器规则。 | [源码与生成](docs/CSHARP_PARITY_MATRIX.md#2-kotlin-源码与生成) |
| **Godot API 与数据交换** | 调用类型化节点、资源、单例和服务器。传递数学值、`StringName`、`NodePath`、RID、枚举、位标志、打包数组、类型化列表与字典。通过 `Callable`、信号与其他脚本交互。现有生成清单包含 1,058 类、15,700 个方法和 4,264 个属性。 | [API 清单及缺口](docs/API_SURFACE.md) |
| **场景、输入与 UI** | 管理节点树、切换和实例化场景。读取输入动作，处理 2D／3D 输入回调。使用 Controls、布局容器、按钮、列表、图表节点及快捷键。已验收 OptionButton／PopupMenu 类型化元数据写入、选中值读取与清理。 | [示例游戏](examples/kotlin-dodge/README.md)、[API 清单](docs/API_SURFACE.md) |
| **2D／3D 玩法与渲染** | 使用变换、相机、灯光、碰撞信号、射线／点／形状查询、导航路径、AStar、TileMapLayer、GridMap、网格、材质、纹理和已验证的着色器入口。 | [引擎 API 覆盖](docs/CSHARP_PARITY_MATRIX.md#1-类型化-godot-api自动生成)、[逐项验收](docs/COMPLETED_CAPABILITIES.md) |
| **动画与音视频** | 驱动 AnimationPlayer、AnimationTree、状态机和混合参数。写入已覆盖的 VALUE 与 METHOD 关键帧。播放音效、操作已绑定的音频流并管理资源。调用已验收的视频扩展入口。真实视频像素和 GPU 读回另见待验项。 | [API 清单](docs/API_SURFACE.md)、[GPU 与视频待办](TODO.md#第二组--环境与引擎入口) |
| **资源、文件和通信** | 用 `ResourceLoader`／`ResourceSaver` 加载保存场景与资源。用 `FileAccess`／`DirAccess` 处理 `res://`、`user://` 和已覆盖的类型化 Variant。使用已验收的可线程化加载、多人联机数据包、信号和 RPC 通路。 | [已验收能力](docs/COMPLETED_CAPABILITIES.md)、[API 清单](docs/API_SURFACE.md) |
| **Inspector 与场景编辑** | 编辑标量、节点及资源引用、枚举、位标志和已支持的容器。保存并重新打开场景，使用属性回退及撤销／重做。在已覆盖的属性上使用自定义编辑器、资源选择和类型化剪贴板。 | [编辑器集成](docs/CSHARP_PARITY_MATRIX.md#3-编辑器集成)、[导出属性契约](docs/SPEC.md#集成架构与契约) |
| **编辑器插件、导入与导出扩展** | 编写工具脚本和插件，通过已验证入口扩展菜单、主屏幕、场景树、Inspector、导入器、场景后处理、glTF 和导出选项。注册受支持的 Gizmo 工厂、语法高亮器及 CPU 资源预览。每种入口的回调、线程和注销范围见验收清单。 | [虚方法调用点](docs/API_SURFACE.md#已复核的虚方法调用点)、[资源预览](docs/KOTLIN_RESOURCE_PREVIEW.md) |
| **Kotlin 源码分析与导航** | 在编辑器使用补全、跳转和声明提示。分析已授权的 Gradle 源集、未保存标签页和匹配到的 Native KLIB 源码。核对实参重载、作用域和源码坐标。候选不完整、有歧义或结果已过期时，导航会拒绝跳转。 | [内部编辑器架构](docs/SPEC.md#godot-内置-kotlin-编辑器)、[编译器工具配置](binding/compiler-tools/editor-completion/README.md) |
| **断点、Watch 与性能分析** | 使用 Godot 调试流程检查作者源码位置、调用栈、局部变量和 Watch。在已覆盖的语句及续行单步。观察标准集合、整数区间和资源句柄快照。进行脚本性能采样。可用开发签名副本做 LLDB 和已验证的 DAP 附着。 | [调试验收](docs/CSHARP_PARITY_MATRIX.md#5-调试)、[IDE 附着证据](logs/development/beta3-ide-attach/README.md) |
| **Git 与项目工具** | 在原生编辑器检查工作树、历史、暂存与未保存缓冲区差异。执行经授权的 Fetch、Pull、冲突选择、关联工作树刷新和已覆盖的子模块操作。某些事务需要校验索引、引用和目标路径。 | [Git 工作流](logs/development/vcs-workflow.md)、[恢复条件](docs/LINKED_PULL_RECOVERY.md) |
| **所有权与可靠性** | 用借用句柄访问节点，用拥有句柄管理 RefCounted 资源。在已覆盖的容器、信号、回调及资源交接中验证释放、过期引用拒绝、异常处理和线程切换。原生库、部署脚本和 dSYM 可用摘要与 UUID 核对来源。 | [安全与生命周期](docs/CSHARP_PARITY_MATRIX.md#6-安全与生命周期)、[ABI 说明](docs/M2_SCRIPT_LANGUAGE_ABI.md) |
| **构建、部署和发布** | 用 Gradle 构建、从编辑器触发构建、分阶段替换下一次启动要用的库。在 macOS Apple Silicon 输出 Debug／Release、无源码 PCK 和独立应用。Kotlin Pack 提供数据包和独立应用导出，并可从工具菜单无头试跑。 | [构建与开发循环](docs/CSHARP_PARITY_MATRIX.md#4-构建与开发循环)、[Kotlin Pack 实跑](logs/development/custom-standalone-app.json) |

## 与 Godot C# 对比

对照基线为同一 Godot 提交的官方 .NET 编辑器。**共享实测**指两端在同一场景或同一引擎入口核对过具体行为。**有界支持**指 Kotlin 已有可用入口，覆盖范围以探针为准。这张表面向开发选择，签名级差异、首次通过的提交及原始日志见 [逐项能力矩阵](docs/CSHARP_PARITY_MATRIX.md)、[已验收能力](docs/COMPLETED_CAPABILITIES.md) 和 [待办清单](TODO.md)。

| 开发工作流 | godot-kotlin | Godot C# | 对项目决策的影响 |
| --- | --- | --- | --- |
| **运行时与依赖** | Kotlin/Native 原生 GDExtension。编辑器分析在独立工具进程内运行。 | 官方 .NET 版编辑器、.NET SDK 和托管程序集。 | 使用各自支持的运行时和第三方库。Kotlin 的 JVM 专用依赖无法直接用于游戏产物。 |
| **核心游戏脚本** | **共享实测。** 已对照节点生命周期、场景交互、输入、2D／3D 物理、动画及资源文件读写。 | 官方托管脚本和同一引擎工作流。 | 可用 Kotlin 开发这些核心玩法。迁移既有项目时仍需按使用的签名核对。 |
| **类型化 API、回调与容器** | **部分共享实测。** 生成常用类及成员，另有手写绑定。复杂 Variant、特殊指针和部分虚方法有独立边界。 | 官方托管 API，由 Godot 的 .NET 绑定和生成器提供。 | 依赖特殊渲染、XR、回调和复合容器前先查 [API 清单](docs/API_SURFACE.md) 的对应入口。 |
| **Inspector、导出属性和信号** | **部分共享实测。** `@Export`、`@Signal`、`@GlobalClass` 及支持的属性类型。容器的可空性、资源所有权和错误拒绝按声明生效。 | `[Export]`、`[Signal]`、`[GlobalClass]` 及 .NET 绑定的 Variant 类型规则。 | 复杂 Inspector 属性逐项查证。以非空容器为例，Kotlin 会拒绝无法赋给非空元素的空槽。 |
| **源码分析与补全** | **有界支持。** 内置 CodeEdit 可通过 Kotlin PSI 与 K2 查询类型、补全和定位声明。默认使用 Native K2/FIR，独立 Analysis API 路径已有专项验收。 | Godot 官方文档建议用外部 .NET IDE 获得补全、导航和调试。 | Kotlin 项目使用 Gradle 项目模型和 Kotlin 工具链。实际窗口悬停与复杂项目边界另见 TODO。 |
| **调试与性能分析** | **有界支持。** Godot 终端和远程断点、单步、Watch、性能采样及开发签名 LLDB 附着。复杂续行与 IDE 窗口仍有待验路径。 | 官方 .NET 外部 IDE 调试工作流。 | 若团队依赖特定 IDE、混合栈显示或某类内联位置，先按实际调试场景复验。 |
| **编辑器扩展** | **部分共享实测。** 菜单、Inspector、导入后处理、导出、资源预览及部分编辑器虚方法。 | 托管工具脚本与官方编辑器 API，部分交互同样依赖底层引擎入口。 | 两端共有的入口也有无头、GUI、GPU 和线程边界。真实拖拽和设备像素结果单独验收。 |
| **构建和代码更新** | **有界支持。** 生成脚本表后重新编译原生库，可分阶段部署。已验收若干编辑器状态迁移和受影响标签刷新。 | .NET SDK／MSBuild 构建程序集，使用官方 .NET 编辑器的重载工作流。 | 运行中游戏换码及按脚本粒度自动重建和重载，需以具体环境证据为准。 |
| **版本控制** | 提供 Kotlin 项目集成的 Git 适配器、差异面板和经授权的项目工具。 | Godot 的编辑器 VCS 由插件提供，独立于 C# 脚本支持。 | Git 的适用协议、冲突布局及恢复条件应按插件核对。 |
| **导出平台与发布** | **macOS Apple Silicon 已验收。** Debug／Release 和 Kotlin Pack 可本地无头导出与运行。其他平台仅保留历史验证。 | 官方 .NET 版覆盖桌面和文档列出的移动平台，移动状态与限制以官方文档为准。 | 若项目要在其他平台交付，先确定对应工具链与目标验收。macOS Developer ID 签名、公证和私有 Actions 产物仍待核验。 |

官方工作流说明见 [Godot C#/.NET](https://docs.godotengine.org/en/latest/tutorials/scripting/c_sharp/index.html)、[C# 编辑与调试](https://docs.godotengine.org/en/latest/tutorials/scripting/c_sharp/c_sharp_basics.html) 和 [编辑器版本控制](https://docs.godotengine.org/en/latest/tutorials/best_practices/version_control_systems.html)。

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
