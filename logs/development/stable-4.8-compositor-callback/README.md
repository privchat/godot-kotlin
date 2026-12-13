# Godot 4.8-stable CompositorEffect 后透明合成

同一场景先渲染绿色方块和蓝色背景。Kotlin 或 C# 的 CompositorEffect 从真实后透明回调接收 RenderData，用 RenderingDevice 写入该帧的颜色层。两种语言在 Apple M3 Max 的 Metal Mobile 与 Forward+ 上对照，覆盖安全与独立渲染线程。

| 阶段 | 实测判据 |
|---|---|
| 挂载前 | 方块与背景保留原色，回调计数为零。 |
| 启用 | 真实回调写入红色，中心和角落均改色。安全模式在主线程运行，独立模式在另一线程运行。 |
| 2× MSAA | 回调写入已解析颜色层，呈现帧与未开启 MSAA 的启用帧逐字节一致。 |
| 停用与重新启用 | 停用后不再派发且恢复原画面，重新启用后恢复写入。 |
| 移除与释放 | 停止派发，原画面恢复。回调只释放自行创建的 framebuffer 和取得的缓冲区引用，节点和效果资源通过释放检查。 |

首次 C# 对照调用了单参数的 `GetColorLayer(0)`。锁定引擎保留的旧重载在 MSAA 启用时返回多重采样附件。后透明回调在该附件上改写以后，最终输出仍读取已经解析出的旧颜色。显式用 `GetColorLayer(0, msaa: false)` 后，两个语言分支都写入同一类已解析颜色层。原始反例和修正后的对照在归档中。

Metal 窗口使用锁定源码 `6b1d9928d` 及此前验收的 macOS 被动窗口和 [RenderingDevice 退出补丁](../../../patches/godot-4.8-stable/render-thread-device-shutdown.patch)。签名的官方普通版和 .NET 版都通过无头配置、零派发和释放对照。八个纳入验收的窗口均保持前台应用和实体指针不变，24 对双语帧的像素和 PNG 摘要一致。独立线程的两个后端分别选用各语言通过观察条件的运行，清单保留所用轮次，归档保留观察条件未通过的运行。

[窗口和官方无头对照结果](result.json) · [构建、实跑日志和帧](raw-logs.zip)

## 复跑

先运行 `python3 -B dev.py build-staged`，再沿用[被动后台引擎](../stable-4.8-viewport-render-target/README.md#复跑)。分别选择 `mobile`、`forward_plus` 及 `safe`、`separate`。

```sh
python3 -B parity/macos_video_reference.py --case compositor-callback \
  --renderer mobile --render-thread separate \
  --engine /path/to/passive/Godot --mono-engine /path/to/passive/GodotMono \
  --official-mono-app /path/to/Godot_mono.app --logs /tmp/compositor-callback
```

## 发布条件

本机仍无有效代码签名身份与 `godot-kotlin` 公证配置，私有仓库 Actions 尚无 GitHub CLI 读取认证。此次预检返回值和原始输出随日志归档。 [上一轮双档产物证据](../stable-4.8-viewport-render-target/exports.json)
