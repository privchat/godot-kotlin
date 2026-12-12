# Godot 4.8-stable Metal 视频 C# 对照

在 Apple M3 Max 上使用源码提交 `6b1d9928daae3867beddb1110a99468b4b09cf34` 的普通版和 .NET 后台构建。两端运行同一个 GDScript 驱动和 VideoStreamPlayer 场景，分别挂载 Kotlin 和 C# 的 VideoStream／VideoStreamPlayback。C# 工程使用官方 .NET 应用随附的 Godot 4.8.0 SDK 编译。官方 .NET 应用签名检查、构建和三个运行均退出 0。

| 检查 | Kotlin 和 C# |
|---|---|
| 第一帧 RGBA | `ff0000ff`、`00ff00ff` |
| 更新后的第二帧 RGBA | `0000ffff`、`ffffffff` |
| 清空视频流 | 视频纹理为空，两个采样点均透明 |
| 播放调度 | 同步更新、暂停后恢复及一次完成信号一致 |

C# 的后台构建与官方 .NET 无头运行的行为记录完全一致。清空时 Kotlin 的播放实例立即从 Godot 弱引用消失，C# 的托管包装仍可见。两端的流均已解除并停止绘制。Kotlin 的场景清理账本通过。

各次后台运行均未观察到测试进程激活。首轮两端的前台和指针采样均保持一致。增加清空断言后，C# 采样保持一致，Kotlin 一轮记录到采样变化，原始记录随证据保留。

纳入清空断言后，普通版十二项后台窗口与 Metal 回归全部通过。

## 复验

在锁定源码上依次应用 [后台编辑器三份补丁](../stable-4.8-native-pointer/README.md)。同一套构建参数分别生成普通版和 .NET 编辑器，.NET 构建额外使用 `module_mono_enabled=yes`。运行器从通过签名验证的 4.8-stable .NET 应用读取 SDK 和运行时程序集。

```sh
BUILD_NAME=kotlin_passive scons platform=macos arch=arm64 target=editor metal=yes vulkan=no optimize=none debug_symbols=no scu_build=yes scu_limit=12 -j8
BUILD_NAME=kotlin_passive scons platform=macos arch=arm64 target=editor metal=yes vulkan=no optimize=none debug_symbols=no scu_build=yes scu_limit=12 module_mono_enabled=yes -j8
python3 -B parity/macos_video_reference.py --engine /path/to/godot/bin/godot.macos.editor.arm64 --mono-engine /path/to/godot/bin/godot.macos.editor.arm64.mono --official-mono-app /path/to/Godot_mono.app --logs /tmp/godot-metal-video
```

[结果与输入哈希](manifest.json) · [原始日志](raw-logs.zip)
