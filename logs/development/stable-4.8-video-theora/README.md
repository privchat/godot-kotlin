# Theora 文件与脚本视频流对照

基线 6e78a02e6。官方 4.8-stable 导出工具和 .NET SDK，渲染使用同源本地离屏 Metal 模板和 .NET 编辑器。Godot 解码三秒无声片，Kotlin/Native 与 C# 的 VideoStreamPlayback 回调将纹理交给第二个播放器。测试不覆盖音频、硬件视频解码或原生窗口。

```sh
b=binding/build/race-proof
python3 -B parity/check_touch_exports.py --video --canvas-bin "$b/engine/bin" --official-mono-app "$b/touch-net/Godot_mono.app" --logs "$b/theora1"
python3 -B logs/development/stable-4.8-video-theora/verify.py
```

[日志与截图](runs.zip)。Mobile、Forward+ 各跑 safe 和 separate，C#、Debug 包、Release 包各四次均退出 0。每档导出日志仅一次写入 phases.ogv。每次除原有十帧外，另核对左白、右白、上白三幅 32×16 图的每个像素及三帧暂停保持，恢复后结束一次并清空。共 156 帧，逐配置双语 PNG 摘要与事件序列一致。测试片生成源见 parity/theora/generate.c。

## 独立桌面复验

共享桌面实测返回 Dedicated graphical session required. No engine launched.，未创建输出目录。仅在独立桌面按以下命令运行，使用新的日志目录。此入口使用受监控的本地窗口引擎，不能取代未修改官方窗口验收。

```sh
set -e
b=binding/build/race-proof
for renderer in mobile forward_plus; do
  for thread in safe separate; do
    python3 -B parity/macos_video_reference.py --video-file --renderer "$renderer" --render-thread "$thread" --engine "$b/engine/bin/godot.macos.editor.arm64" --mono-engine "$b/engine/bin/godot.macos.editor.arm64.mono" --official-mono-app "$b/touch-net/Godot_mono.app" --logs "$b/vid-window-file-$renderer-$thread"
  done
done
```

窗口两端固定 60 fps，记录片源摘要并比较完整事件和图像摘要。verify.py 用上面的离屏归档复验校验逻辑，156 帧通过，逐段注入提前、超时、NaN、错图共 144 项均被拒绝。旧合成纹理归档另验 120 帧通过。未运行原生窗口。
