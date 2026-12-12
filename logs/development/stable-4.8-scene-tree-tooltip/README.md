# Godot 4.8-stable 场景树节点提示

锁定源码的后台 Metal 编辑器打开真实场景树，用进程内鼠标事件悬停节点。修复前，节点描述已写入正确的 Tree 行，弹出的原生提示仍显示旧描述。连续编辑两个节点时，旧构建还复现了先修改的那一行没有更新。修复后，指针保持在原位，提示窗口换成最新描述。

| 路径 | 实测结果 |
|---|---|
| 原生提示 | 可见、独立于编辑器窗口、无焦点。原文、更新文案、连续编辑后的最终文案均有真正的提示窗口截图。 |
| 连续编辑 | 同一节点的两次改动取最后一次，同一批的另一行也更新。 |
| 删除节点 | 延迟刷新期间删除节点，旧提示消失，另一行及其描述保留。 |
| 切换场景 | 旧场景存在待刷新描述时打开另一个场景，旧提示不会带入新标签。 |

修复将待更新节点按实例 ID 记录，定时器到点后重新查当前场景树的行。描述刷新与场景树重建完成后，沿已有 Viewport 接口刷新可见提示。两次正式对照均记录编辑器未激活，前台应用和物理指针未变。修复前构建与修复后构建都已应用资源提示补丁。

## 复跑

在同一 4.8-stable 源码和被动窗口构建上先应用[资源提示补丁](../../../patches/godot-4.8-stable/inspector-resource-tooltip-refresh.patch)，保留这份对照二进制。再叠加[场景树补丁](../../../patches/godot-4.8-stable/scene-tree-tooltip-refresh.patch)构建修复版。

```sh
python3 -B parity/scene-tree-tooltip/run.py \
  --before /path/to/passive-inspector-engine \
  --after /path/to/passive-scene-tree-engine \
  --logs /tmp/godot-scene-tree-tooltip
```

[两次原生窗口验收清单](result.json)

## 相邻入口和官方双档

同一修复构建的 Inspector Kotlin 资源提示与 FileSystem 悬停均通过后台窗口回归。官方 4.8-stable 的 Debug 和 Release 各通过 65 项无头包内探针，PCK 摘要一致，实际绑定 UUID 和本地签名均核对通过。本轮官方双档使用与上一轮 Kotlin/Native 验收相同的绑定字节。

官方原版的场景树提示仍待上游更新后复验。正式签名、公证及远端 Apple Silicon CI 的凭据条件仍按 TODO 记录。

[原生窗口日志与截图](native-logs.zip) · [相邻入口结果](neighbor-results.json) · [双档验收清单](headless.json) · [原始导出日志](headless-logs.zip)
