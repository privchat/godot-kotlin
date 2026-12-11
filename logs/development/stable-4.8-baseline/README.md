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
