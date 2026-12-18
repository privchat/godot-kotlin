# P0-09、P0-12 · 双档包内 GPU 与交互复验

2026-12-19，macOS arm64，基线 c81170eba。沿用[双档导出](../stable-4.8-mixed-watch/README.md)的绑定和官方产物清单。验证器对照库哈希、产品 UUID 和各进程实际加载的模板及绑定。此次专用离屏模板及测试 PCK 与正式应用分开。

- 官方 Godot 4.8-stable 普通版及 .NET 版无头运行嵌入窗口。指针不动且旧目标已被覆盖时两者仍会投递给旧目标。官方对照通过表示复现了此行为。另跑两语言、原版及本地保护版、两种渲染线程共八组。修正只适用于本地保护版，详见[覆盖投递](../stable-4.8-overlap-drop/README.md)。
- Apple M3 Max 使用 Metal 与 MoltenVK 本地离屏引擎。Debug、Release 各跑 safe 和 separate，176 张接收区 PNG 逐张与 C# 对照，352 个状态快照和 440 项纹理检查。图像由实际控件矩形绘制，不能证明系统窗口可见性。
- 归档复核新增每组 36 个整数及 24 个归一化纹理数组与体纹理用例，共 480 次对照。核对命令、线程、回调、同步及异步回读、更新与释放。对 16 份包内日志分别篡改回调线程、包类型、渲染模式、探针参数及 RID 释放状态，80 次均须被拒绝。另拒绝 32 次异常投递。
- [预检](preflight.txt)中窗口驱动在启动前退出 1。共享桌面未操作鼠标或焦点，需独立桌面实测原生窗口及呈现。有效签名身份为零，须配置 Developer ID Application 及私钥和公证凭据，未提交公证。gh 认证失败，远端 Actions 待授权核对。

从仓库根目录离线复核用 `python3 -B logs/development/stable-4.8-drop-refresh/verify.py`。重新采集需要本机已有的引擎及空输出目录。

```sh
e=logs/development/stable-4.8-drop-refresh
b=binding/build/metal-dec18
app="$PWD/binding/build/stable-run-1797348022/managed/editor/Godot_mono.app"
python3 -B parity/clip-hover/window_pair.py --official-only --official-mono-app "$app" --logs "$b/refresh-official"
python3 -B parity/clip-hover/headless.py --window-only "$b/passive/roundtrip/removal/engine/bin" "$app" "$b/refresh-threads"
zsh "$e/control.sh" refresh
zsh "$e/run.sh"
python3 -B -m unittest discover -s parity/clip-hover -p 'test_*.py'
```

本次 Metal Release 在 separate 中断。确认进程退出后用同一导出包执行 resume.py，七组退出码见 resume.log，未将中断的外层命令计为通过。复验以完整归档与 verify.py 为准。
