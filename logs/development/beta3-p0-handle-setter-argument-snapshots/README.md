# P0-03 · StringName、NodePath 和 RID 形参

固定官方 Godot `4.8.beta3.official.c51ff06e8`（macOS arm64），把同一个新增 Kotlin fixture 分别用 `69d81ba3` 和候选编译。两个二进制以真实 Godot 无头远程调试核对同一组作者位置、调用方和运行结果。

- 非 ASCII `StringName`、含子名的绝对 `NodePath` 和路径参数的 `null`保持实际 Variant 类型及值。
- 游戏从 PhysicsServer2D 分配真实圆形。调试器收到的非零 RID 与游戏分配记录的十进制 ID 逐字相同。恢复后游戏读到半径 11，继续改为 13 并读回。原调用方在 `finally` 释放同一个 RID，进程退出没有 RID 泄漏报告。另验无效 RID(0) 保持 RID 类型。
- 外部 Kotlin 接收者执行相同 setter 而没有额外停点。调用方同名字符串完整恢复。

实跑日志、原生门禁、退出码、版本和校验值见 `result.json`。真实引擎对象、资源对象、Callable、Signal、活容器及其他尚未验收的访问器形态仍由 P0-03 跟踪。
