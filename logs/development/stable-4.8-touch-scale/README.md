# P0-12 · 双触控截图与视口拉伸

基线 7919bc1b7。项目根执行 python3 -B parity/check_capture_bounds.py、python3 -B parity/test_window_mips.py、python3 -B parity/test_mouse_frame.py。bounds.log 去除临时签名路径。官方 4.8-stable 编辑器及锁定 TPZ 内临时本地签名的 arm64 Debug、Release 模板各通过 73 项，进程均退出 0。两档共用日志所列 PCK。

旧脚本直接读取 (362,192) 与 (76,62)，且白色也能满足绿蓝两个单通道条件。新脚本通过控件、画布及视口拉伸变换取纹理坐标，检查不透明绿色与蓝色。触控事件仍使用视口局部坐标。保留既有 52 项，新增 21 项覆盖实际 SubViewport 和 SubViewportContainer 的 1、1.5、2 倍变换、两种画布偏移叠加，以及人工构造 Image 上的白帧、透明、错位与越界。未运行 GPU 绘制或原生窗口。下一步需独立桌面复核两语言和两档包的触控投递、实际纹理及释放。
