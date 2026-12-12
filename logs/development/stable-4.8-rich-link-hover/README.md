# Godot 4.8-stable 富文本任务链接悬停

任务日志滚动时，鼠标下方的链接和原生提示已换到下一项，但旧引擎仍只发出第一项的进入信号。清空日志也不结束当前悬停。可选引擎在排版完成后复查位置，并用引擎现有的条目标识追踪链接。结束信号的回调若清空或替换内容，正式进入下一项前会重新核对该链接的身份。

| 工作流 | 核对内容 |
|---|---|
| 进入与离开 | Kotlin 和 C# 各自订阅公开悬停信号。滚动时依序结束第一项并进入第二项，清空后结束第二项。 |
| 回调清空 | 在结束信号内清空日志。被清空的下一项不再发出进入事件，原生提示关闭，两边信号顺序一致。 |
| 窗口与图像 | Metal Mobile 与 Forward+ 均捕获两个原生提示。前台应用和实体指针位置保持不变，跨语言图像摘要逐个相同。 |

## 复跑

在锁定的 4.8-stable 源码上启用被动窗口和进程内指针，再应用 Viewport 与[富文本图标提示补丁](../../../patches/godot-4.8-stable/rich-text-image-tooltip-refresh.patch)，保留普通版和 .NET 版对照。叠加[链接悬停补丁](../../../patches/godot-4.8-stable/rich-text-link-hover-refresh.patch)后构建修复版。

```sh
python3 -B dev.py build-staged
python3 -B parity/rich-link-hover/run.py \
  --before /path/to/original --before-mono /path/to/original-mono \
  --after /path/to/fixed --after-mono /path/to/fixed-mono \
  --official-mono-app /path/to/Godot_mono.app --logs /tmp/rich-link-hover
```

[双语实际窗口结果](result.json) · [图标提示回归](rich-image-regression.json) · [编译、原始窗口日志和截图](window-logs.zip)

另用普通引擎在两个 Metal 后端验收结束回调内调用 `queue_free()`。控件释放后无下一链接进入信号。Godot 对发信号期间直接 `free()` 的原有拒绝也已留档。

图标回归的前两次观察到实体指针位置变化。原始日志已保存，最终记录使用通过指针观察门禁的重跑。

## 官方无头验收

官方 Debug 和 Release 各通过 65 项包内探针，PCK 摘要一致。Kotlin/Native 无 JVM 门禁通过，官方签名版的双语图标 API 回归结果一致。

[官方双档导出与图标 API 回归](headless.json) · [原始无头日志](headless-logs.zip) · [锁定版本全量回归](../stable-4.8-tree-tooltip/full-ci.json)

本机缺少 Developer ID 签名身份和 `godot-kotlin` 公证配置，GitHub CLI 尚未登录。正式签名、公证和远端 Apple Silicon CI 仍待对应凭据。
