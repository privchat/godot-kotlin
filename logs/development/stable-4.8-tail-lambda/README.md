# P0-01 · 编辑器显式跨行替换中的 lambda 和嵌套插值

2026-12-19，main 基线 7bf605223，macOS arm64，官方 4.8-stable 6b1d9928d 无头编辑器。沿用[调用与注释复验](../stable-4.8-tail-call/README.md)的命令，将输出目录 tail-call 换为 tail-lambda。复核归档用 python3 -B logs/development/stable-4.8-tail-lambda/verify.py。

普通脚本标签中从 player 后开始选中多行旧尾部，保留外层模板结束符。以下三类输入均替换为 playerName 并完整撤销。

- indexed 保留 listOf(actor)[0] 接收者，仅删除旧名称尾部和 map 调用。
- lambda 支持括号实参后的尾随 lambda、嵌套 lambda 和下标。
- interpolate 在 lambda 字符串内处理嵌套插值，表达式结束后恢复外层字符串扫描。

escape_scope 越过外层模板结束符和 open_string 字符串未闭合均保持原文及选区。仅验证被删除片段的结构，K2 对替换位置求候选。保留 4096 字符与 64 行上限，尾部内的三引号原始字符串仍拒绝。未覆盖原生窗口。
