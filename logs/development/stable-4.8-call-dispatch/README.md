# 跨语言重载和非连续枚举

基线 cf24da045。官方 macOS 4.8-stable 普通版和 .NET 版，使用已有 Kotlin Debug 绑定与新编译的 C# 参考项目。执行 `python3 -Bu parity/call-transfer/run.py binding/build/new-call-dispatch`，输出目录须不存在。[日志和参数流](runs.zip)。

call-transfer4 的 GDScript 参数错误地要求 Node，Kotlin 脚本的实例是 Object。尽管退出 0，测试因缺少结果标记而拒绝。call-transfer5 的 C# 自回放错误要求出现 Kotlin 才能从反射补全的单参数调用，退出 1。按独立传入的发送端身份选择预期。

call-transfer6 六次退出 0。每端接收原 19 组及新增 17 组。新增部分包含 arity_over 的 0、1、2 参数，arity_window 的 0、2 参数及仅 Kotlin 源端可反射补齐的 1 参数，另有两端各 3 个姿态。C# SparsePosture 的 long 值 -7、42、4294967297 经显式码表与 Kotlin Posture 的 0、1、2 互转，验证返回的下一姿态。四次接收各拒绝缺少首项及将大整数替换为 1 的消息。额外检查重复候选、过多参数、布尔替代整数及未知枚举值。每次 Kotlin 实例创建与释放均为 2。

本次代码是固定夹具的反射选择和参数迁移对照。未更改语言运行时，不自动推断任意枚举语义。C# 未发布尾部默认值的差异保留，同参数数量的类型重载不在本次范围。
