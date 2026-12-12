# Godot 4.8-stable RD 图像通道和编辑器读回

Metal 着色器正确采样 BGRA8，但旧引擎把二维纹理和数组层的 BGRA 字节直接交给 RGBA8 Image，红蓝互换。可选引擎统一二维、分层和体积读取的通道转换。编辑器的 Image 缓存还会使同一外部 RD 源原地更新后读到第一帧。可选补丁仅让从 RD 源创建的视图绕过该缓存，普通 ImageTexture 保留原有缓存与更新逻辑。

| 工作流 | 核对内容 |
|---|---|
| 二维和数组 | Kotlin 和 C# 走公开 Image 读回入口。二维 BGRA8 UNORM 与两层 BGRA8 sRGB 比对更新前后实际 RGBA 字节和 Metal 像素，保留原材质句柄，解绑并释放。 |
| 真实编辑器 | 插件在同一 RD 源写入新像素后立刻读回，先前返回的图像仍保持旧值。普通 ImageTexture 原地更新仍通过。 |
| 体积纹理 | 同一修复构建再次通过 RGBA8、BGRA8 非方形 mip 顺序、只采样源拒绝和清理。 |

各工作流使用 Metal Mobile 与 Forward+，各跑普通及独立渲染线程。窗口未激活，前台应用和实体指针保持不变。

## 复跑

在锁定的 4.8-stable 源码上使用被动窗口构建，依次应用纹理队列、类型占位、替换校验及[体积读回补丁](../../../patches/godot-4.8-stable/rd-volume-image-readback.patch)，保留普通版和 .NET 对照构建。再加入[图像通道和外部缓存补丁](../../../patches/godot-4.8-stable/rd-image-readback-channels.patch)。

```sh
python3 -B dev.py build-staged
python3 -B parity/rd-image-readback/run.py \
  --before /path/to/original --before-mono /path/to/original-mono \
  --after /path/to/fixed --after-mono /path/to/fixed-mono \
  --official-mono-app /path/to/Godot_mono.app --logs /tmp/rd-image
python3 -B parity/rd-image-readback/run_editor.py \
  --before /path/to/original --after /path/to/fixed --logs /tmp/rd-image-editor
```

[双语二维和数组对照](result.json) · [编辑器更新回归](editor-regression.json) · [体积纹理复验](volume-regression.json) · [编译、窗口日志和像素](gpu-logs.zip)

## 官方无头验收

Debug 与 Release 各有 65 项包内探针通过，两个 PCK 摘要相同，绑定库通过无 JVM 门禁。官方普通版与 .NET 版的体积图像交付对照均退出 0，四份 PNG 摘要逐个相同。

[官方双档导出与体积图像对照](headless.json) · [原始无头日志和产物报告](headless-logs.zip) · [此前官方全量无头回归与 C# 完整对照](../stable-4.8-tree-tooltip/full-ci.json)

本机发布预检确认没有有效的代码签名身份，缺少 `godot-kotlin` 公证配置，GitHub CLI 尚未登录。正式签名、公证及远端 Apple Silicon CI 仍待对应环境。
