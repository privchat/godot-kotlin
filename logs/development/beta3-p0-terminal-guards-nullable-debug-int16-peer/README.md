# 官方 beta3 终止守卫导航、可空内联调试、16 位行键和联机准入

精确候选 `662848945e360b125a4b64fbe8a70d16d69a4d40` 的 Apple Silicon 官方 beta3 十步无头回归全部退出 0。36 组共享 C# 对照和独立联机准入同输入对照通过。Debug 与 Release 各 64 场 ARM64 零失败。两配置 PCK SHA-256 为 `23c988eb73cdb0f20a76fe5ad199ba30829e78fe87045c99777c0aad2188800d`。

- P0-01／02。774 文件项目中，否定类型检查的直接 else、终止 throw 和字面量 return 三种情况均定位到只读的精确重载。必要类型遗漏或精确重载歧义时拒绝，未保存缓冲区保留。七个真实 CodeEdit 场景及 685 项静态断言通过。
- P0-03。可空接收者与 Elvis 回退的内联调试在三处真实远程停点报告当前调用方局部值。只执行选中分支，遮蔽续行不误停，测试实例全部清理。
- P0-04／07。Short 和 UShort 行键的端点、负值与越界拒绝、属性恢复和存储重载经 Kotlin/Native 实跑。Inspector 撤销、重做、置空和官方 C# 同输入通过。
- P0-05／07。自定义 MultiplayerPeerExtension 经 SceneMultiplayer 准入属性驱动，核对两次设置、双向状态读取、中继能力响应和脱离后的信号清理。Kotlin 与官方 C# 结果一致。

首个候选的扩展场景超过 60 秒。采样显示资源保存仍在执行，主要成本来自反复查询导出名称。恢复版本把 16 位键测试移到独立资源，使用引擎原生 StringName 等值比较，并按原门禁复跑通过。

[十步结果](ci-results.json) · [C# 对照](csharp-reference.json) · [原始日志](raw-logs.zip)
