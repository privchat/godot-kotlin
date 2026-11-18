# Godot 4.8-beta3 本地化模板与 Inspector 转换 C# 对照

两项工作流使用同一 GDScript 驱动，分别运行锁定的官方 Godot 和 Godot .NET 编辑器。两个工作流的启动与退出均在无头模式。

- Localization Generate 实际解析 `.ktr`，覆盖上下文、复数、翻译注释、追加和替换。注销后只保留 GDScript 字符串，空输入能定制出一条，清空结果后不生成文件。两侧六条状态输出、四份 POT 的消息内容和两个预期诊断均一致，四轮解析器创建与释放平衡。
- Inspector 资源菜单两轮将 BoxShape3D 转换为半径为 1 或 2 的 SphereShape3D。输入不变，Sphere 类型被拒绝，注销后菜单不再调用插件，产物仍可保存并重载。两侧三条状态输出一致。

压缩包保留两种语言分别产生的四份 POT 和两份 TRES 原始字节。报告附产物摘要、回调与退出码。首次翻译夹具存在 GDScript 类型声明问题，补齐显式类型后通过。测试断言改为错误的条目及半径时，双方进程都退出 1。 [原始产物](editor-products.zip) · [C# 报告](csharp-reference.json) · [负对照](negative/result.json)

干净副本十步无头回归全部退出 0，主体检查有 123 条通过标记，Debug 和 Release 各通过 64 个场景，PCK 摘要一致。 [回归结果](ci-results.json) · [摘要](result.json)
