# 4.8-stable · Watch 字符串索引计算

2026-12-18，基线 54f31358c。终端断点可输入 `p note?.substr((times - 1) * 2, times)`，局部值为 local-note 和 4 时返回 note。位置参数示例为 `p note?.substr(2 * ($2 - 1), $2)?.to_upper()`。保留单个字符串、整数和局部槽的原路径。新算式仅接受十进制整数、已捕获的整数局部或位置参数、括号、一元负号及加减乘除取余。除法向零取整。每步必须在 Int32 范围内，外侧空白去除后最多 256 字符、64 次表达式解析、16 层递归。拒绝未经授权的成员读取、嵌套函数、除零和溢出。先验证完整路径再读取接收者，显式访问接收者仍可调用其 getter。

官方 6b1d9928d 无头运行。11 组终端回归，字符串专项 3 个断点 141 个响应。包含非法后续方法、访问器轨迹、算术边界、空接收者及位置参数。16 组远程调试共 126 次停点，覆盖条件、复合赋值、调用单步、内联访问器、嵌套 setter 和变量可见性。远程字符串专项分别在英文和中文上用 Godot Expression 求值 27 次，再执行 6 次空值和返回值检查。官方 .NET Expression 对照英文 27 个合法查询，与终端和远程结果一致。远程协议没有使用 Kotlin 的 ?. 语法。未验证实际编辑器 Watch 面板或 C# 调试器 UI。

## 复跑

从项目根目录运行，OUT 指新目录。logs.zip 的 final 和 stops 内每个 .log 的文件名去掉扩展名即下列 NAME 与 CASE。

```sh
python3 -Bu dev.py build
python3 -B parity/debugger_string_reference.py "$OUT/managed"
python3 -B parity/debugger_NAME.py --log "$OUT/final/NAME.log"
python3 -B parity/debugger_authored_conditions.py --case remote-string-watches --log "$OUT/debug.log"
python3 -B parity/debugger_authored_conditions.py --case CASE --log "$OUT/stops/CASE.log"
python3 -Bu -c 'import dev; dev.build(release=True); dev.export_macos(); dev.export_macos(release=True)'
python3 -B logs/development/stable-4.8-watch-index/verify.py
```

首次 Debug 导出时旧 Release 清单已过期。Release 完成后再执行一次 `python3 -Bu -c 'import dev; dev.export_macos()'`。最终双档交叉核验已执行，PCK 相同，绑定 UUID 彼此对应且不同。每档预览与 65 个包内场景通过，清理计数为零。未跑全量 CI。工作区已有 debug_store.kt 空白差异参与本机编译，未随本次提交。
