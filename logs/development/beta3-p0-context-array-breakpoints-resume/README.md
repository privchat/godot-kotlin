# beta3 上下文补全、数组调试、断点面板和 Pull 续跑

被测提交 `55d8af371bf760b8a8704a97afaac42be3ba15d1`。基线 `67ed36ad0f122742f88b585c131703a01a55719e`。工具锁 SHA-256 `950ef923f1484667f72e773aea75202e7ad904b3537e96512ae928cfbee736f4`。十步官方 beta3 无头全部退出 0，36 个共享 C# 探针及追加工作流通过。Debug／Release 各 64 场 ARM64 零失败，PCK SHA-256 均为 `dd2c9a14c8851504d35b1fc2b53037050972923694f627d6f52a67abef7bd987`。

- **P0-01／02 类型明确的尾随 lambda 上下文补全**。真实 CodeEdit 复现两个合法候选漏报。用锁定编译器解析尾随 lambda 与真实上下文，补全竞争不变上下文和协变上下文，维持普通补全、歧义拒绝及有界回退。
- **P0-03 同步数组回调断点**。对象数组及 IntArray、LongArray、BooleanArray、DoubleArray 的六种用例通过 20 次真实远程停点，验证映射、筛选、反向查找、提前停止、局部值、三次单步及空数组。
- **P0-05／07 原生断点面板回调**。用真实 CodeEdit 和断点树，对比官方 Kotlin／C# 两轮跳转、逐条移除、全部清除、无关操作拒绝，以及已注销但仍持有引用与实例释放后的行为。
- **P0-06 多文件异树 Pull 发布前原地续跑**。显式续跑核对有序交换位置、活动和归档 inode、Git 索引与引用后继续。26 项续跑和 142 项既有回归通过，覆盖再次中断、过期输入和并发改写保留。

上下文补全复用准确编译与完整索引证据。四个候选、64 个文件、384 KiB 及既有截止时间维持有界，超出时保持原有路径。已验收的输入使用显式类型尾随 lambda，其他符号形态仍按复现处理。

锁定编译器的原始输出一致，数组回调新增 15 个作者表达式停点。实跑覆盖五种数组类型。其他原始类型使用同一签名核对，尚无逐种远程验收。惰性 Sequence 保持既有边界。

原版 Godot 面板在插件注销后仍可向持有引用的实例派发回调。实际测试分别检查注销、最后引用释放和再次注册。物理点击与实际窗口渲染仍待验。

Git 保留现有普通根文件范围。真实 APFS 控制复现排他改名和交换都能接受并发替换进来的目录。根目录增删、嵌套路径、原生写入入口仍待保全路径权限和用户状态的证据。

本机未检出 Privchat SDK、CodeLLDB 和 Developer ID Application。实际窗口、GPU、签名、公证及远端 CI 保留各自验收条件。

[统一验收](ci-results.json) · [C# 对照](csharp-reference.json) · [Debug 导出](macos-export.json) · [Release 导出](macos-release-export.json) · [Git 续跑](linked-pull-resume.log) · [环境边界](environment-and-vcs-boundaries.log) · [原始日志](raw-logs.zip)
