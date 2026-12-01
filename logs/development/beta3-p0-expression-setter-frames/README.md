# P0-03 · 表达式 setter 的独立调试帧

官方 Godot `4.8.beta3.official.c51ff06e8`（macOS arm64）在同一 Kotlin fixture 上对照 `50c865c1` 和候选实现。使用 `deployDebugMacos` 来源构建及 `parity/debugger_authored_conditions.py --case property-expression-setter` 的真实无头远程调试。工具锁、引擎、构建产物和测试日志的 SHA-256 见 `result.json`。

- 基线脚本完成，游戏和接收器退出码均为 0，fixture 返回 `23:7:4`。只有调用方停点，缺续行和同一行 setter 的独立帧，探针退出码为 1。
- 候选版命中两个 setter 帧及恢复后的调用方帧。完整栈同时核对 setter 的作者行和调用方赋值行。两次 setter 停点隐藏调用方局部值，返回后恢复两个局部值。外部 Kotlin 接收者执行同一 setter 但没有新增停点，两个 setter 停点的赋值前成员值分别为 `0` 和 `2`，最终为 `23`。游戏、接收器、探针退出码均为 0。
- 另外复验同一行和续行 getter、访问器内部内联与控制转移、公开和私有独立访问器帧、脱离原调用的存储 lambda 快照。

本证据覆盖 Kotlin 源码直接声明的同步实例 `set(identifier) =` 及其入口行。当前帧仍不显示 setter 形参。其他接收者、委托、内联访问器和内部尚未覆盖的 IR 形态继续由 P0-03 跟踪。
