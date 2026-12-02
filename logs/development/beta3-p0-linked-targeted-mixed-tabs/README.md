# Git Pull 定向刷新混合标签

使用真实独立 Git 工作树和官方 Godot 4.8-beta3 普通版及 .NET 版的 Tools 菜单。基线在无关 GDScript 标签保有撤销及重做时拒绝了两个混合更新。修复后，两份已编译 Kotlin 加 JSON 的更新通过，一份内置 C# 源码和 C# 加 Kotlin 加 JSON 的更新也通过。活动标签和目标光标恢复，未受影响脚本的两方向历史保持。

.NET 小工程使用官方应用内的 NuGet 包离线编译。Git 更新将显示源码从返回 1 换成返回 2，同一已加载 C# 实例继续返回 1，程序集初始化标记和 DLL SHA-256 均相同。该工作流只刷新源码。受影响标签历史、确认后的 C# 或第二个 Kotlin 标签编辑均拒绝且保全 Git 工作树及未保存内容。既有 JSON、Kotlin、GDScript 和全局重做边界等五项控制通过。

[结果与哈希](manifest.json) · [原始日志](logs.zip) · [复验入口](../../../parity/editor_vcs_linked_file.py)
