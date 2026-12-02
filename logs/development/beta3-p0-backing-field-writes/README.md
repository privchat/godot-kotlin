# 自定义 setter 的 backing field 续行

官方 Godot 4.8-beta3 macOS arm64 无头运行游戏和远程调试。相同探针分别使用原编译器插件与候选。直接写 `field =` 的右侧分别为函数调用、条件和带 finally 的 try。在条件赋值行执行单步，基线跳过真正的 if 行并进入已选分支。候选在未设置断点的 if 行停住，函数和 try 右侧的断点也生效。暂停时验证访问器栈、调用方、参数和局部值、写入前的字段内容与副作用顺序。两种分支、异常后的 finally 状态、同一实例恢复及异实例抑制均通过。

编译器验证 Kotlin/Native IR 的直接赋值来源、setter 及字段绑定、同一分派接收者与源码的 `field =` 词元；每个停点仍受原有访问器帧门禁约束。Kotlin/Native 2.4.21 IR 见证记录三种跨行位置、同一行与 `+=` 的不同形态。

用锁定归档执行 `dev.py setup --from <archives>` 与 `dev.py build`，运行 `parity/debugger_authored_conditions.py --case property-backing-field-writes --log <log>`。对照验证原访问器跳转、内联、数学属性与普通结构化写入。

[实跑结果](result.json)
