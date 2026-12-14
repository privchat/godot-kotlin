# 2026-12-15 · 调试器复合赋值写回

基线 28c0d2c8c，官方 Godot 4.8-stable 6b1d9928d 无头远程调试器，macOS arm64。旧插件在 Long 减法的三条路径均返回正确结果，却在运算体停点只显示调用者。加法对照通过。见 [归档](logs.zip) 中 write-before。

修复将私有值类型成员扩展的二元运算和复合赋值分别映射到对应的 Kotlin IR 来源。索引写回只在同文件同所有者的 get/set、同一缓存接收者和下标、明确的续行右值及对应运算得到确认时刷新标量快照。没有重复调用 getter、运算或 setter。

[专项生成器](../../../parity/debugger_value_writebacks.py)从主项目的真实脚本提取局部、属性和单索引写回。Long、Int、Float、Double、Byte、Short 分别覆盖加减乘除余。30 组 90 条路径共 240 次停点，核对运算帧、调用行、实参、退出后局部值和副作用次数。索引先取行号、读取、求右值、运算、写回，轨迹 rgzps，写入前 observed 为 204，返回时为 206。另跑主工程原有 19 个运算调试用例及双档各 65 个包内场景，均通过。

执行 `python3 -B parity/debugger_value_writebacks.py "$(mktemp -d)"` 可重建专项。执行 `python3 -B logs/development/stable-4.8-value-writeback/verify.py` 可离线核对归档。本次未覆盖多索引、内联索引访问器、对象参数或跨语言栈，未重跑完整八步和可见窗口。
