# Theora 文件与脚本视频流对照

基线 6e78a02e6。官方 4.8-stable 导出工具和 .NET SDK，渲染使用同源本地离屏 Metal 模板和 .NET 编辑器。Godot 解码三秒无声片，Kotlin/Native 与 C# 的 VideoStreamPlayback 回调将纹理交给第二个播放器。测试不覆盖音频、硬件视频解码或原生窗口。

```sh
b=binding/build/race-proof
python3 -B parity/check_touch_exports.py --video --canvas-bin "$b/engine/bin" --official-mono-app "$b/touch-net/Godot_mono.app" --logs "$b/theora1"
python3 -B logs/development/stable-4.8-video-theora/verify.py
```

[日志与截图](runs.zip)。Mobile、Forward+ 各跑 safe 和 separate，C#、Debug 包、Release 包各四次均退出 0。每档导出日志仅一次写入 phases.ogv。每次除原有十帧外，另核对左白、右白、上白三幅 32×16 图的每个像素及三帧暂停保持，恢复后结束一次并清空。共 156 帧，逐配置双语 PNG 摘要与事件序列一致。测试片生成源见 parity/theora/generate.c。
