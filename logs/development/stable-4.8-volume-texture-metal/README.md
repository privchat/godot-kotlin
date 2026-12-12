# Godot 4.8-stable 三维纹理切片交付

Kotlin 和 C# 的自定义 Texture3D 从同一个原生 `get_data()` 入口返回类型化 Image 数组。官方签名的普通版及 .NET 版无头验证切片尺寸、格式、拒绝、调用方持有与释放，以及 PNG 保存与重载。拒绝路径返回类型化空数组，原有源对象继续使用。

后台实测将交付的切片上传到原生 `ImageTexture3D`。释放 CPU 切片后，两个采样区从同一个三维纹理的不同深度取色。Apple M3 Max 的 Metal Mobile 和 Forward+ 两个后端分别通过以下全过程。

| 阶段 | 左半帧 RGBA8 | 右半帧 RGBA8 | 生命周期 |
|---|---:|---:|---|
| 上传 | `ff0000ff` | `00ff00ff` | 材质持有上传纹理，CPU 切片已释放 |
| 拒绝 | `ff0000ff` | `00ff00ff` | 保留原有 GPU 纹理与画面 |
| 恢复 | `00ff00ff` | `ff0000ff` | 反转后的切片生成新纹理，先前的纹理已释放 |
| 清空 | `00000000` | `00000000` | 源 Texture3D 与上传纹理均已释放 |

每阶段检查整帧像素。相同后端的 Kotlin 和 C# 原始 RGBA 与 PNG 摘要一致。测试窗口均未激活，前台与系统指针的采样保持一致。

原有官方无头专项用 `python3 -B parity/texture-volume-handoff/run.py /tmp/volume-texture-cpu` 复跑。GPU 专项复用同一驱动，使用带[后台窗口补丁](../stable-4.8-native-pointer/README.md)的普通版与 .NET 版：

```sh
python3 -B parity/macos_video_reference.py --case volume-texture --renderer mobile \
  --engine /path/to/passive/Godot \
  --mono-engine /path/to/passive-mono/Godot \
  --official-mono-app /path/to/official/Godot_mono.app \
  --logs /tmp/volume-texture-metal
```

将 `--renderer` 改为 `forward_plus` 并使用新的日志路径即可复验另一后端。

[结果和输入摘要](manifest.json) · [原始日志及切片和 Metal 帧](raw-logs.zip)
