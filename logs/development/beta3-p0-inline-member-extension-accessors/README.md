# P0-03 · Kotlin 私有标量 inline 成员扩展访问器

以 `16520791` 为基线，在 macOS arm64 使用锁定的官方 Godot `4.8.beta3.official.c51ff06e8` 编译并无头运行同一 Kotlin fixture。

`Long` 的块体 inline setter 与表达式 inline getter，以及 `String?` 空值与非空值的表达式 inline getter，分别在作者写出的实际行停住。栈显示确切的调用行，并在返回后恢复调用方的局部值。setter 的 `assigned = 31` 和 `shifted = 50` 与调用方同名 `assigned = 93` 隔离。外部 Kotlin 实例执行相同 inline 属性时没有停点，真实 Node 扩展接收者仍被拒绝，并由使用方释放。两版实际结果均为 `84:13:6:70:10:93`。

候选继续使用前置标量、私有、同步、作者源码和 IR 约束，帧归属只由真正的脚本 dispatch receiver 判断。其他对象接收者、公开或顶层 inline 访问器、委托访问器继续由 P0-03 跟踪。
