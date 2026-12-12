# Godot 4.8-stable 物品列表原生提示

在真实游戏窗口的 ItemList 上悬停。旧构建中的物品说明已经修改，弹出的提示仍显示原文。可选修复在列表重新布局、滚动或改变提示开关后，用当前命中的项刷新原生提示。无关项变更时保留原提示窗口。

| 用例 | 修复版窗口实测 |
|---|---|
| 更新说明和清空自定义说明 | 同一位置显示新说明。清空后使用物品名称的默认提示。 |
| 改名、重排和删除 | 同一位置转向当前命中的项，保留其他项的数据。 |
| 关闭与重新开启提示 | 关闭时隐藏。重新开启后经悬停再次显示。 |
| 滚动和清空列表 | 滚动后跟随实际命中的项。清空列表后没有残留提示。 |

Kotlin 和 C# 用公开 ItemList API 完成同一工作流。八组修复前后运行均在真实 Metal Forward Mobile 或 Forward+ 上执行，原生提示独立于主窗口且未取得焦点。对应的 Kotlin 与 C# 截图 SHA-256 一致。全部观察记录均为测试应用未激活、前台应用和物理指针保持不变。

## 复跑

使用锁定的 4.8-stable 源码及被动窗口和进程内指针补丁。两份引擎都先应用[资源提示刷新](../../../patches/godot-4.8-stable/inspector-resource-tooltip-refresh.patch)和[场景树提示刷新](../../../patches/godot-4.8-stable/scene-tree-tooltip-refresh.patch)。保留对照二进制，再叠加[物品列表补丁](../../../patches/godot-4.8-stable/item-list-tooltip-refresh.patch)构建普通版和 .NET 版。

```sh
python3 -B dev.py build-staged
python3 -B parity/item-list-tooltip/run.py \
  --before /path/to/original --before-mono /path/to/original-mono \
  --after /path/to/fixed --after-mono /path/to/fixed-mono \
  --official-mono-app /path/to/Godot_mono.app \
  --logs /tmp/godot-item-list-tooltip
```

[双语窗口结果](result.json) · [构建日志、窗口日志与截图](window-logs.zip)

同一修复构建通过场景树、Inspector Kotlin 资源及 FileSystem 的后台提示回归。[场景树结果](scene-regression.json) · [Inspector 与 FileSystem 结果](neighbor-results.json)

## 官方无头导出回归

官方 4.8-stable 普通版与 .NET 版的 UI 图标清空专项通过，Kotlin/Native 门禁的九项 JVM 负例均被拒绝。官方 Debug 和 Release 各通过 65 项包内探针，PCK 摘要相同。已独立核对实际绑定 UUID、产物摘要及本地签名。游戏窗口修复以可选补丁交付，官方引擎仍待上游更新后复验。

发布预检得到零个有效签名身份，远端 Actions 读取认证仍缺。正式 Developer ID 签名、公证和远端 Apple Silicon CI 的确认仍需对应凭据。

[双档验收清单](headless.json) · [无头回归原始日志](headless-logs.zip)
