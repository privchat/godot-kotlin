# 官方 beta3 容器、源码导航、断点和 Git 验收

锁定的官方 Apple Silicon beta3 在精确提交 `040f64fa863b75cd73e659737f2afc235737c9d9` 上十步均退出 0。36 组官方 C# 共享对照通过。Debug 和 Release 各 64 个场景全为 ARM64，零失败。PCK SHA-256 同为 `a73e0e6766f5d6bbbc167b05adf8e5418020063748abfb57cfed6b84cec2746a`。

- 真实 CodeEdit 在有界可信 KLIB 源码附件中跳转至正确的两个构造器。校验覆盖可空泛型参数和尾随 lambda 的回调签名。实际旧宿主接受两份等宽但类型不符的附件。新宿主保留正确跳转，拒绝两个误跳。
- 真实远程调试器覆盖有明确奇数低位证明的 Int 和 Long 动态除数。检查 20 个源码停点、局部变量，以及 opaque 调用和未知移位的保守行为。Kotlin/Native 旧插件对照的正常结果和副作用顺序一致。
- 引擎生成枚举或位标志作 String 行字典键，可搭配可空或非空 String 元素。真实运行时验参数、返回、保存与恢复，Inspector 验证错型拒绝、撤销重做、清空及关闭清理。官方 C# 共享驱动检查原生字典类型、数据与快照独立性。
- 精确授权的真实绝对路径可作为本地裸仓地址，传输统一使用其规范文件 URI。真实 Push、Fetch、同树 Pull、子模块首次检出及缺失对象的受限更新通过。路径别名、未授权地址、重写规则及活动钩子仍拒绝。子仓引用、FETCH_HEAD、父索引与未涉子仓有字节证据。

[十步结果](ci-results.json) · [C# 对照](csharp-reference.json) · [Git 证据](editor-vcs.json) · [原始日志](raw-logs.zip)
