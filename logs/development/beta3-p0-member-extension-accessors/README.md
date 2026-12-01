# P0-03 · Kotlin 成员扩展属性访问器栈帧

以 `4866dbf1` 为基线，使用锁定的官方 Godot `4.8.beta3.official.c51ff06e8` 在 macOS arm64 编译并无头运行同一 Kotlin fixture。

候选在作者写出的 `Long` 扩展 setter、getter 和 `String?` 扩展 getter 的空值及非空行独立停住。真实远程栈显示访问器与准确的调用方行。setter 帧显示 `newValue = 7`，调用方的局部值在返回后恢复。外部 Kotlin 实例作为 dispatch receiver 重复同一 Long 扩展属性时不新增停点，实际结果正确。用真正引擎 Node 作为扩展接收者的访问器保持拒绝且正常执行，测试释放了该 Node。

新帧的所有者仍由 dispatch receiver 与实际脚本实例匹配。变化仅允许已有标量集合中的扩展接收者，未改变运行时或扩展接收者的变量显示。非标量和顶层扩展属性、委托、内联访问器继续留在 P0-03。
