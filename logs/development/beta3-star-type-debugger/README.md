# 官方 beta3 星投影类型判断后的局部变量

普通运行时类型判断支持 `List<*>` 和 `Map<*, *>`。真实调试器覆盖 `when` 的类型分支和短路类型判断。18 个断点中，12 个正例显示更新后的局部变量，6 个含副作用的对照保留原快照，六组场景返回值及调用次数一致。旧插件的断点快照断言退出 1，新插件退出 0。[真实调试器记录](debugger-break-star-type-locals.log) · [正负对照和导出记录](raw-logs.zip)

提交 `3e57b4d1533bfbe4f93887a28f7c9b5cec40bc27` 通过官方 beta3 十步无头回归。Debug 和 Release 分别运行 64 个场景，PCK SHA-256 一致。[回归](ci-results.json) · [摘要](result.json)
