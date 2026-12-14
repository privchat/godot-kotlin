# 4.8-stable 跨文件算术写回

基线 `9a11bab80`，macOS arm64，官方引擎 `6b1d9928d`，无头远程调试器。

在上一版插件上，`internal` 类型的私有成员扩展减法返回值正确，但运算断点只显示调用者。归档 cross-before/recheck.log 用相同脚本、同一驱动和旧库复现。使用私有值类型和独立泛型容器的对照能进入运算体，跨文件 set 后首先停在调用方回调，不能套用同文件 setter 行号。对照原始记录在 cross-generic-before 中，仅作诊断。

修复仅将五种算术运算扩展至同一脚本模块里的顶层 internal、非空、非泛型、直接继承 Any 的普通 final 类。只采集标量实参，不采集返回对象。比较运算仍限制同文件私有类型。用以下命令分别验证把容器拆到 board.kt 和同时把值类型移到 board.kt 两种布局。

```sh
python3 -B parity/debugger_external_board.py "$(mktemp -d)"
python3 -B parity/debugger_external_board.py "$(mktemp -d)" --external-value
python3 -B logs/development/stable-4.8-cross-writeback/verify.py
```

每种布局六种数值参数乘五种运算。每组覆盖局部、属性、三下标，核对调用栈及返回点，三下标回调须在 mark=s 时显示 observed=314，返回 316，且轨迹为 rcagzps。未覆盖无回调的跨文件 setter、内联索引或跨语言栈。没有执行完整八步、C# 差异重测或窗口 GPU 测试。仅有共享桌面，[签名、公证、Actions 预检](../stable-4.8-multi-writeback/README.md)仍未满足。

主工程 dev.py build、19 个调试用例、dev.py export-macos 和 export-macos-release 均退出 0。双档各 65 场景通过，清理计数为零，PCK 摘要相同，绑定库 UUID 不同。
