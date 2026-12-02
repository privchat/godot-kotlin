# 后备字段的复合运算断点与单步

官方 Godot 4.8-beta3 在 macOS arm64 以游戏和远程调试进程无头运行。探针覆盖属性自身 setter 中后备字段的 `+=`、`-=`、`*=`、`/=`、`%=` 写回以及自定义 `plusAssign` 原地变更，验证跨行括号入口的停点和访问器栈。管控用例检查分支、try/finally、除法右侧抛出时保持原字段、RHS 与原地运算各执行一次，以及同实例当前栈和其他实例调用拒绝。两种执行路径都从除法赋值行单步进入未设断点的括号位置，并验证暂停时的字段状态、副作用前缀和最终值。

Kotlin/Native 2.4.21 源码位置见证明区分数值写回的外层字段赋值与只保留调用的原地变更。编译器用同一 setter、绑定字段、分派接收者和精确源词元核验后，把停点放在已解析运算的右实参前。原接收者读取、右侧求值、原地运算及可能的字段写回顺序保持一致。

从锁定归档执行 `dev.py setup --from <archives>` 和 `dev.py build`，运行 `parity/debugger_authored_conditions.py --case property-backing-field-compounds --log <log>`。另有普通后备字段、属性运算、索引运算与结构化算术对照。

[实跑结果](result.json)
