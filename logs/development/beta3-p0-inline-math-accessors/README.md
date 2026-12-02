# 私有内联数学属性的作者断点

官方 Godot 4.8-beta3 在 macOS arm64 无头运行。相同探针分别用原编译器插件和候选构建，覆盖私有内联 Vector2i 读写与可空 Color getter。探针比对属性栈和外层调用位置、setter 的原生 Vector2i 参数、成功写入与抛错后保留的数值、以及可空 getter 的返回。Getter 的第二行未设置断点，单步仍进入该行并显示正确的作者局部值。外部实例的读写成功运行但不进入当前脚本的调试帧。三个原标量测试与非内联数学成员扩展测试作为回归对照，其中包括 Node setter 的安全拒绝。

此次入口限定主线程、已验证脚本接收者、私有内联访问器和现有绑定中的不可变数学值。编译器继续要求可核验的源码位置、返回目标以及 setter 的 Unit 返回。

使用锁定输入运行 `dev.py setup --from <archives>` 与 `dev.py build`，通过 `parity/debugger_authored_conditions.py --case property-declared-inline-math-accessors --log <log>` 验证。

[实跑结果](result.json)
