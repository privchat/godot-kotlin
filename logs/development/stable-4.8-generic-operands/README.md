# 4.8-stable 泛型对象运算实参

基线 556237d09，官方 6b1d9928d，macOS arm64，无头远程调试。旧插件的 PrivateRequired 完成五个赋值并返回 10:vvvvv，却没有运算栈。gen-before 与 gen-after 使用相同脚本。

编译器只在操作数位置接受脚本内顶层 final 普通泛型类，类型名来自声明，不推测运行期类型实参，不保留对象。可空参数用引用判空，不执行 equals、hashCode、toString 或无关 getter。结果类型与比较运算沿用原有限制。未覆盖方法自身声明类型参数的运算符。

- gen-after 覆盖私有类型嵌套 List<Long?>、internal 类型星投影、空值及普通和内联就地赋值。五种运算共 60 个停点。
- gen-write 覆盖六种数字类型参数与五种运算，局部、属性和三下标写回共 240 个停点，核对调用者恢复、操作顺序与实际结果。

在项目根目录复跑以下命令。使用旧插件复现时第一条追加 `--case PrivateRequired`。

```sh
python3 -B parity/debugger_generic_operands.py assignment "$(mktemp -d)"
python3 -B parity/debugger_generic_operands.py writeback "$(mktemp -d)"
python3 -B logs/development/stable-4.8-generic-operands/verify.py
```

本次不包含完整八步或 C# 对照。当前只有一个共享桌面，窗口和 GPU 不计入无头结果。签名、公证和远端 CI 所需条件见[环境记录](../stable-4.8-multi-writeback/README.md)。

主工程 dev.py build、23 个调试用例、dev.py export-macos 和 export-macos-release 均退出 0。双档各 65 个场景通过，清理计数为零，PCK 摘要一致，绑定库 UUID 不同。
