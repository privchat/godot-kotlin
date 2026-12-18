# 官方双语视频事件与离屏 Metal 对照

基线 aa0a41b90。[实跑日志、截图与导出清单](runs.zip)。修复窗口脚本仅向渲染端传递 --video-file 的问题。官方普通版 Kotlin、官方 .NET C# 的无头进程均为 4.8.stable 6b1d9928d，均退出 0。使用同一无声片和固定 60 fps，三个阶段均先记录纹理累计更新 5、17、29，再记录暂停三帧，最后一次结束。两条官方路径只检查事件。

本地离屏 Metal 的 Mobile 和 Forward+ 各 safe 与 separate，C# 与 Kotlin/Native Debug、Release 包共 12 次退出 0。每次七事件与官方 C# 相同，156 帧通过。归档复验拒绝六种相邻事件交换及 144 个时间戳和像素异常。共享桌面保护返回 Dedicated graphical session required. No engine launched.。未验原生显示、声音和系统输入。

在仓库根目录选用新的日志目录。stock.py 在前一步目录中追加官方普通版日志，verify.py 只读取归档。
```sh
b=binding/build/race-proof
e=logs/development/stable-4.8-video-cross
python3 -B parity/check_touch_exports.py --video --canvas-bin "$b/engine/bin" --official-mono-app "$b/touch-net/Godot_mono.app" --logs "$b/video-cross1"
python3 -B "$e/stock.py" "$b/video-cross1"
python3 -B "$e/verify.py"
```
