# Godot 4.8-stable GraphEdit 持久连线与失效端口

移除 `keep_alive=true` 的连线端点后，旧构建仍在画布与缩略图绘出旧线，矩形查询也能选中它。禁用端口时，旧构建继续向 GraphNode 请求不存在的端口位置、颜色和类型。可选引擎先验证端点与端口，再更新画布、缩略图和命中。端点或端口恢复后，根据当前布局重建几何。

| 工作流 | 验收 |
|---|---|
| 临时移除端点 | Kotlin 和 C# 都能读到同一条保存连接。画布、缩略图、点命中和矩形查询同时排除挂起连线。 |
| 端点恢复 | 加回节点后，原连线恢复绘制与命中，并与移除前画面逐像素一致。 |
| 禁用与恢复端口 | 禁用后保存数据仍可读，绘制及命中挂起，端口恢复后重新绘制。 |
| 普通连线 | 普通连线在端点移除后自动删除，原生绘制节点释放。 |

后台窗口覆盖 Metal Mobile、Forward+ 及两种渲染线程模式。前台窗口及实体指针位置保持不变。另复验上一轮连线高亮，以及官方和修复构建的无头 GraphEdit 快照、撤销／重做与保存回读。

## 复跑

锁定的 4.8-stable 源码先应用被动窗口与 [GraphEdit 连线高亮补丁](../../../patches/godot-4.8-stable/graphedit-connection-hover-refresh.patch)，保留普通版和 .NET 版对照，再应用 [连线端点及端口几何补丁](../../../patches/godot-4.8-stable/graphedit-suspended-connection-geometry.patch)。

```sh
python3 -B dev.py build-staged
python3 -B parity/graph-wire-lifecycle/run.py \
  --before /path/to/original --before-mono /path/to/original-mono \
  --after /path/to/fixed --after-mono /path/to/fixed-mono \
  --official-mono-app /path/to/Godot_mono.app --logs /tmp/graph-wire-lifecycle
```

[16 组双语窗口结果](result.json) · [连线高亮回归](hover-regression.json) · [编译、窗口日志和画面](window-logs.zip)

## 官方无头验收

Debug 和 Release 各通过 65 项包内探针，PCK 摘要一致，Kotlin/Native 无 JVM 门禁通过。连接快照、撤销与保存回读在官方和修复构建中均通过 Kotlin／C# 对照。

[双档导出与 GraphEdit 对照](headless.json) · [原始无头日志](headless-logs.zip) · [锁定版本全量回归](../stable-4.8-tree-tooltip/full-ci.json)

本机缺少 Developer ID 签名身份和 `godot-kotlin` 公证配置，GitHub CLI 尚未登录。正式签名、公证和远端 Apple Silicon CI 仍待对应凭据。
