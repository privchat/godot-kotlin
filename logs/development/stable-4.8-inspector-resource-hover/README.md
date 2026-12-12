# Godot 4.8-stable Inspector 资源悬停

使用锁定的 Godot 源码 `6b1d9928d` 与相同的后台窗口补丁，配对运行未修复版和修复版。测试在真实 Inspector 中编辑 Kotlin `Loadout.item`，将从磁盘重载的两个 `KotlinItem` 通过 Inspector 属性变更入口依次赋值，再清空。路径和 `KotlinItem` 类型名均取自实际显示的原生 TooltipLabel。截图来自对应原生提示窗口。

| 交互 | 未修复版 | 可选修复版 |
|---|---|---|
| 悬停已赋值的资源 | 正确显示路径和 Kotlin 类型 | 正确显示路径和 Kotlin 类型 |
| 指针停在原处时替换资源 | 属性值已更新，提示仍显示旧路径 | 旧提示关闭，新提示显示新路径 |
| 移出后重新悬停 | 显示新路径 | 显示新路径 |
| 指针停在原处时清空资源 | 属性值和选择器文本已清空，旧路径仍显示 | 旧资源提示关闭 |

[可选补丁](../../../patches/godot-4.8-stable/inspector-resource-tooltip-refresh.patch)在 Inspector 资源选择器的提示文本变化后，请 Viewport 刷新已显示且属于该按钮的提示。普通悬停触发和未打开的提示仍走原来的延迟逻辑。旧版只在下一次指针事件中复核悬停文本。

同一修复版还通过原生 Inspector 资源菜单、节点选择、Connections、CodeEdit 悬停和 FileSystem 悬停。由原生 Inspector 操作保存的场景在官方锁定引擎无头加载，Kotlin 接收器得到 `hits=5 calls=1`。所有后台窗口试验均记录应用未激活，前台应用和系统指针采样前后一致。

## 复跑

依照[后台窗口验收](../stable-4.8-native-pointer/README.md#复验)构建，并给验证版加用 Inspector 资源悬停补丁。使用不同日志目录分别执行：

```sh
python3 -B parity/macos_passive.py --engine /path/to/passive-godot \
  --case inspector-hover --logs /tmp/inspector-resource-hover
```

[配对测试和输入摘要](manifest.json) · [原始窗口帧和日志](raw-logs.zip)
