# 2026-12-15 · 旋转子视口中的双指捕获

起点 673c6fcb7。官方 4.8-stable 普通版与 .NET 版无头运行相同输入。真实窗口使用 6b1d9928d 的非激活构建，Kotlin 和 C# 分别在 Metal Mobile、Forward+、OpenGL Compatibility 的 safe 和 separate 线程模式运行。每次有效采样均检查未激活、前台与指针未变。输入来自窗口 push_input，未操作桌面指针。

两个触点按住不同控件，容器顺时针旋转 90° 并缩放后交叉拖动。检查捕获仍属于原控件、局部位移随旋转改变而屏幕位移保持原值。抬起与取消后复用触点，命中新的控件。旋转后两块绘制区域左上角分别为 (160,196) 和 (233,36)，大小均为 12×14。

[原始日志与图像](pair.zip)包含 2 次官方无头结果、12 个有效窗口和 84 张图。在仓库根目录运行 `python3 -B parity/touch-resize/verify_rotation.py logs/development/stable-4.8-touch-rotation`，逐帧复算全部 10,483,200 个像素。旧版五阶段应用包归档仍可重放。此次七阶段尚未实跑导出包、官方原版窗口和实体多点触屏。发行授权仍见[预检](../stable-4.8-main-refresh/preflight.log)。
