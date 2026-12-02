# 多行接收器结束行的 Kotlin 引用断点

官方 Godot 4.8-beta3 无头远程会话覆盖绑定方法、绑定属性和动态类引用。引用名和多行接收器的右括号同处一行时，基线漏掉该续行，普通单行对照可停。Kotlin/Native IR 证据显示，引用名称确实位于接收器结束之后。

候选先按 Kotlin IR 执行接收器，再在引用名称处暂停。断点读取到的计数和顺序确认接收器只求值一次。首个断点单步停到下一条源码语句，提前返回、常规单行引用、游戏结果和资源清理保持一致。原有绑定、未绑定、参数化、类引用及行首双冒号各自复验。

远程命令为 `python3 -B parity/debugger_authored_conditions.py --case closing-reference-receivers --log <路径>`。参见[实际退出码、作者行及哈希](result.json)。
