# P0-03 · Watch 字符串方法实参校验

2026-12-18，macOS arm64，官方 Godot 4.8-stable 6b1d9928d。基线 faeb71e28 加本批修改，保留工作区原有 debug_store.kt 空白差异。

旧版终端探针退出 1。错误参数触发了 15 次 getter 读取，预期仅 6 次，游戏进程本身退出 0。修复后先检查查询串、局部变量和 Int32 索引，再访问接收者，空接收者也不能掩盖错误。终端 11 组通过，字符串专项 3 个停点共 213 条响应，getter 读取 6 次。远程 16 组共 126 个停点，remote-string-sums 的 84 次求值中前 39 个有效结果与官方 .NET Expression 一致。拒绝路径的 getter 次数仅由终端验证。未运行全量 CI、桌面交互或外部 C# IDE。

## 复核

在仓库根目录执行 `python3 -B logs/development/stable-4.8-watch-types/verify.py`。logs.zip 中 baseline 为修复前记录，final 为终端日志，stops 和 remote 为远程日志，managed2 为官方 .NET 对照。终端按 final 中日志名选择 debugger_ 对应脚本，远程按 stops 中用例名替换 --case。主要命令如下，OUT 指向可写的日志目录。

```sh
python3 -Bu -c 'import dev; dev.build()'
python3 -B parity/debugger_string_watches.py --log "$OUT/string_watches.log"
python3 -B parity/debugger_string_reference.py "$OUT/managed2"
python3 -B parity/debugger_authored_conditions.py --case remote-string-sums --log "$OUT/remote.log"
python3 -Bu -c 'import dev; dev.build(release=True); dev.export_macos(); dev.export_macos(release=True); dev.export_macos()'
```

构建和导出链退出 0。Debug 和 Release 各跑 65 个场景，失败及清理残留均为零，PCK 哈希一致，绑定库 UUID 不同。
