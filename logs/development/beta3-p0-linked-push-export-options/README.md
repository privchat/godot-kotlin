# 官方 beta3 关联工作树本地传输与自定义导出预设

候选 `196618a8524bde71f5e068eecade6abb12b19f5d` 通过官方 beta3 十步无头回归。准备提交为 `8080aa930ca18977838a135636dee05d8870e747`。36 组共享 C# 对照通过。Debug 和 Release 各 64 场 ARM64 零失败，PCK SHA-256 为 `f1dbf72d5ad7d0b7b0a7feda40b94e8bdf5460ce27e7c4d2a3fe35d6f745196c`。

- 原生 Git 面板对明确授权的规范本地裸仓实测 Push、Fetch 和同树快进 Pull。29 案核对直接引用、快进、拒绝和文件保全。Fetch 仅更新对应跟踪引用，Pull 一次事务内更新跟踪引用和当前分支。异树 Pull 另有真实隔离 Git 边界。分支锁可使普通快进先改索引和文件再退出 128，普通新增还能进入既有嵌套仓。
- 两种非空 ULong 行容器将完整的 64 位写入有符号 Variant INT。Kotlin 两种形状均验方法、回退默认值、整次拒绝和冷读，真实 Inspector 验无符号十进制、撤销重做与清理。官方 C# 同输入覆盖字符串键行字典。旧的扁平 ULong 存储契约保持。
- 原版编辑器通过平台注册生成真实预设。布尔及文本选项通过默认值、显隐、警告、无效值拒绝、PCK、配置保存及注销。Kotlin 原子拒绝重复的选项记录并恢复。C# 同输入核对相同工作流，分别记录引擎持续拥有已注册对象的采样结果。

[统一验收](ci-results.json) · [C# 对照](csharp-reference.json) · [Git 面板](linked-transport.json) · [原始证据](raw-logs.zip)
