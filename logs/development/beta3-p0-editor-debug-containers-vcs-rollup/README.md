# 官方 beta3 P0 统一验收

被测候选 `02c3a855c0a502b5b25d8496fd63fcfd590bfbbd` 的官方 beta3 十步无头回归均通过。36 组共享 C# 对照及四组引擎工作流通过。Debug 和 Release 各 64 场 ARM64 零失败，PCK SHA-256 为 `6aa6f86315295a3c042a2e39b4f7d99ebee10ff00e97fbed4babf2f7d0980bed`。

- P0-01／02。真实 CodeEdit 核对普通补全发布和缓存，源码扫描与脚本路径变化后的悬停失效及原缓冲区保全。
- P0-03。跨位宽运算、链式调用、内联退出和 finally 确定赋值，共 24 处真实远程停点。
- P0-04／07。Byte 和 UByte 行字典键按精确范围转换，核对运行、Inspector、拒绝和存盘；官方 C# 核对同输入正例。
- P0-05／07。合成 CameraFeed、次级 TextServer 文字转换、字体字距以及 AudioStreamPlaylist 元数据工作流的同输入对照。
- P0-06。关联工作树指定文件暂存、取消暂存、从索引恢复，覆盖授权、锁、未保存缓冲区和数据保全。目录拆分验收原地新增文件、两端选择和歧义拒绝。

[十步结果](ci-results.json) · [C# 对照](csharp-reference.json) · [原始日志](raw-logs.zip)
