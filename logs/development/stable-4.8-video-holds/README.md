# 视频暂停期间的合成画面

基线 bcddddbe5。此前每段只检查一次合成图，暂停期间只核对子视口。新驱动同时读取暂停起点与随后三个完整画面。窗口路径在根视口等待 RenderingServer.frame_post_draw，不再为这组截图调用 force_draw(false)。离屏路径仍显式驱动子视口绘制。根视口读回与操作系统最终显示分别验收。

[日志与 PNG](runs.zip)。在仓库根目录选择新的日志目录执行，verify.py 仅回放归档。
```sh
b=binding/build/race-proof
python3 -B parity/check_touch_exports.py --video --canvas-bin "$b/engine/bin" --official-mono-app "$b/touch-net/Godot_mono.app" --logs "$b/present3"
python3 -B logs/development/stable-4.8-video-cross/stock.py "$b/present3"
python3 -B logs/development/stable-4.8-video-holds/verify.py
```

官方普通版 Kotlin 与 .NET C# 无头事件一致。本地离屏 Metal 的 Mobile 与 Forward+ 各 safe、separate，C# 与 Kotlin/Native 双档包共 12 次退出 0。每次 26 帧，共 312 帧，其中暂停后连续读取的合成图 108 张。归档回放拒绝 108 次单帧单像素前景异常、48 个其他合成异常、12 次目标错报、144 个片源异常和 6 种事件交换。旧版 204 帧归档另行通过。共享桌面保护返回 Dedicated graphical session required. No engine launched.，未实测窗口绘制或系统最终呈现。
