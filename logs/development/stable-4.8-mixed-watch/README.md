# P0-03 · Watch 计算浮点索引

基线 e7748efda，2026-12-19，官方 Godot 4.8-stable 6b1d9928d macOS arm64。保留已有 debug_store.kt 空白修改。

在终端暂停帧上输入 `p label?.substr(int(weight - 1.0), int(weight + amount))`。当 label 为 abcdef、Float 参数 weight 为 2.75、Long 局部 amount 为 2 时得到 bcde。整数除法仍按整数运算。在 int(...) 中，涉及浮点的加减乘除使用 Double，最后向零截断。仅支持简单十进制小数及已捕获数值，保持各步 Int32 范围、256 字符、64 项、16 层限制。拒绝非有限、浮点取余、隐式浮点索引、零除数及任意嵌套用户调用。只有安全访问字符串索引走该解析器，不改变游戏代码计算或任意对象求值。

官方 Kotlin 终端 11 组回归，字符串 Watch 三个断点、252 个响应。15 类非法表达式分别放在有访问器与空接收者的调用上，核对 getter 与 hits 未增加。另有一个实际 Float 入参断点的 8 个响应。官方 .NET 以 Godot.Expression 核对 47 个合法结果，含 8 个新增样例。远程调试的 16 组 126 个停点包含英语、中文及空值分支，远程使用 Godot 表达式语法，未将其计作终端安全路径或 C# IDE 实测。

在仓库根用 python3 -B logs/development/stable-4.8-mixed-watch/verify.py 回放。实跑命令如下，NAME 和 CASE 对应 logs.zip 的 final 和 stops 目录文件名，去掉 .log。

```sh
b=binding/build/mixed-watch
mkdir -p "$b/final" "$b/stops"
python3 -Bu -c 'import dev; dev.build()'
python3 -B parity/debugger_string_reference.py "$b/managed"
python3 -B parity/debugger_mixed_indices.py --log "$b/live.log"
python3 -B parity/debugger_NAME.py --log "$b/final/NAME.log"
python3 -B parity/debugger_authored_conditions.py --case remote-string-mixed --log "$b/remote.log"
python3 -B parity/debugger_authored_conditions.py --case CASE --log "$b/stops/CASE.log"
python3 -Bu -c 'import dev; dev.build(release=True); dev.export_macos(); dev.export_macos(release=True); dev.export_macos()'
```

首轮 Debug 仍见旧 Release 摘要，故在 Release 后再导出 Debug。最终双档各 65 场景通过，PCK 一致且 UUID 交叉匹配。未运行全量 CI、原生窗口或 GPU 回归。
