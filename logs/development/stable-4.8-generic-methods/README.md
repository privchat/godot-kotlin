# Godot 4.8-stable · 泛型运算符方法

基线 4f995a7cb，官方 6b1d9928d，macOS arm64，无头远程调试。旧插件执行 PrivateRequired 返回 10:vvvvv，但在五个运算方法上均未产生断点栈。gm-before 和 gm-final 的输入逐字节相同。

方法声明的每个类型参数必须直接出现在已验证的脚本类操作数类型参数列表中，例如 `operator fun <T> Cell.plusAssign(value: Delta<T>)`。只显示外层类型或空值，不读取载荷。保留对 reified、直接传入未约束 T、非算术泛型方法的限制。

- gm-final 检查内部及私有类、普通和内联就地赋值、嵌套列表和可空实参。五种运算共 60 个停点。
- gm-write 对 `<T : Number>` 用六种数字分别验证五种运算的局部、属性和三下标写回。240 个停点检查调用者位置、写入前后标量与求值顺序。

在项目根目录复跑，旧插件反例在第一条命令后追加 `--case PrivateRequired`。

```sh
python3 -B parity/debugger_generic_methods.py assignment "$(mktemp -d)"
python3 -B parity/debugger_generic_methods.py writeback "$(mktemp -d)"
python3 -B logs/development/stable-4.8-generic-methods/verify.py
```

本轮没有复跑完整八步或 C# 对照。仅有一个共享桌面，未启动真实窗口，未作 GPU 通过判定。签名、公证和远端 CI 所需条件见[环境记录](../stable-4.8-multi-writeback/README.md)。

主工程 dev.py build、23 个调试用例、dev.py export-macos 和 export-macos-release 均退出 0。双档各 65 个场景通过，清理计数为零，PCK 摘要一致，绑定库 UUID 不同。
