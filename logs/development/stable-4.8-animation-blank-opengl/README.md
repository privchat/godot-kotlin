# Godot 4.8-stable macOS Compatibility 动画空帧

沿用 [AnimatedTexture 透明代理补丁与构建](../stable-4.8-animation-blank-metal/README.md)。以原版和修补版的同源后台构建运行共用动画测试，显式请求 Compatibility 渲染方法和 `opengl3` 驱动。引擎启动日志记录 Apple M3 Max、OpenGL API 4.1 与 Compatibility，探针也检查实际驱动并要求从窗口读取完整画面。

| AnimatedTexture 阶段 | 未修补的 Compatibility | 修补后的 Compatibility |
|---|---|---|
| 进入未赋值的初始帧 | 洋红占位图 | 透明 |
| 清空当前蓝色帧 | 保留蓝色画面 | 透明 |
| 切到相邻帧 | 蓝色 | 蓝色 |
| 重新填充 | 绿色 | 绿色 |

Kotlin 和 C# 的修补版各通过 11 帧逐像素核对，RGBA 与 PNG 摘要完全一致。SpriteFrames 插入空帧、实时清空和顺序播放的判据同时通过。官方双引擎的无头状态与引用清理通过。同轮回归的 Metal Mobile 和 Forward+ 也得到与 Compatibility 相同的 11 帧摘要。

两次修补后的 Compatibility 窗口都记录前台应用与系统指针位置保持一致。所有修补后窗口均未出现测试进程激活或系统指针位置改变，C# Metal Mobile 的起止前台应用不同。

```sh
python3 -B parity/macos_video_reference.py --case animation-blank --renderer gl_compatibility \
  --engine /path/to/passive/Godot --mono-engine /path/to/passive-mono/Godot \
  --official-mono-app /path/to/official/Godot_mono.app --logs /tmp/animation-blank-gl
```

[输入与结果](manifest.json) · [原始日志与逐帧画面](raw-logs.zip)
