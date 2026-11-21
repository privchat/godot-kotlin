# 官方 beta3 参数导航、复合条件、字节行字典和 GraphEdit 验收

精确候选 `8cb609ed3db6e6c780a640edbde276480076f639` 的 Apple Silicon 官方 beta3 十步无头回归全部退出 0。36 组共享 C# 对照通过，Debug 与 Release 各 64 场 ARM64 零失败。PCK SHA-256 为 `e3084fb4c3a41d48dbb36d414339de90b8b500a0d688207f53d62617fed5906e`。

- P0-01／02。773 文件项目中的普通和可空函数参数均能经 CodeEdit 精确跳到只读的 ZExact.kt 第 2 行。必要类型被排除时拒绝，未保存缓冲区保持原样。555 项索引断言通过。
- P0-03。多行复合 if／when／while／do 条件命中 14 处真实远程停点。局部值、短路、副作用顺序和显式方法控制均通过。
- P0-04／07。Byte 与 UByte 行字典各八种形状。实测精确范围、整次拒绝、存储和 Inspector。官方 C# 共用枚举键输入与 Kotlin 一致。
- P0-05。Kotlin GraphEdit 的输入、输出热区及悬停许可通过独立 SubViewport 合成输入。实际连线接受、拒绝和节点清理均通过。该入口另有官方 stock GDScript 基线。

[十步结果](ci-results.json) · [C# 对照](csharp-reference.json) · [原始日志](raw-logs.zip)
