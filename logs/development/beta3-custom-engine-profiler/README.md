# 官方 beta3 自定义性能分析器

同一无头场景以本地调试器启动，走 `EngineDebugger.register_profiler`、`profiler_enable`、`profiler_add_frame_data` 和注销入口。两轮分别先停用再注销，以及仍处于启用状态时直接注销。验收覆盖实际计时回调、带 Unicode 的选项和帧数据、停用时停止分派、启用时注销发出一次停用通知、名称释放后重新注册。

Kotlin/Native 与官方 .NET 两侧退出 0，三条记录完全一致。缺少调试器或布尔帧载荷有误时，两侧都退出 1。载荷负例恰在两个运行轮次各失败一次。[专项结果](focused.json) · [两组负例](negative.json)

整合功能提交 `3e57b4d1533bfbe4f93887a28f7c9b5cec40bc27` 通过十步 beta3 无头回归。[整批](ci-results.json) · [逐行对照](comparison.json) · [原始日志和导出记录](raw-logs.zip)
