# beta3 复合条件保护的整数除法与余数断点

通过 Kotlin IR 的布尔短路边维护同宽原生整数非零事实。真 AND 与假 OR 同时证明两个操作数，并继续使用 Kotlin 原来的运行顺序与短路规则。保护值无法证明非零时仍保留保守行为。

同一场景实跑 24 个断点。旧插件在 12 个正例停点显示更新前的局部变量，宿主退出 1。新插件显示更新后的局部变量，宿主退出 0。带副作用的条件与可能跳过零检查的两个对照保持逐项一致，六组返回值和副作用次数均一致。[真实调试器记录](debugger-break-compound-divisor-locals.log) · [正负对照与导出](raw-logs.zip)

整合功能提交 `3e57b4d1533bfbe4f93887a28f7c9b5cec40bc27` 通过官方 beta3 十步无头回归，Debug 和 Release 各运行 64 个场景，PCK SHA-256 一致。[回归](ci-results.json) · [摘要](result.json)
