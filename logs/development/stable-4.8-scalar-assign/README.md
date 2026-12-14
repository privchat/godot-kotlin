# 2026-12-15 · 标量复合赋值断点

基线 ffc40aa53，官方 Godot 4.8-stable 6b1d9928d，macOS arm64。使用 [Kotlin/Native 调试脚本生成器](../../../parity/debugger_scalar_assignments.py)和官方远程调试协议。旧插件下 Int 五次运算都执行，结果为 5:vvvvv，调用栈停点为空。

识别规则改为复用调试器现有的标量类型检查，保留私有成员扩展、Unit 返回值、参数个数、IR 来源与接收者约束。Int、Long、Short、Byte、Float、Double、Boolean、Char、String 及对应可空类型均覆盖五种复合赋值。每种签名在普通和内联方法间交替，可空版本先传值再传 null。90 个声明、135 次调用、270 个声明与函数体停点。核对调用行、局部值、参数名存在性和副作用。Char 在调试协议中显示为字符串。没有覆盖任意对象、索引写回或 C# 调试器逐停点对照。

主工程构建后重新运行 15 个 Long 调试器用例，含异常、其他实例、显式调用和单步退出。dev.py export-macos 及 export-macos-release 各 65 场景退出 0，清理为零、回调平衡。两包 PCK 相同，动态库 UUID 不同。此轮未跑完整八步或新窗口。

在项目根执行 `python3 -B parity/debugger_scalar_assignments.py "$(mktemp -d)"` 可重建专项。离线执行 `python3 -B logs/development/stable-4.8-scalar-assign/verify.py` 可复算[归档](logs.zip)中的停点和双档结果。
