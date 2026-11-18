# Godot 4.8-beta3 可空 ULong Inspector 验收

在官方 macOS arm64 无头编辑器中，实际 Inspector 挂载列表、字符串键字典和有符号整数键字典，精确写入超过双精度整数精确范围的值以及 `Long.MAX_VALUE`，保留 NIL。负数和溢出保留原容器与撤销历史。三种形状均通过撤销、重做、资源保存重载和控件释放。

此批从已通过十项统一验收的提交继续，对改动的声明、编辑器控件和运行时做专项，并重跑 Native 门禁、双配置导出、C# 共享驱动和 CodeEdit 参数边界。Debug 与 Release 各通过 62 个场景，PCK 摘要一致。30 个 C# 共享场景通过，281 条行为行相同。

[命令、源码与产物摘要](results.json) · [真实 Inspector](editor-placeholder.log) · [运行时](nullable-ulong-probe.log) · [Native 门禁](native-only.json) · [Debug](macos-export.json) · [Release](macos-release-export.json) · [C#](csharp-reference.json) · [CodeEdit](editor-arity-bounds.json)
