# 官方 4.8-stable 点击和拖放对照

2026-12-19，代码基线 43b9c13f2。使用签名检查通过的 4.8.stable.official.6b1d9928d 与 4.8.stable.mono.official.6b1d9928d，以及已校验的官方 macOS 模板。[命令、进程日志和结构化结果](runs.zip)。

```sh
b=binding/build/race-proof
python3 -B parity/check_touch_exports.py --mouse --official-mono-app "$b/touch-net/Godot_mono.app" --logs "$b/mouse-stock1"
python3 -B logs/development/stable-4.8-mouse-stock/compare.py
```

Kotlin 与 C# 编辑器、Kotlin/Native Debug 与 Release 应用四次退出 0。独立子视口内点击 (20,20) 一次，拖放从 (20,30) 到目标 (50,40)，三个控件的行为记录与 C# 一致。两档各排除 429 个 Kotlin 源文件，移开临时源项目后启动应用内可执行文件，七项清理计数为零、连接平衡。

[跨批核对](compare.log)覆盖这 4 次和此前本地 Metal 的 16 次编辑器及 8 次包内运行。仅移除已验证的 GPU 帧保存行，事件记录一致，两档各自绑定 UUID 和清理结果一致。官方无头运行未读回图像。系统指针、原生窗口拾取和 LaunchServices 呈现仍需独立桌面。
