# Godot 4.8-stable RD 纹理替换拒绝

材质已绑定有效纹理时，旧引擎仍会发布被拒绝的候选源。仅存储用途、共享视图及无法映射到 Image 的 R32_UINT 各留下一条未初始化的 RenderingServer RID。六层二维数组还可错误进入 cubemap 槽，导致着色器收到错误的采样器类型。可选引擎先完成候选视图初始化，再提交源、尺寸和格式。失败时清理候选槽并保留当前绑定。数组、立方体与立方体数组包装器各自校验原生纹理类型。

| 验收项 | 入口和判定 |
|---|---|
| 四种拒绝 | Kotlin 和 C# 各由公开纹理属性提交四种候选。逐项核对当前源、尺寸、句柄和五个材质槽的实际像素。 |
| 后续工作流 | 保持原 ShaderMaterial，清空后绘制对应类型的占位图，再换上有效源并核对新像素。最后解绑并验证调用方仍拥有源且能正常释放。 |
| 渲染配置 | Metal Mobile 和 Forward+，各使用主线程及独立渲染线程。观察器验证应用未激活、前台应用和实体指针保持不变。 |

## 复跑

在锁定的 4.8-stable 源码被动窗口构建上，依次应用 [纹理顺序补丁](../../../patches/godot-4.8-stable/rd-texture-bridge-ordering.patch) 和 [材质占位补丁](../../../patches/godot-4.8-stable/rd-texture-material-placeholder.patch)，保留普通版和 .NET 版对照二进制。再叠加 [纹理替换校验补丁](../../../patches/godot-4.8-stable/rd-texture-attachment-validation.patch) 构建修复版。官方签名的 .NET app 提供 C# 探针使用的 SDK。

```sh
python3 -B dev.py build-staged
python3 -B parity/rd-texture-validation/run.py \
  --before /path/to/original --before-mono /path/to/original-mono \
  --after /path/to/fixed --after-mono /path/to/fixed-mono \
  --official-mono-app /path/to/Godot_mono.app --logs /tmp/rd-texture-validation
```

[双语拒绝与恢复结果](result.json) · [五类材质原有工作流复验](material-regression.json) · [编译、窗口日志和采样帧](gpu-logs.zip)

## 官方无头回归

本批官方 4.8-stable Debug 与 Release 各通过 65 项包内探针。两档 PCK 摘要一致，包内无 Kotlin 源码，绑定库无 JVM 链接。官方 .NET 及 Kotlin 的同一 Mesh 打包整型实参工作流均退出 0。全量回归与完整 C# 对照沿用下方独立归档。

[本批官方导出与 C# 专项](headless.json) · [原始日志和产物报告](headless-logs.zip) · [官方全量无头回归与 C# 完整对照](../stable-4.8-tree-tooltip/full-ci.json)

纹理替换修复随可选引擎补丁交付。正式 Developer ID 签名、公证和远端 Apple Silicon CI 仍需对应凭据。
