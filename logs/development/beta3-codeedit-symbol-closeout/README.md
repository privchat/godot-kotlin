# beta3 CodeEdit 属性导航与悬停

官方 macOS beta3 编辑器使用已通过十步回归的产物，以无头模式运行，退出码为 0。测试从实际 Kotlin 标签页发出 CodeEdit 的 `symbol_lookup` 和 `symbol_hovered` 信号。

- 顶层属性、成员属性、扩展属性均跳到准确声明行，悬停提示显示对应文件与行号。
- 跨类不可见的私有属性既不移动光标，也不产生悬停提示。
- 四组样例均保持未保存编辑内容和磁盘文件原样。
- 官方引擎的 ClassDB 将 `ScriptEditorBase` 报告为不可实例化。未知子类的拒绝分支仍需能注册该类并创建标签页的测试环境。

[逐项结果](results.json) · [原始日志与探针](raw-logs.zip) · [同一源码提交的十步回归](../beta3-gradle-roots-refresh/ci-results.json)
