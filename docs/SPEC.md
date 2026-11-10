# Godot Kotlin 集成规格

生效基线为 2026-11-09 的 macOS 开发预览。本文定义架构和验收规则。逐项状态、交付证据和计划分别维护在 [C# 对等矩阵](CSHARP_PARITY_MATRIX.md)、[已验收能力](COMPLETED_CAPABILITIES.md) 与 [TODO](../TODO.md)。

## 范围与版本

- 支持 **macOS Apple Silicon**。引擎和导出模板固定为官方 Godot **4.8-beta2**（`cafc17a19`），Kotlin/Native 固定为 **2.4.21**。官方归档由 [工具锁](../tools.lock.json) 记录并校验。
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

可写的直接 `List<Long?>`、`List<List<Long?>>`、`Map<String, Long?>` 和 `Map<Long, Long?>` 属性可用 `@Export(exactInt64Inspector = true)` 启用无损十进制编辑。直接可写的生成枚举或位标志可空列表也支持该选项。列表接受有符号 Int64 十进制值和 `null`，保留未知枚举值和位掩码。Godot 元数据仍仅用于存储。启用 Kotlin 编辑器插件时，列表输入逗号分隔的整数或 `null`，字典逐行输入键和值，例如 `"score": 9007199254740993` 或 `9007199254740993: null`。字符串键使用 JSON 引号，整数键和值使用十进制文本，可空值也可写作 `null`。二维列表逐行输入一个方括号包围的列表，例如 `[0, null]` 或 `[]`。每次最多编辑 256 项或 256 行，每行最多 256 个单元。二维列表输入最多 8192 字符。支持撤销、重做和保存。插件关闭时属性仅存储。

## Godot 内置 Kotlin 编辑器

内置编辑器采用 **Kotlin Compiler PSI + Kotlin Analysis API（K2）** 作为目标架构。分析工具在独立进程运行，通过 Godot 的 `ScriptLanguageExtension` 补全和符号跳转入口提供结果。游戏运行与导出不加载编辑器工具，导出包保持原生运行且无 JVM 依赖。

| 层 | 职责 |
| --- | --- |
| Godot 编辑器 | 保留已有快速补全。为精确补全、悬停和跳转传递光标、当前源码和可识别的未保存标签页。应用结果前重新核对请求及缓冲区。关闭编辑器或重载语言时取消请求。 |
| 项目模型 | 从 Gradle 发布的可信清单读取当前 Native 目标的源码集、生成绑定、KLIB 与源码附件。未保存缓冲区优先于磁盘。保留授权根、规范路径、文件与字节预算、截止时间和附件摘要检查。 |
| Kotlin PSI | 提供官方语法树，定位光标处表达式、声明、注释、字符串及精确源码范围。保留实际使用位置及 UTF-16 坐标。 |
| Kotlin Analysis API / K2 | 在目标模块与依赖中解析作用域、类型、实际重载和声明。跳转时保持 KLIB 与源码附件的唯一配对，并核对声明范围。缺少证据、有歧义或过期时拒绝跳转。 |

目前交付的独立分析器使用固定版本的 Native K2 编译器和现有查询协议。先在同一版本的 Analysis API Standalone 中核对 `macosArm64` 模块、实际 KLIB 和未保存缓冲区。迁移按功能逐项进行。某项只有在真实无头 CodeEdit 对照中通过类型、补全、准确跳转、拒绝分支、取消和时间预算后，才切到新后端。旧后端继续处理其已验收的功能。单独验证 Analysis API 无法提供的 Native 二进制源码坐标能力。项目的作用域和类型判断以 Kotlin 工具链结果为准。可选 Analysis API 已在有界 CodeEdit 会话验证局部无参调用，以及显式导入、最多两个 Int 或无插值 String 字面量或由这类字面量直接初始化的同缓冲区局部 val 的顶层调用。显式导入可用唯一别名访问跨文件顶层声明。使用点保留别名，目标坐标指向原声明。可见导入名称发生碰撞时由 FIR 处理。带实参的跳转须由 K2 解析唯一调用、确认位置或命名实参与不同形参的映射并核对具体类型。其余调用继续由 FIR 处理。 大型项目可显式启用扩展索引，依赖遍历最多 128 层，文件数、字节数和查询时限继续独立限制。

Detekt `2.0.0-alpha.6` 用于可选代码质量检查。ktlint 用于可选格式化。两者独立于编辑器语义协议。参考 [Kotlin Analysis API](https://analysis-api.kotlinlang.org/) 和 [现有编辑器工具](../binding/compiler-tools/editor-completion/README.md)。

## 依赖与许可证

引擎接入以官方 Godot 的 MIT 头文件和 API 描述为基础。引入外部代码或依赖时记录来源、版本和许可证，发布时保留适用的许可与归属声明。引擎补丁同样纳入该检查。

## 已确认的行为边界

- 重载分派和引擎按名查询的元数据分别验收。按名查询当前只返回一个签名。
- 非空对象容器拒绝空槽。允许空槽的接口需声明可空元素。所有权回滚和清理仍按整个调用或写入验证。
- 编辑器重载与运行中游戏状态迁移分别验收。运行中的游戏进程由引擎拒绝重载。
- 原生 Git 历史面板以首父差异为基准。Git 在 50% 相似度和 `-l256` 的检测设置下识别的重命名保留源路径和目标路径，面板显示目标路径及改动行。
- 无头编辑器验收覆盖真实编辑器对象与调用路径。系统窗口、输入权限、GPU 和远端 CI 按各自环境留证。验收期间保持无头，除非另有授权与独立测试环境。

## 验收与发布

1. 从干净副本运行 `python3 ci.py --headless --tools <归档目录>`。核对工具安装、Native 构建、JVM 门禁、无头回归、Debug 导出、Release 导出和示例运行。
2. 对新增能力使用真实引擎入口和对应验收场景。记录退出码、成功标记、预期错误、拒绝后的状态和必要的清理计数。API 生成变更补跑 `python3 dev.py verify-generator` 与 `python3 dev.py verify-coverage`。
3. 核对两种导出产物各自的模板和库、PCK 内容与产物内用例。发布归档另外运行 `python3 release.py verify --headless --tools <归档目录>`。窗口、设备和远端工作流分别记录运行环境与结果。
4. 证据绑定功能提交、工具基线、运行方式和原始日志。逐条按 [C# 对等矩阵](CSHARP_PARITY_MATRIX.md) 的行为判据核销，并在 [macOS 核销表](MACOS_SIGNOFF.md) 中查对应证明。部分能力通过时记录已测范围，把剩余工作留在 TODO。

使用命令和当前示例见 [README](../README.md)。早期设计决策见 [语言集成 V2 历史稿](GODOT_KOTLIN_INTEGRATED_LANGUAGE_SPEC_V2.md) 和 [Fork 构建 V1 历史稿](GODOT_KOTLIN_NATIVE_FORK_BUILD_SPEC_V1.md)。
