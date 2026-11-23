# beta3 成员导入、可空转换、场景与 Git 归档

被测提交 `a17dcd4c2bd6cc6a7f87aadcd3fb3871fd7f0741`。基线 `bce997ad0536620c7844b5b468e0b3ef19c8c337`。工具锁 SHA-256 `950ef923f1484667f72e773aea75202e7ad904b3537e96512ae928cfbee736f4`。官方 beta3 十步无头全部退出 0，36 个共享 C# 探针及追加工作流通过。Debug／Release 各 64 场 ARM64 零失败，PCK SHA-256 均为 `ef9b3e1887b6c3126e07d4f1942211c85c703cfce2e611ebc7c2df0992d5cde0`。

- **P0-01／02 Kotlin 导入成员的原声明导航**。真实 CodeEdit 定位对象属性及函数、显式伴生对象的成员和所属类、枚举项导入别名。完整导入回归 21 项及成员专项 9 项通过，覆盖既有调用、不可见和重载拒绝及缓冲区保全。
- **P0-03 Kotlin 集合可空转换断点**。Iterable 和 Map 的 mapNotNull、Iterable.mapIndexedNotNull，以及 firstNotNullOf／firstNotNullOfOrNull 经 21 次真实远程停点验证。核对下标、解构、异常、空集合、提前退出和惰性控制。
- **P0-04／05／07 场景内部导入选项**。官方 Kotlin 与 C# 同输入重导入真实 glTF，验证普通节点的精确 Int64、网格节点显隐及材质粗糙度的默认值、局部覆盖、错误值拒绝、重置与注销清理。两端分别记录实际 PackedScene 产物。
- **P0-06 关联工作树 Pull 归档恢复工具**。真实 Git/APFS 通过 22 项验证。检查单个已跟踪普通文件的中断日志、分支及 inode，允许从保留的原文件导出副本，保住通过旧描述符写入的内容。

Kotlin 导入使用编译器已解析、可见且唯一的字面所属对象。源文件最终采样后的外部写入仍待处理。场景高级导入对话框的原生预览仍待验。

关联工作树恢复工具执行检查和导出，已有文件和 Git 状态保持原样。原生面板继续支持同树 Pull，异树写入协调及自动回滚仍待处理。

[统一验收](ci-results.json) · [C# 对照](csharp-reference.json) · [Debug 导出](macos-export.json) · [Release 导出](macos-release-export.json) · [恢复工具](linked-pull-recovery.log) · [场景专项](focus-scene-result.json) · [原始证据](raw-logs.zip)
