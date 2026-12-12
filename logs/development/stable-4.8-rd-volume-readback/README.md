# Godot 4.8-stable 体积纹理 GPU 读回

旧构建能在 Metal 材质中采样同一张 3D 纹理，底层 RenderingDevice 也能读回全部字节，但公开的 `Texture3DRD.get_data()` 走到未实现的虚方法并返回空数组。可选引擎把此入口接到渲染服务器，从每一级 mip 依次交付全部深度切片。BGRA8 纹理读回为 RGBA8 图像。

| 场景 | 验收 |
|---|---|
| 3D 图像 | Kotlin 的 `getData` 与 C# 的 `GetData` 对照，分别按 `7×5×3 → 3×2×1 → 1×1×1` 核对五张单级图像的尺寸、格式、顺序和逐字节数据。 |
| 同一材质 | RGBA8、BGRA8 和仅采样纹理持续绑定到同一包装器。真实 Metal 采样产物与旧构建一致。 |
| 拒绝与清理 | 仅采样纹理继续渲染，读回明确拒绝。未绑定与清空后的包装器返回空数组。调用方保留源 RID 且可在解绑后释放。 |
| 环境 | Metal Mobile 和 Forward+，各跑主线程及独立渲染线程。窗口未激活，前台应用和实体指针保持不变。 |

## 复跑

在锁定的 4.8-stable 源码上使用被动窗口构建，先应用 [RD 纹理顺序](../../../patches/godot-4.8-stable/rd-texture-bridge-ordering.patch)、[材质占位](../../../patches/godot-4.8-stable/rd-texture-material-placeholder.patch) 和 [替换检查](../../../patches/godot-4.8-stable/rd-texture-attachment-validation.patch)。保留普通版和 .NET 版对照构建，再叠加 [体积纹理读回补丁](../../../patches/godot-4.8-stable/rd-volume-image-readback.patch)。

```sh
python3 -B dev.py build-staged
python3 -B parity/rd-volume-readback/run.py \
  --before /path/to/original --before-mono /path/to/original-mono \
  --after /path/to/fixed --after-mono /path/to/fixed-mono \
  --official-mono-app /path/to/Godot_mono.app --logs /tmp/rd-volume-readback
```

另跑八组原生 `ImageTexture3D` 对照。补丁前后均通过五张切片的上传及读回。

[16 组双语运行结果](result.json) · [编译、原始窗口日志与像素](gpu-logs.zip)

## 官方无头验收

首次 Debug 打包的 65 项探针执行完成，但引擎在导入时新生成了 Kotlin 夹具的 UID，产物门禁因输入变化退出 1。将该 UID 一并纳入版本控制后，从固定输入重跑两档。Debug 和 Release 各通过 65 项包内探针，两个 PCK 摘要一致。Kotlin/Native 门禁通过，两档绑定均无 JVM 链接。官方普通版与 .NET 版的体积图像交付、保存和重载用例均退出 0，四份 PNG 摘要逐一相同。

[本批官方导出与体积图像交付对照](headless.json) · [原始无头日志及产物报告](headless-logs.zip) · [此前官方全量无头回归与 C# 完整对照](../stable-4.8-tree-tooltip/full-ci.json)

GPU 读回修复由可选引擎补丁交付。本机发布预检确认没有可用的签名身份、缺少 `godot-kotlin` 公证配置，GitHub CLI 也未登录。正式签名、公证与远端 Apple Silicon CI 仍待对应凭据。
