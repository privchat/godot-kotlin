# 官方 beta3 精确编辑非空整数键字典

`Map<Long, Long>` 可作为脚本方法的参数、返回值和导出属性。非空整数及引擎枚举值的整数键字典可启用 `exactInt64Inspector`，通过十进制输入保留完整有符号 64 位精度。

运行时实测默认值、相邻大整数键、两端边界、输入错误时整次拒绝及空值容器的键值类型。真实 Inspector 实测非法空元素拒绝、提交、撤销重做、保存重载和清理。[运行时日志](extension-virtuals-probe.log) · [Inspector 日志](editor-placeholder.log)

提交 `3e57b4d1533bfbe4f93887a28f7c9b5cec40bc27` 通过官方 beta3 十步无头回归。Debug 和 Release 各运行 64 个场景，PCK SHA-256 一致。[统一回归](ci-results.json) · [原始证据](raw-logs.zip)
