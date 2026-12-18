# 4.8-stable · 双语持久信号与二进制场景

基线 b63f624f9。官方 macOS 4.8.stable.official 和 mono.official（6b1d9928d），使用当前 Kotlin Debug 绑定并编译 C# 夹具。从仓库根目录执行 `python3 -Bu parity/signal-transfer/run.py binding/build/new-signal-run`，需要已有官方 .NET 对照工程和空输出路径。证据目录运行 `python3 -B verify.py` 与 `shasum -a 256 -c SHA256SUMS`。

两次保存、八次读取退出 0。Kotlin 和 C# 各写入文本与二进制场景，再分别交给两端加载。文本跨语言沿用脚本路径替换。二进制跨语言保留 .scn 字节不变，在独立进程核对两个依赖和一个整数参数的事件与方法签名，用 Resource.take_over_path 临时映射到目标脚本。实例化后核对实际脚本对象。仅用于这两份已知夹具，不支持任意资源自动迁移，不应在共享编辑器进程接管路径。两个方向各有缺少映射和接收脚本错误的拒绝对照，共四次退出 1，未进入场景。

每次读取三轮，分别确认中文属性、四条连接、两条单次连接自动移除、余下两条显式断开、延迟事件隔离及 45 个实例 ID 失效。两端 kotlin_pinged 与 kotlin_on_ping 的参数名 amount，提示 0。Kotlin 总连接数 4→2→0，C# 为 5→3→1，多出一条非持久连接，业务回调计数相同。首跑 initial.log 未计入实例化时附加的 CONNECT_INHERITED。核对 4.8 的 scene/resources/packed_scene.cpp 与 core/object/object.h 后，分别精确检查保存前标志和实例化后增加 32 的标志。未测托管 GC 时机、编辑器操作或发布包。
