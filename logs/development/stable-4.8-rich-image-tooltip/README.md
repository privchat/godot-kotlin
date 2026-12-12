# Godot 4.8-stable 富文本内嵌图标提示

旧构建的 `RichTextLabel.update_image` 会更新逻辑命中返回的文案，但鼠标停在原位时，原生提示窗口仍保留旧文案。可选引擎在富文本布局就绪后按当前指针位置刷新。并行排版尚未结束时，刷新延后到布局完成。

| 工作流 | 核对内容 |
|---|---|
| 图标说明 | Kotlin 与 C# 从公开更新入口修改说明。只改其他图标或不存在的键时保持当前原生窗口和内容。 |
| 回退与滚动 | 清空图标说明后显示控件提示，恢复后重新显示图标文案。滚动到另一个图标时，鼠标不动也能显示新命中内容。清空日志后回到控件提示。 |
| 生命周期 | 离开场景后提示窗口与实例均回收。Metal Mobile 和 Forward+ 的跨语言截图摘要一致。 |
| 官方无头 | 通过官方签名的普通版和 .NET 版核对公开命中、按键修改、回退和清空。无头结果用于确认 API 行为。 |

后台原生窗口采用进程内指针事件。窗口未激活，前台应用及实体指针位置保持不变。标签与菜单回归首次观察到实体指针位置变化，保留该组原始日志，最终使用重新通过指针观察门禁的运行。

## 复跑

锁定的 Godot 源码先应用被动窗口、进程内指针和 [Viewport 提示刷新补丁](../../../patches/godot-4.8-stable/inspector-resource-tooltip-refresh.patch)。保留普通版和 .NET 对照二进制，然后叠加 [富文本提示刷新补丁](../../../patches/godot-4.8-stable/rich-text-image-tooltip-refresh.patch)。

```sh
python3 -B dev.py build-staged
python3 -B parity/rich-image-tooltip/run.py \
  --before /path/to/original --before-mono /path/to/original-mono \
  --after /path/to/fixed --after-mono /path/to/fixed-mono \
  --official-mono-app /path/to/Godot_mono.app --logs /tmp/rich-image-tooltip
python3 -B parity/rich-image-tooltip/run_reference.py \
  --official-app tools/Godot.app --official-mono-app /path/to/Godot_mono.app \
  --logs /tmp/rich-image-tooltip-reference
```

[双语原生窗口结果](result.json) · [标签与菜单回归](tab-menu-regression.json) · [编译、原始窗口日志与截图](window-logs.zip)

## 官方无头验收

Debug 和 Release 各通过 65 项包内探针，PCK 摘要一致，Kotlin/Native 无 JVM 门禁通过。官方普通版与 .NET 版的富文本对照均退出 0，六处状态一致。

[官方富文本对照与双档导出](headless.json) · [原始无头日志](headless-logs.zip) · [此前官方全量无头回归](../stable-4.8-tree-tooltip/full-ci.json)

本机没有可用的 Developer ID 签名身份和 `godot-kotlin` 公证配置，GitHub CLI 尚未登录。正式签名、公证及远端 Apple Silicon CI 仍待对应凭据。
