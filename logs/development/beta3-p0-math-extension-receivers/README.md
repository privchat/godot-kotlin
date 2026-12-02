# Godot 数学值接收者的成员扩展属性调试

官方 Godot 4.8-beta3 macOS arm64 无头远程调试。相同脚本、断点和调用参数分别验证基线和候选。用 Vector2i 成员扩展读写偏移与 Color 可空成员扩展读取 Alpha，同时观察独立访问器栈、调用方、写入参数、`this` 原生 Variant 以及退出后的局部变量。Getter 的后一行没有断点，使用单步到达并确认临时局部值。外部实例的同名调用不会出现在当前栈，节点和内联接收者限制仍按旧门禁处理。

范围为现有绑定中已知不可变数学类型上的非内联、非挂起成员扩展 getter 和 setter。扩展值仅作为快照提供，访问器帧仍归当前引擎调用中的同一个脚本实例，新增入口限定主线程。

用锁定归档运行 `dev.py setup --from <archives>` 与 `dev.py build`。通过 `parity/debugger_authored_conditions.py --case property-value-member-extensions --log <log>` 复验。

[实跑结果](result.json)
