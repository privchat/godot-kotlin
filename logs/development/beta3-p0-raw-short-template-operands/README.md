# 原始多行字符串的短插值断点

Godot 4.8.beta3 官方 macOS arm64 引擎无头运行游戏进程和远程调试接收进程。基线与候选均包含相同的 Kotlin 场景和调试探针。基线保留原编译器插件，候选记录 `$identifier` 的作者位置。基线遗漏第一个短插值。候选在第一个短插值、短插值和有括号插值共行、普通单行字符串各停一次。两次调用分别检查未执行和执行分支的返回值。单步探针只给第一处和普通字符串设置断点，从第一处单步仍停到未设置断点的第二个短插值。日志保留停点局部值、退出码和实例清理计数。

先通过锁定归档执行 `dev.py setup --from <archives>`，再运行 `dev.py build` 部署原生插件。通过 `parity/debugger_authored_conditions.py --case raw-short-template-operands` 连接真实 Godot 调试入口。使用同一探针脚本运行现有的原始字符串有括号表达式、结构化插值和字符串拼接对照。从仓库根目录运行 `python3 step-repro.py <log>` 可复现单步结果。Kotlin/Native 2.4.21 的 IR 见证保留短插值引用的源码行和偏移。

[实跑结果](result.json)
