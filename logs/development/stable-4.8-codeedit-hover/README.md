# Godot 4.8-stable CodeEdit 窗口悬停

在 Apple M3 Max 的真实 Metal 编辑器窗口内，使用[后台窗口构建](../stable-4.8-native-pointer/README.md)把进程内指针送到 CodeEdit 中 `hoverTarget()` 的字形位置。由 Godot 的悬停计时器触发 Kotlin 源码解析。观察器记录测试未激活应用，前台应用和系统指针采样前后一致。

| 检查 | 实测 |
|---|---|
| 显示与移出 | 首次悬停显示 `HoverMembers.kt:2`。移出字形后隐藏，返回后再次显示。 |
| 依赖变化 | 在保持悬停时切换依赖文件的类型别名，等待文件系统扫描后旧提示消失。重新悬停显示第二个接收者的 `HoverMembers.kt:3`。 |
| 编辑保全 | 当前草稿和磁盘上的脚本保持原值。测试结束时恢复临时依赖内容。 |
| 正式版无头 | 依赖变更和打开的脚本改路径两种回归均通过，退出 0。 |
| 后台窗口与 Metal 回归 | 连同上一轮十项一并复跑。归档保留 MultiMesh 所用 API 探针中既有的负例诊断。 |

首轮后台工具使用独立用户目录时未继承 Kotlin/Native 工具缓存位置，脚本在运行上限内没有交付悬停结果。复验显式引用已有工具缓存，并继续使用独立的编辑器用户目录。原始首轮日志与复验均归档。实体指针的系统级事件仍需独立图形会话。

```sh
python3 -B parity/macos_passive.py --engine /path/to/godot/bin/godot.macos.editor.arm64 --logs /tmp/godot-codeedit-hover --case codeedit-hover
python3 -B parity/editor_hover_invalidation.py --mode filesystem --log-dir /tmp/godot-hover-filesystem
python3 -B parity/editor_hover_invalidation.py --mode repath --log-dir /tmp/godot-hover-repath
```

[结果清单](manifest.json) · [原始日志与应用渲染帧](raw-logs.zip)
