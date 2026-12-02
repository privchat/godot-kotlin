# 资源加载器的 UID 回退

在官方 macOS Godot 4.8-beta3 无头编辑器中，通过公开的 ResourceLoader.get_resource_uid 查询磁盘上的资源，并按优先级调用两个已注册的加载器。官方 .NET 与 Kotlin 都通过 UID 0、有符号 64 位最大值、无效哨兵 -1、注销后回退和缺失检查。

基线返回 -2 和最小有符号整数，这两种无效 UID 都阻断了备用加载器。Kotlin 绑定现将无效负数规范为引擎的 -1 哨兵。修复后两组查询均返回备用加载器的合法 ID，两个 Kotlin 实例都正常释放。

[命令、退出码和原始日志](manifest.json)
