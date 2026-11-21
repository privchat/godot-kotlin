# 官方 beta3 形状拾取、赋值续行和反引号类型导航验收

精确候选 `84410338c6a730dfe46563f3bf00280ddc87dfbc` 的 Apple Silicon 官方 beta3 十步无头回归全部退出 0。36 组共享 C# 对照通过，Debug 与 Release 各 64 场 ARM64 零失败。PCK SHA-256 为 `f1589ed1f30747e8f11a9c78a0defdc689f16eb876329799cacfec87cc82005a`。

- P0-01／02。真实 CodeEdit 在 773 个 Kotlin 文件的项目中精确找到带多词反引号参数类型的重载，预览 ZExact.kt 第 2 行。旧版拒绝有效目标。新实现遇到预算外的必要类型仍拒绝，未保存缓冲区保持原样。
- P0-01。真实 CodeEdit 挂起旧补全后发起新快照请求，新请求协作取消旧任务，交付当前上下文候选。回归保留精确断言与时限。
- P0-03。真实远程调试命中 Kotlin 属性和索引赋值的五处续行断点，断点处局部值和副作用顺序通过。空接收者及显式点调用控制没有误停。
- P0-05／07。真实 SubViewport 拾取驱动 CollisionObject2D 两个鼠标形状回调。Kotlin 与官方 C# 的回调、原生信号和四个形状过渡一致，覆盖未命中、禁用拾取、重复移动及销毁清理。使用无头合成输入。

[十步结果](ci-results.json) · [C# 对照](csharp-reference.json) · [原始日志](raw-logs.zip)
