# Godot 4.8-stable · 终端调试器字符串安全调用

2026-12-18，在 b8c044dbb 基础上修改 ScriptDebugStack。官方 6b1d9928d 普通版与 .NET 版，无窗口。

## 使用

在断点输入 `p note?.substr(0, times)` 查看前 times 个字符，或 `p $1?.substr(6, $2)?.to_upper()` 组合位置参数和无参调用。支持 substr、left、right、find、findn、rfind、rfindn、begins_with、ends_with、contains。参数可用整数、引号字符串、已捕获的局部值或局部位置参数。路径最多 64 段。接收者为空返回 <null>。带参路径不接收对象方法、任意求值、隐式成员实参或递归调用。显式读取接收者属性仍可能触发 getter。普通表达式沿用 Godot Expression 语义。

解析完整路径后再读取接收者，每段仅求值一次。参数槽重新编号，原始局部值不经字符串拼接。真实终端 3 个断点核对 104 个响应，包含 64 与 65 段边界、转义字符、引号内的 ?. 和逗号、无效位置参数及副作用方法。恢复后计数 5，访问器轨迹未改变。共跑 11 组终端测试，独立访问器测试递归读取为零。

.NET 参考进程用 Godot.Expression 在相同输入下计算 19 个有效字符串表达式，输出与终端相符。C# 参考不包含远程调试器、Kotlin 安全调用语法或无效输入。远程 Watch、通用对象和复合实参仍待验。

## 复跑

从根目录运行 python3 -B dev.py build。按 logs.zip 内 final 下每个日志名调用 python3 -B parity/debugger_名称.py --log 输出文件，再运行 python3 -B parity/debugger_string_reference.py 输出目录。运行 python3 -B dev.py build-release，再执行以下命令。

```sh
python3 -Bu -c 'import dev; dev.export_macos(); dev.export_macos(release=True)'
python3 -B logs/development/stable-4.8-watch-arguments/verify.py
```

两档均运行预览和 65 个包内场景，PCK 一致，动态库 UUID 不同。失败计数和清理残留均为零。本轮未跑完整 CI 或原生窗口。
