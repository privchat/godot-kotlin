# Godot 4.8-stable GridMap 自定义替换

[可选引擎补丁](../../../patches/godot-4.8-stable/gridmap-cell-replacements.patch)给内置 GridMap 编辑器增加按 ID 注册和注销的原生菜单。插件传入标签与无参 Callable。菜单使用当前 GridMap 和选区，清除选区会关闭并禁用菜单，失效回调在菜单打开时清除。注册调用只能在编辑器主线程执行。

Kotlin 可用 `registerGridMapCellReplacement(id, label, callback)` 注册，并通过 `unregisterGridMapCellReplacement(id)` 注销。回调可以复用已有的 `replaceSelectedGridMapCells` 事务。插件卸载时先注销，再释放自己的 Callable。未修改的官方编辑器安全拒绝注册，已有程序化替换仍可用。

| 流程 | 实测 |
|---|---|
| 注册与原生菜单 | 重名和空标签被拒绝。进程内指针打开真正的原生菜单，菜单只列出有效回调。 |
| 替换事务 | 两个匹配格替换为稀疏 ID 7 并设置新朝向。原本已匹配目标的兄弟格及选区外格子保留，撤销和重做还原相应状态。 |
| Metal | 正交摄像机读取同一 GridMap 世界的像素。红蓝像素计数从 512／256 变为 256／512，撤销和重做分别回到原计数。 |
| 生命周期 | 选区清除时打开的菜单关闭，已释放的插件回调从菜单移除。最后一个回调失效时菜单也会关闭。Kotlin 回调和实例清理账本归零。 |
| 回归 | 同一引擎构建通过十二项后台窗口与 Metal 检查。另以修正后的启动顺序重验了 CodeEdit 悬停。 |

运行过程未观察到测试应用激活。一轮的前台和指针采样保持一致，其他轮次的采样变化已保留。初次窗口验收发现，只有 Inspector 在编辑 GridMap 时，延迟的编辑器选区更新可能清空格子选区。驱动将 GridMap 加入正式场景选区后再点击，保留了两条路径的日志。CodeEdit 复验先完成初次扫描，再打开脚本并触发悬停。实体鼠标及系统级输入待独立会话实测。

在锁定的 4.8-stable 源码上应用[后台编辑器补丁](../stable-4.8-native-pointer/README.md)及本页 GridMap 补丁。构建编辑器并部署 Kotlin Debug 绑定，然后运行：

```sh
python3 -B parity/gridmap_cell_replacements.py --engine /path/to/godot/bin/godot.macos.editor.arm64 --logs /tmp/gridmap-replacements
```

[结果与输入哈希](manifest.json) · [原始日志与 Metal 帧](raw-logs.zip)
