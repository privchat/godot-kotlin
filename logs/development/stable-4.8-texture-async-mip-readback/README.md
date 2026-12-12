# Godot 4.8-stable 异步纹理 mip 读回

锁定引擎在异步下载的最后重组阶段使用右移计算 mip 宽高。非方形纹理的一边先变成 1，继续右移时会变成 0。重组因此跳过实际已下载的行或列。最小复现使用 9×5 的两层数组纹理，两个同步读回均匹配原始 224 字节，异步结果也有 224 字节，但两个结果的最后一级 mip 都被错误地留成四个零字节。

[可选引擎补丁](../../../patches/godot-4.8-stable/texture-async-mip-extent.patch)在重组拷贝时保留格式的最小块宽和块高，与下载调度使用的第一级至末级 mip 布局一致。GPU 验收使用 Apple M3 Max，普通与 .NET 引擎都来自同一固定源码。修复前后的构建均启用被动窗口。

| 数据 | 修复前 | 修复后 |
|---|---|---|
| 8×8 RGBA8 数组对照 | 完整 | 完整 |
| 横向、纵向、1 像素宽 RGBA8 数组 | 异步字节不完整 | 逐字节一致 |
| 9×5×3 RGBA8 体积纹理 | 异步字节不完整 | 逐字节一致 |
| 259×7 RGBA8 多块下载 | 异步字节不完整 | 逐字节一致 |
| 16×4 BC3 数组 | 异步块不完整 | 逐字节一致 |

八组运行各自在本地 RenderingDevice 上覆盖七类纹理。纹理启用 GPU 拷贝读回，未设置 `CPU_READ_BIT`。259×7 用例跨越默认的 64 像素下载块。固定同一输入后，Kotlin 和 C# 在 Metal Forward Mobile 与 Forward+ 的结果一致。同步读回、更新一层后的同步隔离、旧回调快照保留、负层号拒绝、RID 及本地设备释放均通过。修复后的异步读回在初次上传和逐层更新后均逐字节匹配。八次运行均记录应用未激活，前台应用和物理指针未变。

## 复跑

使用带被动窗口补丁的 Godot 4.8-stable 普通版和 .NET 版构建。保留修复前二进制，再应用 mip 补丁构建两档修复版。

```sh
python3 -B dev.py build-staged
python3 -B parity/texture-async-mip-readback/run.py \
  --before /path/to/original --before-mono /path/to/original-mono \
  --after /path/to/fixed --after-mono /path/to/fixed-mono \
  --official-mono-app /path/to/Godot_mono.app \
  --logs /tmp/godot-texture-mip-readback
```

[GPU 结果和二进制摘要](result.json) · [原始日志](gpu-logs.zip)

## 官方无头导出回归

本轮使用未经 mip 补丁修改的官方引擎和官方模板复跑 Kotlin/Native 门禁与双档导出。九项 JVM 负例均被拒绝，官方普通版和 .NET 版的打包字节及整数参数对照通过。Debug 与 Release 分别通过 65 项包内探针，PCK 摘要一致，实际绑定 UUID 不同且均与对应编译产物相符。两档均通过本地签名校验。

正式发布仍需 Developer ID Application 身份和有效公证配置。预检确认当前无有效签名身份，GitHub CLI 也无 Actions 读取认证。修复版的验证范围为两个 macOS Metal 后端，正式版引擎仍待上游更新后复验。

[双档验收清单](headless.json) · [原始门禁与导出日志](headless-logs.zip)
