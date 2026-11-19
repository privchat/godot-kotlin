# beta3 CodeEdit 复合 Kotlin 调用导航

使用提交 `d329689e3ad6305e9ab94041b700db6db65c5e73` 已通过十步回归的官方 macOS beta3 产物。默认 Native K2/FIR 和启用 Analysis API 的编辑器各运行四个导航样例，均退出 0。

- **准确定位**。构造器默认表达式中的带上下文接收者 lambda、in 投影类型别名与接收者 lambda，以及挂起的带上下文接收者 lambda。
- **拒绝定位**。构造器默认表达式内的上下文 lambda 返回错型。编辑内容和磁盘均保持原样。

显式启用 Analysis API 时，这四种表达式均走已验收的 Native K2/FIR 回退。逐项记录保留后端选择。

[逐项记录](results.json) · [原始日志](raw-logs.zip) · [同一源码提交的十步回归](../beta3-codeedit-attachment-pairing/ci-results.json)
