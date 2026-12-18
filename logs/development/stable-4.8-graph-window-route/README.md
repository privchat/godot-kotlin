# GraphEdit 原生窗口测试入口和画面校验

基线 a1e86da9b。共享桌面只运行了[启动保护和负例](checks.log)、[官方无头及本地 Metal 离屏复跑](runs.zip)。没有原生窗口结果。

在已确认的独立图形会话中，使用具备被动窗口及指针补丁的普通版和 .NET 版，运行以下命令。输出目录必须未占用。共享桌面禁止跳过保护。

```sh
b=binding/build/race-proof
python3 -B parity/graph-drag-targets/guard_window.py --engine "$b/engine/bin/godot.macos.editor.arm64" --mono "$b/engine/bin/godot.macos.editor.arm64.mono" --official-mono-app "$b/touch-net/Godot_mono.app" --logs "$b/guard-native"
```

窗口路径复用被动监视器，检查前台应用、指针、退出码、信号顺序及节点释放。两种语言、两种线程和两种渲染器各取 29 张图。吸附、空闲、移除目标、移除来源和禁用输入五种状态分别核对端口和线段，同状态图像应一致，不同状态必须可区分。

本轮执行以下三项。官方无保护组按已知缺陷核对，保护组无错误，节点释放通过。本地离屏 8 次 232 帧通过。历史帧逐图替换为空白或分别破坏四个端口及线段中点，1392 次异常全部拒绝。

```sh
python3 -B parity/graph-drag-targets/stock.py --app "$b/touch-net/Godot_mono.app" --logs "$b/graph-stock6"
python3 -B parity/touch_canvas.py --guard --bin "$b/engine/bin" --sdk "$b/touch-net/Godot_mono.app" --logs "$b/graph-guard3"
python3 -B parity/test_graph_guard_frames.py
```
