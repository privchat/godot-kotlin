# 官方 beta3 的 2D 骨骼修改栈

同一场景经 `Skeleton2D.execute_modifications` 发起真实栈调用。验证脚本收到正确栈、处理模式按要求分派并传递 delta。脚本写入的变换作用于实际骨骼。停用、替换和移除修改器后检查旧栈脱离、回调次数和基础变换恢复。

Kotlin/Native 与官方 .NET 两侧退出 0，六条输出完全一致。将应用后的骨骼位置预期改错时，两侧均在同一个判据失败并退出 1。[专项](focused.json) · [负例](negative.json)

整合功能提交 `3e57b4d1533bfbe4f93887a28f7c9b5cec40bc27` 通过十步 beta3 无头回归。[整批](ci-results.json) · [集成对照](comparison.json) · [原始日志](raw-logs.zip)
