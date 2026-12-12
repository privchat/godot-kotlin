# Godot 4.8-stable GraphEdit 连线高亮

滚动图编辑器后，公开命中接口已经返回鼠标下方的新连线，旧引擎却仍高亮前一条。可选补丁在视图偏移和连线几何更新后，根据当前位置重算高亮。鼠标退出时清除高亮，程序缩放与交互缩放统一使连线几何失效。

| 工作流 | 核对内容 |
|---|---|
| 静止指针下滚动 | Kotlin 与 C# 调用公开 GraphEdit 命中入口。滚动前命中 A，滚动后命中 B，Metal 实际像素切换高亮。 |
| 缩放与图节点移动 | 连线离开指针后取消高亮。恢复缩放和位置后，按实际位置重新命中。 |
| 删除与清理 | 删除当前连线后销毁原生绘制节点，原位命中为空，可正常释放 GraphEdit。 |
| 回归 | 官方普通版和 .NET 版对照连接快照、事务替换、撤销／重做及文本和二进制重载，并在修复构建上运行同套无头探针。 |

后台窗口覆盖 Metal Mobile 和 Forward+。两后端也通过进程内指针离开图编辑器后的高亮清理。前台应用和实体指针位置保持不变。

## 复跑

从 Godot 4.8-stable 锁定源码分别准备普通版和 .NET 版的被动窗口与进程内指针构建，保留对照，再应用 [GraphEdit 连线高亮补丁](../../../patches/godot-4.8-stable/graphedit-connection-hover-refresh.patch)。

```sh
python3 -B dev.py build-staged
python3 -B parity/graph-connection-hover/run.py \
  --before /path/to/original --before-mono /path/to/original-mono \
  --after /path/to/fixed --after-mono /path/to/fixed-mono \
  --official-mono-app /path/to/Godot_mono.app --logs /tmp/graph-connection-hover
```

[双语窗口结果](result.json) · [编译、窗口日志和截图](window-logs.zip)

## 官方无头验收

官方 Debug 和 Release 各通过 65 项包内探针，PCK 摘要一致。Kotlin/Native 无 JVM 门禁通过。连接快照工作流在官方引擎和修复引擎上均通过双语对照。

[双档导出与 GraphEdit 对照](headless.json) · [无头原始日志](headless-logs.zip) · [锁定版本全量回归](../stable-4.8-tree-tooltip/full-ci.json)

本机缺少 Developer ID 签名身份和 `godot-kotlin` 公证配置，GitHub CLI 尚未登录。正式签名、公证和远端 Apple Silicon CI 仍待对应凭据。
