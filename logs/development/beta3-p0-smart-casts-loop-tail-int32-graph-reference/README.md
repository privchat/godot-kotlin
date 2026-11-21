# 官方 beta3 类型收窄、循环尾部、Int32 键和 GraphEdit 对照验收

精确候选 `bedb678e2e7367a8b0fc0757f01436fd8b9d345d` 的 Apple Silicon 官方 beta3 十步无头回归全部退出 0。36 组共享 C# 对照和独立 GraphEdit 同输入对照通过。Debug 与 Release 各 64 场 ARM64 零失败。PCK SHA-256 为 `7161698d99eae8a85e83a44e21e0a5b0a96a068695801590dd3ecee50a93a282`。

- P0-01／02。774 文件项目的 Kotlin 参数和不可变局部变量在直接类型判断分支中精确跳到只读 ZExact.kt 第 2 行。缺少必要收窄类型时拒绝，未保存缓冲区保持。600 项索引断言通过。
- P0-03。真实远程调试在两轮尾条件读取本轮已初始化的局部值，退出后恢复外层绑定。跳过初始化的 continue 路径保守处理，结果及副作用顺序不变。
- P0-04／07。Kotlin 声明为 Int 的行字典键精确验收两端边界，越界和错型整次拒绝。原生方法、存储、默认值、Inspector 撤销重做与清理通过。官方 C# 同输入元数据及值一致。
- P0-05／07。Kotlin 和官方 C# 独立进程运行同一份 GraphEdit 事件顺序，输入／输出热区、悬停接受及拒绝和清理完全一致。两侧退出 0、零诊断。

[十步结果](ci-results.json) · [C# 对照](csharp-reference.json) · [原始日志](raw-logs.zip)
