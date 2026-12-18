# 点击和拖放后画面 · 4.8-stable 离屏复验

基线 dc7135ec5，沿用[本地补丁引擎](../stable-4.8-graph-canvas/README.md)。时间 2026-12-19。命令在主目录执行，输出使用未占用的目录。

```sh
b=binding/build/race-proof
python3 parity/touch_canvas.py --mouse --bin "$b/engine/bin" --sdk "$b/touch-net/Godot_mono.app" --logs "$b/mouse-off3"
python3 -B parity/test_mouse_frame.py
```

[构建、日志、PNG 和摘要](runs.zip)。首次 C# 临时项目缺 KFormat.cs，已加入真实参考实现的依赖。最终 Kotlin/Native 与 C# × Mobile 和 Forward+ × safe 和 separate 共 8 次退出 0。复用 test-project/scene/mouse_probe.gd 的三控件与事件序列，临时驱动使用独立 SubViewport.push_input 和离屏绘制替代系统窗口及系统事件传输。点击 (20,20) 一次，源点 (20,30) 拖到目标 (50,40)，目标接收 payload。8 份事件记录及 960×540 PNG 哈希各自一致。逐图核对三个蓝色控件内部和边界外侧。历史 Debug、Release 帧及缩放对照通过，各拒绝 13 种异常。

共享桌面没有启动原生窗口。仍须在独立桌面用官方引擎及双档应用验证窗口输入、焦点与呈现。沙箱外只读预检 security find-identity -v -p codesigning 返回 0 valid identities found，gh auth status 退出 1。未能执行 Developer ID 签名和后续公证，公证凭据未验证。未能用 gh 核实私有仓库 Actions 结果。
