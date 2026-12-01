# 可空顶层扩展属性的调试栈

在 macOS arm64 使用锁定的官方 Godot 4.8-beta3（`c51ff06e8`）启动真实无头游戏和远程调试接收进程，以同一个 Kotlin 脚本和同一组断点对照。对照编译只加入验收脚本。在仍有脚本活动引擎帧时，候选对指向当前脚本实例的可空接收者显示 getter、setter 独立的作者栈帧，记录 setter 的 `int` 类型参数 `8`，之后恢复调用者的 `callerLocal=71`。异实例和空值均正常执行 Kotlin 表达式与副作用，保持调用者栈。非空顶层、成员扩展和 Node 参数作为控制。

用 `python3 -u dev.py build` 构建两版，再用 `python3 -u parity/debugger_authored_conditions.py --case property-top-level-extension-accessors --log /tmp/nullable-accessor-engine.log` 执行。候选另跑 `property-member-extension-accessors` 和 `property-node-setter-arguments`。退出码、调用栈、源码与产物摘要见 `result.json`，同目录保存原始引擎与接收记录。

首轮用返回表达式第二行作为调用者断点时，基线只停在两条非空访问器。单独保留 `before-multiline-final-line*.log`。正式对照的两版均使用同一返回表达式第一行，检查调用者局部值恢复。第二行的断点仍待独立复现和验收。
