# Godot 4.8-stable · 对象实参与算术续行

基线 3cef7a221，官方 6b1d9928d，macOS arm64，真实无头远程调试器。

旧版 obj-before 的 PrivateRequired 返回 10:vvvvv，但没有运算栈。第一版 obj-after 已进入 plusAssign，调用者却指向第 29 行，实际构造参数在 30 行。终版对算术和赋值的构造调用使用 IR 起点、词法位置和解析后的运算符共同确定续行。

仅对脚本内普通 final、非泛型、直接继承 Any 的顶层私有或 internal 类开放。调试参数显示静态类型标签或真正的 null，帧里不保存原对象，不展开字段。测试将 equals、hashCode、toString 和无关 getter 设为抛错。比较运算的旧占位行为保持不变。

- obj-final 覆盖五种就地复合赋值、普通与内联实现、私有与 internal、可空与非空参数，检查 60 个停点。
- obj-write-final 覆盖六种数值载荷的普通对象及五种算术运算，逐项走局部、属性、三下标写回，核对 240 个停点、执行次序和调用者标量。

在项目根目录执行

```sh
python3 -B parity/debugger_object_assignments.py "$(mktemp -d)"
python3 -B parity/debugger_object_writebacks.py "$(mktemp -d)"
python3 -B logs/development/stable-4.8-object-operands/verify.py
```

旧版复现使用第一条命令追加 `--case PrivateRequired`。本轮不包含全量八步、C# 对照或真实窗口与 GPU 回归。仅有共享桌面，签名、公证和 Actions 所需条件见[环境记录](../stable-4.8-multi-writeback/README.md)。

主工程 dev.py build、23 个调试用例、dev.py export-macos 和 export-macos-release 均退出 0。双档各 65 个场景通过，清理计数为零，PCK 摘要一致，绑定库 UUID 不同。
