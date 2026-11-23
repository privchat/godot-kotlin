# beta3 附件源码、标号返回、无符号行与异树 Pull

被测提交 `5fa617072d6a869144bcf94251ddffbe98a62052`。基线 `379ebe3936479294b52e48e0e9d1b5df169de7eb`。工具锁 SHA-256 `950ef923f1484667f72e773aea75202e7ad904b3537e96512ae928cfbee736f4`。官方 beta3 十步无头全部退出 0，36 个共享 C# 探针及追加工作流通过。Debug／Release 各 64 场 ARM64 零失败，PCK SHA-256 均为 `addcebf6dbf1aabf470c97112dfa6777e316acdba8b0e6af41dc333505820d79`。

- **P0-01／02 附件源码校验后的 Kotlin 补全**。真实 CodeEdit 补全显式导入的 Native 依赖属性和已有实参的调用。K2 验证候选与附件坐标，未保存类型修改可刷新，超候选预算和源码内容错配拒绝。
- **P0-03 集合回调的标号 return 调试**。真实远程调试验显式返回操作数、落入隐式结果、进入下一行的单步和局部作用域清理。两处旧版缺失的下标、解构值及遮蔽值现可读取。
- **P0-04／07 全宽可空 ULong 行**。列表行、String 键和 ULong 键字典保留完整无符号位和值中的 NIL。原生调用、九项错形拒绝、Inspector 编辑与撤销、文本及二进制重载通过，官方 C# 使用显式 Variant 单元同输入对照。
- **P0-06 关联工作树单文件异树 Pull 命令**。已导入本地跟踪引用可在明确授权下快进一份已跟踪普通根文件。保留原文件和索引 inode，37 项真实 Git/APFS 验证覆盖强制中断、并发替换、引用争用和归档容量。

附件候选仍须能核对真实源码及 K2 唯一解析。最后一次采样后的独立外部写入仍待处理。

异树 Pull 通过显式命令预期提交和权限。原生面板接入、多个文件、自动回滚及归档清理继续保留在 TODO。

[统一验收](ci-results.json) · [C# 对照](csharp-reference.json) · [Debug 导出](macos-export.json) · [Release 导出](macos-release-export.json) · [Git 中断证据](linked-pull-recovery.log) · [原始证据](raw-logs.zip)
