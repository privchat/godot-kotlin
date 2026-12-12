# Godot 4.8-stable 部分 mip 链的图像读回

Metal 可采样只上传部分 mip 的纹理，但官方渲染存储的 Image 读回假定 mip 链完整。对 8×4 RGBA8 输入，GPU 的两级数据为 160 字节，Image 的完整链为 172 字节。旧版在二维和数组层读回时因尺寸不符返回空。可选补丁让部分链读回原始基础级，完整链保留原有全部级别。底层 RD 数据仍保存原有各级，着色器可继续采样已有的 mip。

- Kotlin 和 C# 走公开二维及数组 Image 入口，核对基础级尺寸、逐字节内容和两层各自的数据。换成完整链后逐字节核对四级。
- 后台 Metal 窗口分别采样 mip 0 与 mip 1，在两种链上比对真实画面。更换源时材质句柄稳定，解绑后调用方仍可释放 GPU 源。
- Metal Mobile、Forward+ 各测试普通和独立渲染线程。窗口不激活，前台应用和实体指针保持不变。同期复验二维与数组的 BGRA8 读回。

## 复跑

在锁定源码的后台窗口构建上按顺序应用 RD 纹理队列、类型占位、替换校验、体积读回及 [图像通道补丁](../../../patches/godot-4.8-stable/rd-image-readback-channels.patch)。保留普通版和 .NET 版对照，再应用 [部分 mip 读回补丁](../../../patches/godot-4.8-stable/rd-partial-image-mips.patch)。

```sh
python3 -B dev.py build-staged
python3 -B parity/rd-partial-mips/run.py \
  --before /path/to/original --before-mono /path/to/original-mono \
  --after /path/to/fixed --after-mono /path/to/fixed-mono \
  --official-mono-app /path/to/Godot_mono.app --logs /tmp/rd-partial-mips
```

[双语 mip 读回](result.json) · [图像通道回归](image-regression.json) · [编译、窗口日志及截图](gpu-logs.zip)

## 官方无头验收

Debug 和 Release 各通过 65 项包内探针，PCK 摘要一致。Kotlin/Native 无 JVM 门禁通过，官方 Kotlin 与 C# 体积图像工作流的四份 PNG 摘要逐一相同。

[本批官方双档与图像交付验证](headless.json) · [无头原始结果](headless-logs.zip) · [官方全量回归和 C# 对照](../stable-4.8-tree-tooltip/full-ci.json)

引擎修复由可选补丁交付。本机仍无有效 Developer ID 签名身份和公证配置，GitHub CLI 尚未登录。签名、公证和远端 Apple Silicon CI 仍待对应凭据。
