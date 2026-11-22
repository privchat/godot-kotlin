# 官方 beta3 无符号整数键行字典验收

候选 `5e45bbf41d06030d89f24e5083b327140b8f0005` 通过官方 beta3 十步无头回归。准备提交为 `c3ed6d7a3706d6804ca92ceaf1c3d879c74a4d8c`。36 组共享 C# 对照通过。Debug 和 Release 各 64 场 ARM64 零失败，PCK SHA-256 为 `c81bbf27908ae01f54545ea2aa5c11b948d1c7834ee729246e436700e81ffcf2`。

- Kotlin `Map<ULong, List<ULong>>` 和官方 C# 的实际动态方法、无符号键查找和冷读结果一致。完整 64 位作为有符号 Variant INT 传输，保留键和值的位模式。官方 C# 二进制资源的内层数组类型元数据可能回到未标记状态，逐项的 INT 值和无符号查找均保持一致。
- Kotlin 针对 12 个错型或越界输入验整次拒绝。真实 Inspector 验全宽无符号十进制编辑、重复键、拒绝、撤销重做和清理。独立无头复验监听原版 Inspector 的回退状态信号，编辑、撤销、重做依次为可回退、无需回退、可回退。
- 官方 SDK 拒绝直接声明 `ulong?` 导出和有类型的 `Array<ulong?>`。显式 `Array<Variant>` 可以保留 NIL 与完整位模式。该动态形状按独立工作流核销。

关联工作树异树 Pull 仍待实现。独立仓库证明先持有分支锁也不能覆盖进程中断。Git 已清理引用锁时，分支仍停在旧提交，索引和文件已更新。随后出现的用户编辑必须保全。复现和退出码见原始证据。

[统一验收](ci-results.json) · [C# 对照](csharp-reference.json) · [原始证据](raw-logs.zip)
