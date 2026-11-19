# beta3 CodeEdit 上下文调用边界

使用提交 `1ad160ab68caa3dae3135bf2ebc1f61536db4c3f` 已通过十步回归的官方 macOS beta3 产物。默认 Native K2/FIR 和启用 Analysis API 的编辑器各运行七个导航样例，均退出 0。

- **准确定位**。上下文函数预期类型、挂起接收者 lambda、带 out 投影的类型别名、构造器默认表达式内的 lambda，以及更近作用域中的同类型上下文值。
- **拒绝定位**。上下文 lambda 返回错型，或同层有两个同类型上下文值。编辑内容和磁盘均保持原样。

启用 Analysis API 的工作流允许已验收的 Native K2/FIR 回退。实际后端选择附在逐项记录中。

[逐项记录](results.json) · [原始日志](raw-logs.zip) · [同一源码提交的十步回归](../beta3-gradle-roots-refresh/ci-results.json)
