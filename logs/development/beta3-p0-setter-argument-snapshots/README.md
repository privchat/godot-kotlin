# P0-03 · Kotlin setter 形参快照

官方 Godot `4.8.beta3.official.c51ff06e8`（macOS arm64）以同一 Kotlin fixture 对比 `ce019835` 和候选实现。两版均使用 `deployDebugMacos`，探针以 `parity/debugger_authored_conditions.py --case property-setter-arguments` 驱动本机隔离测试项目的真实无头远程调试。锁文件、引擎、运行产物及日志的校验值见 `result.json`。

同步实例 setter 的独立帧以 Kotlin 作者命名保留受支持的标量形参。在产生入口断点前建立快照，后续块体语句的局部值更新可与形参同时显示。空值在远程变量表中仍保留变量名。只有当前脚本接收者可建立新帧，返回调用方后恢复其同名局部值。基线缺目标形参，实际计算结果始终为 `7962:80:45`。

验收覆盖续行表达式 setter 的 `assignedValue`、块体 setter 的 `newAmount`（传入 `null` 和 `6`），调用方同名值 `80`，拒绝快照 `List<Long>` 形参和外部 Kotlin 接收者的停点，以及诊断时不重复显示变量。其他访问器形态与非标量 Kotlin 参数继续由 P0-03 跟踪。
