# P0-03 · Kotlin 显式私有 inline getter

以 `3cef7702` 为基线，在 macOS arm64 上使用锁定的官方 Godot `4.8.beta3.official.c51ff06e8` 编译并无头运行同一 Kotlin fixture。

在同一私有 `inline get() =` 的作者操作数位置执行两次真正远程调试，分别验证正常返回与异常传播。候选报告作者访问器帧和调用者确切行号。调用者恢复后局部值正确，外部 Kotlin 实例的 getter 同样执行但没有产生停点。两版具有相同的正常和异常结果。

支持范围限定为作者显式表达式体、私有同步实例 getter 和已有标量返回类型，继续沿用实际 dispatch receiver 与编译器 IR 返回目标等检查。调试器的检查读取仍由既有运行时门禁挡住，帧退出依旧由 finally 负责。公开 inline、内联 setter、块体内联 getter、委托及扩展 inline 访问器继续留在 P0-03。
