# Godot 4.8-stable macOS 对标验收

普通版和 .NET 版使用 Godot 官方 4.8-stable，源码标签解析为 `6b1d9928daae3867beddb1110a99468b4b09cf34`。普通版编辑器、macOS ARM64 .NET 编辑器和官方导出模板归档均通过发布页所列的大小及 SHA-256 检查。两套编辑器通过 macOS 代码签名校验和无头版本检查。C# 对照工程使用 Godot .NET SDK 4.8.0，由编辑器自带的 NuGet 包完成构建，退出 0。

API JSON 由已核验的普通版编辑器无头导出。Cinterop 头从同一源码标签的接口 JSON 生成，保留当前运行时使用的 placeholder 和 Variant 内部接口声明。该版内建类型布局与 beta3 相同。正式版虚方法清单共 1,115 行，新增模块路径 `TextServerExtension._font_validate`，可从产品调用的独有名称仍为 495。

| 专项 | 实跑结果 |
|---|---|
| 构建 | Debug 和 Release Kotlin/Native 原生绑定均构建并部署，摘要及 UUID 见清单 |
| 导出验证 | 自定义 Kotlin Pack Debug 和 Release 独立应用均从空工作目录无头运行通过 |
| Kotlin/Native 门禁 | JVM 注解、目标和依赖负例均被拒绝，双档二进制无 JVM 链接 |
| 源码工具 | Godot 内置编辑器的 Kotlin 源码、悬停、引用补全与构造器导航通过，索引选择 790 项检查通过 |
| 调试 | 编辑器无头断点、惰性回调、续行单步与 Profiler 采样通过 |
| 数据和 Inspector | Kotlin 与 C# 的类型化对象元数据、Inspector 资源剪贴板对照均通过 |
| 原生 API | Kotlin 与 C# 的原生整数位宽对照通过。绑定生成器核对全部 95 条手写方法哈希 |
| 虚方法 | 三个 TextServer 驱动通过句柄队列、数据回读、反例拒绝及清理检查。动画状态机三种拒绝路径、源码清单及负向自检通过 |

[输入和专项证据清单](inputs-and-probes.json) · [官方发布文件和 SHA-256](https://github.com/godotengine/godot-builds/releases/expanded_assets/4.8-stable)

## 全量无头回归

在项目主目录的 `main` 上验收，项目源码基线为 `2917792a6`。本轮修复文件的 SHA-256 和各阶段退出码见清单。

| 阶段 | 结论 |
|---|---|
| 工具安装、Kotlin/Native 构建与门禁 | 退出码均为 0。 |
| 完整无头覆盖 | 首轮通过 VCS 汇总前的检查。修复合并审核面板的正式版识别后，从该失败分组起按 `dev.py` 原顺序复跑至结尾，退出 0。档案保留原轮失败和复跑两份结果。 |
| 标准 Debug／Release 导出 | 两档均退出 0，各通过 65 个 ARM64 包内探针，其中包含游戏预览。包内无 Kotlin 源码，得到同一个 PCK SHA-256 `f1d474d97e7dfd14621604d57d692b8d94bb956398d065d454ee836673724135`。Debug 绑定 UUID 为 `026C7432-0527-3048-A42C-14B9B8E7B2B1`，Release 为 `E120BC9F-8E9A-3F4C-8E40-9ECF5BB896CB`，分别匹配部署记录。 |
| Kotlin Dodge 示例 | 构建、原项目和导出应用的无头运行均通过。 |
| 官方 .NET 同工作流对照 | 全套复跑退出 0。使用官方 `4.8.stable.mono.official.6b1d9928d` 和 .NET CLI `10.0.403`。36 个共用运行时探针均通过，337 行行为记录完全相同。预期语言差异及 209 组专项各自记录在原始报告中。 |

官方 macOS 导出模板未附引擎 dSYM。标准预设关闭引擎 dSYM 打包选项，Kotlin 绑定仍核对各档部署 UUID。WebRTC、SceneState 和 VCS 重建的临时工程均使用正式版附带的 Godot .NET SDK 4.8.0。Dock 测试在真实布局加载回调后等待扫描稳定，保存、恢复、拒绝损坏数据与重新载入的判据保持原样。视频暂停专项在已有临时目录上复跑通过，全套对照使用全新临时目录复验。

真实窗口交互、GPU、Developer ID 签名公证和远端 CI 的证据仍按 TODO 获取。

[覆盖、输入摘要与退出码](full-headless/manifest.json) · [官方 C# 对照原始报告](full-headless/csharp-reference.json) · [原始日志及产物核对归档](full-headless/raw-logs.zip)
