# 4.8-stable · 父控件裁剪变化后的静止悬停

2026-12-18，macOS arm64，6b1d9928d。官方 Kotlin 扩展和官方 .NET 上的 C# 对照均复现。旋转 90° 的父控件取消裁剪，悬停子控件局部 (75,15) 显示自定义提示，保持输入坐标不变并恢复裁剪。两帧后旧内容仍存活，命中仍指向已裁掉的子控件。safe 和 separate 各两次反例均退出 1。

可选引擎补丁 control-clip-repick.patch 随 --control-hover 应用。合并同帧更新，下一帧按视口 ID 和最新输入位置重新拾取。指针离开、视口销毁、嵌入窗口接管、禁用输入、鼠标捕获控件或当前视口拖动时不执行。四组修正构建释放旧内容并移除旧命中，解除裁剪后恢复命中，退出视口后无残留。原五状态移动测试八组通过。

复验使用 [启动保护构建](../stable-4.8-passive-v2/README.md) 的完整组合参数，重新生成补丁与编译源码 git diff 逐字节一致。构建 editor，module_mono_enabled 分别为 no 和 yes。运行
`python3 -B parity/clip-hover/headless.py ENGINE/bin Godot_mono.app LOGS`。
在归档目录执行 `shasum -a 256 -c SHA256SUMS` 和 `python3 -B verify.py`。

本次仅使用 SubViewport 与嵌入提示。未启动原生可见窗口，未修改官方二进制，未验证导出模板、物理指针、拖动期间裁剪切换或实际 GPU 像素。
