# 官方 beta3 源码快照、命名实参单步与 Material 回调

精确候选 `424fa9c3d52fd4a9e8747d356e8fd99d5f7004b2` 的官方 beta3 Apple Silicon 十步无头回归全部退出 0。36 组共享 C# 对照及 Material 同输入通过。Debug 和 Release 各 64 场 ARM64 零失败。两配置 PCK SHA-256 为 `f1c1fc370fde1d3c8cc7cb2e7571849d2663bc45c34e7f5195b41e7cae3ffa28`。

- P0-01／02。CodeEdit 交付前核对授权 Kotlin 源码清单。新增更具体的项目或工作区重载时拒绝旧答案。忽略目录和未变化的对照仍预览正确声明。已保存文件、编辑缓冲区和光标保持原状。688 项静态断言及六个实际场景通过。
- P0-03。重排命名实参下的内联回调保留调用方局部值。实际远程单步命中未设置断点的体内行，核对四处快照、遮蔽控制和求值顺序。
- P0-05／07。单次和批量 blit 查询 Material 着色器模式。原生着色器检查触发 RID 虚方法，错误模式出现一条预期警告。属性持久化和生命周期通过官方 C# 对照。像素输出需要独立 GPU 验收。

[十步结果](ci-results.json) · [C# 对照](csharp-reference.json) · [原始日志](raw-logs.zip)
