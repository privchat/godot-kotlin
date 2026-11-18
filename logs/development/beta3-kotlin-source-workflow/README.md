# 官方 beta3 Kotlin 项目源码分析

Gradle 离线发布 macOS 主编译及测试编译的关联源码根。真实多模块构建生成 Kotlin/Native 项目依赖，未打包的 KLIB 转为带摘要的归档，并发布 Gradle 配对的源码 JAR。CodeEdit 实测公开源码只读预览和跨模块 internal 拒绝。外部源码的校验按启动授权重新识别根与摘要。同样长度的类型改动会使挂起的跳转失效。

默认启动器设置可信编译宿主及 12 MiB 扩展索引。K2 宿主证明预算内正常候选和超预算降级标记。现有 1,116 文件依赖图的补全、跳转和未保存覆盖也通过复验。实际 CodeEdit 复验默认补全、两种尾随 lambda、错误 lambda 拒绝和磁盘保持。显式启用 Analysis API 后复验同一流程，两个有效调用选用独立 K2 后端，错误调用交回现有拒绝路径。

首轮发现外部编辑器探针把恢复旧标签产生的提示计入当前文件，修订断言后把完整流程重新验收。提交 `70ef32d6436028da591f0da99304433b1bee833a` 通过官方 beta3 十步无头回归。Debug 与 Release 各运行 64 个场景，PCK SHA-256 一致。官方 .NET C# 跑通 35 个共享探针和其余已纳入对照的编辑器场景。[统一回归](ci-results.json) · [外部路径证据](editor-async-navigation.json) · [原始日志](raw-logs.zip)
