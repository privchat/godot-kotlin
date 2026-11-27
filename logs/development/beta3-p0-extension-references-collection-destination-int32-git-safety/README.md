# beta3 扩展引用、集合调试、图像解码和 Git 保全

被测提交 `5c4a9e6bbed358eb68ddc67e70de594d20e952f2`。基线 `7493af2f2b5c608475342adc643c8913f2491345`。工具锁 SHA-256 `950ef923f1484667f72e773aea75202e7ad904b3537e96512ae928cfbee736f4`。官方 beta3 十步无头均退出 0。36 个共享 C# 探针及追加工作流通过。Debug／Release 各 64 场 ARM64 零失败，PCK SHA-256 均为 `22e6a9402b067d70f783bb788057ba01195f45d8364a7c98936e41893d2222e1`。

- **P0-01／02 扩展可调用引用导航**。Analysis API 在真实 CodeEdit 核对四次精确位置，覆盖绑定、未保存重载改动、非绑定和扩展属性，并拒绝三个无效目标。原有 FIR 回退和引用导航仍通过。
- **P0-03 写入既有集合的同步回调调试**。实际 Native 远程调试在 19 个停点核对 mapIndexedTo、mapNotNullTo、filterIndexedTo、filterNotTo 的局部值、可空单元、回调和添加顺序。结果对象仍为原目的地。
- **P0-04／07 无符号 64 位键的 Int32 行**。原生方法、Inspector 和存储验证完整 ULong 键域、Int32 范围、可空值和错误拒绝，官方 C# 用同输入核对类型化非空形状。
- **P0-05／07 自定义图像文件解码**。同一头部与像素输入通过实际 Image.Load 分派给 Kotlin 和官方 C#，验证像素精确输出、坏文件拒绝、移除及重新安装。分别核对回收语义，保留两种语言的 image 引用回收差异。
- **P0-06 关联工作树 Pull 的文件保全**。实跑复现了大小写重命名被替换，以及中断状态不符合恢复条件却报待续。修复后拒绝已观察到的别名并保留 inode、内容和引用，无法续跑的状态标记 foreign，核验的原文件仍可导出。

Git/APFS 受影响回归验证 185 项真实用例。精确路径校验覆盖执行前以及观测到的交换前变化，文件系统与外部编辑器之间没有共同事务。嵌套目录和异树结构写入仍需独立所有权证据。源码最终采样后的外部写入、实际窗口、GPU、签名和私有 Actions 仍待相应入口与环境。

[统一验收](ci-results.json) · [C# 对照](csharp-reference.json) · [Debug 导出](macos-export.json) · [Release 导出](macos-release-export.json) · [Git 恢复](linked-pull-recovery.log) · [原始日志](raw-logs.zip)
