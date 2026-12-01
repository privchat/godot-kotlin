# P0-03 · Kotlin 显式私有 inline setter

以 `9571310e` 为基线，在 macOS arm64 上使用锁定的官方 Godot `4.8.beta3.official.c51ff06e8` 编译并无头运行同一 Kotlin fixture。

候选在作者写出的 `inline set(assigned) =` 操作数中，对正常和异常两次调用报告独立帧、准确调用者行和形参 `assigned = 31`。返回或捕获异常后，调用者恢复其同名 `assigned = 81`。外部 Kotlin 实例执行同一 setter，没有增添停点。实际 Node 作为另一个内联 setter 的对象入参时，方法执行并由原拥有者释放，探针不报告该 setter 帧。两版正常和异常结果一致。

新增范围限已有标量值类型的显式表达式体、私有同步实例 setter。分支保留真实 dispatch receiver、作者源码、IR 形状、安全快照、调试检查抑制及 finally 清理。非标量入参、公开或块体 inline accessors、委托和 inline 扩展属性仍由 P0-03 跟踪。
