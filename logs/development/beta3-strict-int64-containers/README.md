# 官方 beta3 非空整数列表和字符串键字典

`List<Long>`、`Map<String, Long>` 及对应引擎枚举或位标志值现在可启用 `exactInt64Inspector`。仍使用类型化 Array 或 Dictionary 保存，使用十进制编辑器保留有符号 64 位精度。

游戏运行时验证类型和错型整次拒绝。真实 Inspector 测试覆盖四个导出字段、相邻大整数、两端边界、含冒号和 Unicode 的字典键、无效输入整次拒绝、撤销重做、清空、保存重载及对象脱离后的控件清理。

提交 `3ff48752e252065ce61f0d77fbf55aca357830f7` 的官方 beta3 十步无头验收均退出 0，Debug 与 Release 各跑通 64 场，PCK SHA-256 一致。[回归](ci-results.json) · [摘要](result.json) · [原始日志](raw-logs.zip)
