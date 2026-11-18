# beta3 Kotlin 悬停和泛型尾随 lambda

真实 CodeEdit 的符号悬停信号从 K2 的唯一声明生成提示。探针检查函数签名与源码行，光标位置保持原样，编辑后清除提示。默认 FIR 和显式启用 Analysis API 的模式都实测这一流程。无头测试不包含物理指针与弹层外观。默认模式的专项日志有一次 Godot TextEdit `get_line_wrap_count` 行号为 -1 的报错，探针退出 0。显式 Analysis API 专项没有该报错。

Gradle 离线实测选择构建脚本求值后注册的自定义 macOS 编译目标，并把关联的 main 源码集加入索引。旧版本在同一目标报找不到编译配置。

独立 Analysis API 用编译器确认已推断的具体泛型参数、lambda 预期类型和实参映射。实测选择正确声明并拒绝错型 lambda。

提交 `70ef32d6436028da591f0da99304433b1bee833a` 的十步官方 beta3 无头回归通过。Debug 和 Release 各运行 64 个场景，PCK SHA-256 一致。[统一回归](../beta3-kotlin-source-workflow/ci-results.json) · [原始记录](raw-logs.zip)
