# Godot 4.8-stable 内联下标与跨文件直接写回

macOS arm64，基线 d1451b81c，官方 6b1d9928d，真实远程调试协议，无头运行。

同文件将 get、set 同时声明为 inline 时，旧插件在 Long 减法写入前仍显示 observed=200。三个下标各执行一次并累计 111，读取回调加 2，右值加 1，故应为 314。修复在原有接收者、全部缓存下标及运算匹配成立时，允许 final、无方法类型参数、标量下标的内联访问器进入写回快照路径。在 set 前观察到 314，返回时为 316，执行轨迹 rcagzps。

跨文件另测两种无回调写入，容器持有脚本实例，直接修改其轨迹。普通版和内联版均应直接回到调用者返回行，两个访问器不再经回调修改 observed，因此预期 312。每组保留局部与属性对照。只验证调用栈、单步退出、调用者标量和副作用，未声称可在任意内联方法内部逐行暂停。

复现旧版时使用本批驱动在原插件上执行 inline 并追加 `--case minus_long`。复跑完整专项可执行

```sh
for mode in inline direct direct-inline; do
    python3 -B parity/debugger_board_modes.py "$mode" "$(mktemp -d)" || exit 1
done
python3 -B logs/development/stable-4.8-inline-index/verify.py
```

本批未重跑全量八步或 C# 对照。当前共享桌面未启动窗口。官方 headless 仅注册 dummy，不能充当 Metal 证据。签名、公证、远端 Actions 仍需[相应身份及权限](../stable-4.8-multi-writeback/README.md)。

三种布局共 90 组、660 个停点。主工程 dev.py build、19 个调试用例、dev.py export-macos 和 export-macos-release 均退出 0。各 65 场景通过，清理计数为零，PCK 摘要相同，绑定库 UUID 不同。
