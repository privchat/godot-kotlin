# 2026-12-18 · Godot 4.8-stable 终端 Watch 与 macOS 导出

基线 `8a0b1cb3d` 加本目录所在提交的 ScriptDebugStack、KotlinScript 及两个调试驱动改动。使用官方引擎 `6b1d9928d`。日志在 [logs.zip](logs.zip)。

## 调试器

Debug 终端在三个停点逐项比对 65 个结果。中间版本的反例见 mutating-before.log，两次查看分别执行了修改计数的方法，恢复后计数为 15。修复后普通和安全调用都拒绝该 Kotlin 方法，恢复后正常调用计数为 5。引擎访问器专项五个停点，递归读取为零。其余八组覆盖占位符、容器键与局部变量。

支持简单标识符或位置参数起始的连续安全路径，最多 64 段属性或无参调用。空值短路，每段接收者求值一次。显式读属性仍可能运行 getter。未覆盖远程求值、任意 Kotlin 表达式或带参安全调用。

## 复核

在仓库根目录运行 `python3 -B dev.py build-release`，构建日志见 fix.log。对归档 final 下每个日志名运行 `python3 -B parity/debugger_<名称>.py --log <输出路径>`。导出调用为 `python3 -Bu -c 'import dev; dev.export_macos(); dev.export_macos(release=True)'`。

归档目录内执行 `shasum -a 256 -c SHA256SUMS` 和 `python3 -B verify.py` 可复查停点响应与导出清单。失败输入及拒绝测试会产生诊断，按场景核对 failures 和清理计数。未重跑八步全量或 C# 对照，未进行窗口及发行签名验收。

双档导出进程退出 0。Debug 和 Release 的预览与各 65 个包内场景通过，PCK 一致，库 UUID 不同。诊断行分别为 268、228，场景失败数与清理残留均为零。详见 [Debug](macos-export.json) 和 [Release](macos-release-export.json)。
