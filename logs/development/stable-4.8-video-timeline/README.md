# 视频暂停、恢复和清空的 Metal 逐帧对照

基线 08c0bd6d4。使用官方 stable 导出工具、官方 .NET SDK 与同源本地离屏 Metal 模板及 .NET 编辑器。测试为 VideoStreamPlayer 和脚本 VideoStreamPlayback 的合成纹理，不验证视频文件解码或音频设备。原场景只在传入 --video-timeline 并启用 GPU 时追加测试。

```sh
b=binding/build/race-proof
python3 -B parity/check_touch_exports.py --video --canvas-bin "$b/engine/bin" --official-mono-app "$b/touch-net/Godot_mono.app" --logs "$b/video-canvas2"
python3 -B logs/development/stable-4.8-video-timeline/verify.py
```

[原始日志和 PNG](runs.zip)。首次 C# 对照清空后 91 个像素均为全零，但期望使用 Color.TRANSPARENT，透明像素 RGB 不同。改用显式全零后保留 RGBA 全字节比较。Mobile 和 Forward+ × safe 和 separate，C# 四次和移开项目后的 Kotlin/Native Debug、Release 各四次退出 0。每次含 3 张 8×8 基础帧和 7 张 13×7 播放帧。暂停三帧保持红色和一次更新，恢复前更新纹理，恢复后第二次更新显示蓝绿分区。第三次更新结束且只触发一次 finished，下一帧仍显示末帧。解除流后无纹理，全部像素为零。独立生成像素参考并核对 120 张图、引擎摘要和双语 PNG 一致性。包内清理计数均归零。C# 清空后的托管包装可延迟释放。

原生窗口尚未实跑。仅在独立图形会话运行下列命令，替换渲染器和线程模式覆盖四组并分别使用新的日志目录。共享桌面启动保护已拒绝运行。

```sh
python3 -B parity/macos_video_reference.py --video-timeline --renderer mobile --render-thread safe --engine "$b/engine/bin/godot.macos.editor.arm64" --mono-engine "$b/engine/bin/godot.macos.editor.arm64.mono" --official-mono-app "$b/touch-net/Godot_mono.app" --logs "$b/vid-window-mobile-safe"
```
