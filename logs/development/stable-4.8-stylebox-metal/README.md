# Godot 4.8-stable StyleBox 原生翻转与 Metal 对照

官方签名的普通版及 .NET 版分别无头运行 Kotlin 和 C#。同一份场景驱动在真实 `TabContainer` 里安装脚本 StyleBox。原生顶部 TabBar 不请求绘制矩形，底部 TabBar 请求有效矩形并使用回调返回的高度翻转绘制。替换样式停止回调，恢复后重新派发，释放控件后两个 StyleBox 均回收。两个无头进程均退出 0。

同源后台窗口构建在 Apple M3 Max 的 Metal Forward Mobile 后端读回同一场景。两个非对称色条验证高度偏移、翻转方向和像素位置。

| 帧 | 每种色条的像素数 | 位置 |
|---|---:|---|
| 原始 | 16 | 顶部原样，底部按返回的高度翻转 |
| 换成内置样式 | 8 | 只有顶部保留色条 |
| 恢复脚本样式 | 16 | 像素与原始帧一致 |
| 释放控件 | 0 | 两个位置都没有色条 |

四帧的 RGBA 摘要和 PNG 摘要均在 Kotlin 与 C# 间一致。两扇测试窗口均未激活，前台和系统指针采样保持不变。Kotlin 无头与 Metal 两跑均创建并释放两个实例，活动实例、持有对象和待释放数均为零。

首轮 C# Metal 验收发现页签文字盖住一行色条。夹具改为透明文字，保留原生布局与全部坐标判据。负例只改变临时 C# 夹具，将返回高度改成原高度。回调和释放仍通过，但实际底部色条位置错 7 像素，图形判据按预期失败。

使用本仓库锁定的 4.8-stable 源码构建带[后台窗口补丁](../stable-4.8-native-pointer/README.md)的普通版与 .NET 版，再执行：

```sh
python3 -B dev.py build-staged
python3 -B parity/macos_video_reference.py --case stylebox \
  --engine /path/to/passive/Godot \
  --mono-engine /path/to/passive-mono/Godot \
  --official-mono-app /path/to/official/Godot_mono.app \
  --logs /tmp/stylebox-metal
```

[结果和输入摘要](manifest.json) · [原始日志及帧归档](raw-logs.zip)
