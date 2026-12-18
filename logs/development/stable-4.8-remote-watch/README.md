# 4.8-stable 远程 Watch · 2026-12-18

基于 7c3f34c97 的 Debug 绑定。官方普通版 6b1d9928d 的两个无头进程通过本机远程调试协议暂停 Kotlin 游戏。在仓库根运行以下命令，随后用本目录 verify.py 复核归档。

```sh
python3 -B parity/debugger_authored_conditions.py --case remote-string-watches --log binding/build/remote-watch/debug.log
```

同一行依次发送 19 个 evaluate 请求，逐次核对表达式后才发下一项，结束后按顺序核对 JSON 值和类型。英文和中文各 19 次，三次返回前各检查一次空值和一次计算结果，合计 44 次。空值跳过字符串调用。5 次停点，返回 121、111、121，实例存活数归零。旧用例 engine-call-fixed-float、authored-conditions 分别停 3、8 次，三组游戏和接收端均退出 0。

远程输入使用 Godot Expression 语法，如 text.substr(0, n)。英文 19 项与上一批官方 .NET Expression 归档逐值一致。没有运行 C# 远程会话，也未验证编辑器面板、终端 ?. 语法或远程调用副作用保护。未改产品二进制，未重复导出。
