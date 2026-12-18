# GraphEdit 拖线的离屏 Metal 对照

基于 a2fe3e93c，使用同一台 Apple M3 Max 和 [触控批次的本地补丁引擎](../stable-4.8-touch-metal/README.md)，含 GraphEdit 目标刷新修正。通过 Viewport.push_input 注入事件，强制绘制后读取根视口。未验证官方未修改版本、系统鼠标路由或原生窗口。

从仓库根目录运行，输出目录须未占用。

```sh
b=binding/build/race-proof
python3 parity/touch_canvas.py --graph --bin "$b/engine/bin" --sdk "$b/touch-net/Godot_mono.app" --logs "$b/graph-off1"
```

[原始记录](runs.zip) 含构建日志、进程命令、退出码、图像和 report.json。Kotlin/Native 与 C# × Mobile 和 Forward+ × safe 和 separate 共 8 次退出 0。正反向连线、目标移除、禁用、滚动、释放点、替换、回调中修改类型或规则、反向改名、恢复和图节点释放均通过。吸附及移除后各 8 张 468×250 PNG 同状态哈希一致，两个状态间有 9848 个像素的灰度化绝对差非零。
