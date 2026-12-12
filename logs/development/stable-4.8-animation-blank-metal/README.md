# Godot 4.8-stable 动画空帧与透明代理

Kotlin 与 C# 共用同一场景驱动，背景透明，在 Apple M3 Max 的 Metal Mobile 与 Forward+ 读取完整 24×16 视口。SpriteFrames 覆盖正在显示的蓝色帧置空、实际播放经过两个空帧和恢复绿色帧。

AnimatedTexture 的当前槽在公开 API 已读回空值，未修复的源码构建仍绘制同一张蓝色纹理。相邻槽继续持有蓝色资源，使旧 GPU 代理的目标可稳定复现。两个后端的 Kotlin 与 C# 均复现，官方无头的逻辑结果同时通过。未赋值的初始帧在原版 Forward+ 还会绘制洋红占位图。

[独立引擎补丁](../../../patches/godot-4.8-stable/animated-texture-clear-proxy.patch)为缺少纹理的帧使用一张透明像素贴图。渲染代理在有效帧切换到空帧时重新指向它，连续空帧复用同一代理。未赋值的初始帧也保持透明。回到相邻槽仍显示蓝色，重新填充原槽后显示绿色，句柄与纹理引用可回收。修复后的两个 Metal 后端各有 11 帧，两种语言的原始 RGBA 与 PNG 摘要一致。

首轮 C# 夹具还暴露了实参包装器持有资源的问题。夹具回调在调用后释放自己的托管包装器，GDScript 驱动持有对应原生资源。修正夹具后，运行时释放通过而渲染问题仍可复现。

官方引擎原有动画序列化、时长、越界和引用释放回归通过。四次修复后窗口运行均记录测试进程未激活、前台应用保持一致。C# Mobile 运行中，观察器记录到系统指针位置变化。

两套后台引擎从锁定源码 `6b1d9928d` 增量构建。先应用后台窗口补丁与本页补丁，再使用以下参数，.NET 构建追加 `module_mono_enabled=yes`。

```sh
BUILD_NAME=kotlin_passive scons platform=macos arch=arm64 target=editor metal=yes vulkan=no optimize=none debug_symbols=no scu_build=yes scu_limit=12 -j4
```

```sh
python3 -B parity/macos_video_reference.py --case animation-blank --renderer mobile \
  --engine /path/to/passive/Godot --mono-engine /path/to/passive-mono/Godot \
  --official-mono-app /path/to/official/Godot_mono.app --logs /tmp/animation-blank-mobile
python3 -B parity/csharp_reference.py --only-sprite-blank-frames
```

Forward+ 使用 `--renderer forward_plus` 和独立日志目录。官方原版的渲染修复仍待上游更新。

[输入、构建和结果](manifest.json) · [原始日志和像素帧](raw-logs.zip)
