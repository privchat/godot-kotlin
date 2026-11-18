# 官方 beta3 AnimationTree 图节点标题

通过真实场景选择 AnimationTree，打开原生 BlendTree 图。两轮分别验证 `AnimationNode._get_caption` 的初始 Unicode 标题、资源变更更新、回调和卸载后的原生 Node 标题。切换到另一棵 AnimationTree 后，旧图节点与对应资源均释放。C# 侧在旧图切走后还持有托管包装器，等待回收后弱引用消失。Kotlin 的两个脚本实例按账本全部销毁。

两侧退出 0 且四条输出完全一致。故意改错初始标题时，两侧各在两个轮次失败并退出 2。[对照与负例](result.json) · [原始输出](raw-logs.zip)

功能提交 `c5e51ed5a445efbd2f57e886ceaeb97d0bb241e2` 通过官方 beta3 十步无头回归，Debug 与 Release 各通过 64 个场景。两种配置的 PCK SHA-256 一致。[回归记录](ci-results.json)
