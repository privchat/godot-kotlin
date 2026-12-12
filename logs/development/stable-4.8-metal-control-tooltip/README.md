# Godot 4.8-stable 运行时 Control 提示框

在 Apple M3 Max 上，普通版和 .NET 后台构建使用同一场景驱动及进程内指针。两端均未观察到测试进程激活，测试前后采样到的前台应用及系统指针位置一致。正式版未修改的普通版与 .NET 版另行完成无头对照。

| 检查 | 实测 |
|---|---|
| 自定义提示框 | Kotlin 与 C# 的采样帧 SHA-256 一致。移出后恢复到悬停前的画面，提示框和自定义控件均释放。 |
| 原文与翻译 | 两个指针位置分别触发翻译与原文。每个位置的帧在 Kotlin 和 C# 一致，两个位置的帧彼此有差异。 |
| 取消与拒绝 | 跨出控件取消尚未到期的悬停，隐藏自定义返回及空提示均不留下窗口。 |
| Kotlin 枚举边界 | 原生枚举值及不可表示输入复验通过，越界输入保留 Godot 的缺省行为。 |
| 官方无头 | 官方普通版和官方 .NET 版均通过回调、翻译和回收验证，退出 0。 |
| 回归 | 十二项后台窗口与 Metal 检查全部通过，现有 Kotlin／C# 视频画面对照同时复验通过。 |

首轮按浮点精确相等检验坐标，实际窗口第二点的纵坐标由 `20.000000` 转换成 `19.999998`。最终门禁使用 Godot 的近似比较，并将实际坐标归档。实体指针与系统级对话框仍需独立图形会话。

在锁定源码上构建 [后台普通版和 .NET 编辑器](../stable-4.8-metal-video-csharp/README.md)，然后运行：

```sh
python3 -B parity/macos_video_reference.py --case tooltip --engine /path/to/godot/bin/godot.macos.editor.arm64 --mono-engine /path/to/godot/bin/godot.macos.editor.arm64.mono --official-mono-app /path/to/Godot_mono.app --logs /tmp/godot-metal-tooltip
```

[结果与输入哈希](manifest.json) · [原始日志与窗口渲染帧](raw-logs.zip)
