# Godot 4.8-stable 标签页与弹出菜单原生提示

游戏窗口的 `TabContainer` 和 Godot 绘制的 `PopupMenu` 使用原生子窗口显示提示。两种语言在锁定源码上都复现了相同问题。说明已写入正确索引，停留在原处的指针仍看到旧弹窗。

| 工作流 | 修复版实测 |
|---|---|
| 装备标签 | 更新说明后换成新文案。修改另一页时保留弹窗实例。隐藏、恢复和重排时提示跟随实际命中页。清空后关闭。 |
| 游戏弹出菜单 | 修改当前项后刷新。删除当前项后提示转到同位置的下一项，清空后关闭，重新悬停可再次显示，关闭菜单会清理弹窗。 |
| 对照 | 修复前后，Kotlin 和 C# 各跑 Metal Mobile 与 Forward+，共 8 组。每个后端的双语提示截图摘要一致。 |
| 清理 | 标签容器、菜单窗口和 Kotlin／C# 夹具退出时释放。前台应用和实体鼠标保持不变。 |

弹出菜单测试使用 `prefer_native_menu = false`，覆盖 Godot 在真实窗口中绘制的菜单。系统菜单原生提示继续使用平台入口，需要独立验证。修复沿用 Viewport 的可见提示刷新入口，重绘后重新读取当前命中项。原版引擎仍待上游复验。

## 复跑

在锁定源码的被动窗口和进程内指针构建中，先叠加资源提示、场景树、ItemList 和 Tree 补丁，保留普通版和 .NET 版对照。然后叠加 [标签和菜单补丁](../../../patches/godot-4.8-stable/tab-menu-tooltip-refresh.patch) 构建修复版。

```sh
python3 -B dev.py build-staged
python3 -B parity/tab-menu-tooltip/run.py \
  --before /path/to/original --before-mono /path/to/original-mono \
  --after /path/to/fixed --after-mono /path/to/fixed-mono \
  --official-mono-app /path/to/Godot_mono.app --logs /tmp/godot-tab-menu-tooltip
```

[双语窗口结果](result.json) · [同一修复构建的多列 Tree 回归](tree-regression.json) · [原始窗口和构建日志、提示截图](window-logs.zip)

## 官方无头导出回归

官方 4.8-stable 普通版与 .NET 版的界面图标清空专项通过。Kotlin/Native 门禁的九项 JVM 写法全部按预期被拒绝，142 个版本控制场景的标识门禁通过。Debug 和 Release 各通过 65 项包内探针。两档 PCK 摘要一致，实际绑定 UUID 和本地签名核对通过，产物无 JVM 链接。Release 导出完成后已对本轮两档产物执行交叉核对。

本机预检仍无有效的发布签名身份，远端 Actions 读取凭据仍缺。正式签名、公证与 Apple Silicon 远端 CI 保留在 TODO。

[官方无头清单](headless.json) · [原始无头日志](headless-logs.zip)
