# 官方 beta3 骨骼修改器对照

同一场景用 `Skeleton3D.advance` 触发脚本回调。Kotlin/Native 与官方 .NET 验证带 delta 的调用优先、旧回调回退、累计时间消费、修改信号和原始姿势恢复。更换父节点和移出骨骼分别验证新旧骨架指针、名称校验次数及释放后无回调。

两侧退出 0，八条输出完全一致。将信号时读到的骨骼位置预期改错后，两侧各命中同一个失败并退出 1。[专项结果](focused.json) · [负例](negative.json)

整合功能提交 `3e57b4d1533bfbe4f93887a28f7c9b5cec40bc27` 通过十步 beta3 无头回归。[整批](ci-results.json) · [集成逐行对照](comparison.json) · [原始日志](raw-logs.zip)
