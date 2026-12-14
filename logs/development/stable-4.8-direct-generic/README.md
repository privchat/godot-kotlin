# Godot 4.8-stable · 直接泛型实参与 reified 运算符

基线 eb17425a6，macOS arm64，官方 6b1d9928d 无头远程调试。旧版 PrivateRequired 的五个运算执行完毕，返回 10:vvvvv，调试栈却为空。dg-before 和 dg-final 的脚本逐字节相同。

直接操作数必须来自方法自身的唯一类型参数。普通脚本类包装的类型参数继续按外层类处理。仅在调试开启时对已求值实参生成快照，保留空值、布尔、字符、字符串、有符号整数及浮点数，其他对象转为类名标签。调试帧不持有原对象。未展开泛型对象字段。

- dg-final 用直接 T、T? 和脚本类型包装的 T，覆盖普通及 inline reified 就地赋值。核对 60 个停点的运算声明、单步、调用者续行、类型标签和空值。测试对象的格式化、比较、哈希及无关 getter 均会抛错。
- dg-write 用五个共享的 T : Number 运算方法，分别传入六种数值，覆盖局部、属性和三下标写回。240 个停点检查运算栈、数值类型、求值顺序及恢复后的标量。

在根目录执行下列命令，旧版反例使用第一条命令追加 `--case PrivateRequired`。

```sh
python3 -B parity/debugger_direct_generic.py assignment "$(mktemp -d)"
python3 -B parity/debugger_direct_generic.py writeback "$(mktemp -d)"
python3 -B logs/development/stable-4.8-direct-generic/verify.py
```

未复跑完整八步或 C# 对照。只有共享桌面，未启动真实窗口，未将无头测试算作 GPU 验收。签名、公证与 Actions 需要的条件见[环境记录](../stable-4.8-multi-writeback/README.md)。

主工程 dev.py build、23 个调试用例、dev.py export-macos 和 export-macos-release 均退出 0。两档各 65 个场景通过，清理计数为零，PCK 摘要一致，绑定库 UUID 不同。
