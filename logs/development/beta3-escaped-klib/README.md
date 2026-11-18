# Godot 4.8-beta3 转义 KLIB 源码定位

实际 Kotlin/Native KLIB 通过源码附件提供三类转义声明。官方 macOS arm64 无头 CodeEdit 通过普通别名导航。尾部感叹号函数、含脱字符的扩展属性和含等号的主构造器分别定位第 3、4、7 行。属性直接赋值与复合写回均定位第 6 行的显式 setter。预览只读，光标、缓冲区和磁盘保持原样。 [五个正例](punctuation/editor-binary-plus-matching.log)

旧分析器对三个声明均未定位，进程退出 3。修改后正例通过，同宽错名、重复附件条目、损坏 setter 声明继续拒绝。此前加号声明的正例及两个拒绝用例也通过。本次扩展夹具曾因 GDScript 推断不到行号类型而无法启动，声明显式整数类型后重跑通过。 [修复前](before/editor-binary-plus-matching.log) · [拒绝用例](punctuation/editor-binary-plus.json) · [既有加号](plus/editor-binary-plus.json)

干净副本十步无头回归通过，主体检查有 123 条通过标记，官方 C# 共享场景 31 个，Debug 和 Release 各 64 个场景，两份 PCK 摘要一致。 [十步退出码](ci-results.json) · [源码和产物摘要](result.json)
