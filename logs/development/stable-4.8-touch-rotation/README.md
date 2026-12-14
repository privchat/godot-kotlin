# 2026-12-15 · 旋转子视口中的双指捕获

起点 673c6fcb7。官方 4.8-stable 普通版与 .NET 版无头运行相同输入。真实窗口使用 6b1d9928d 的非激活构建，Kotlin 和 C# 分别在 Metal Mobile、Forward+、OpenGL Compatibility 的 safe 和 separate 线程模式运行。每次有效采样均检查未激活、前台与指针未变。输入来自窗口 push_input，未操作桌面指针。

两个触点按住不同控件，容器顺时针旋转 90° 并缩放后交叉拖动。检查捕获仍属于原控件、局部位移随旋转改变而屏幕位移保持原值。抬起与取消后复用触点，命中新的控件。旋转后两块绘制区域左上角分别为 (160,196) 和 (233,36)，大小均为 12×14。

[原始日志与图像](pair.zip)包含 2 次官方无头结果、12 个有效窗口和 84 张图。在仓库根目录运行 `python3 -B parity/touch-resize/verify_rotation.py logs/development/stable-4.8-touch-rotation`，逐帧复算全部 10,483,200 个像素。旧版五阶段应用包归档仍可重放。

## 12 月 15 日双档应用补验

从 527674f1c 的源码和本轮校验修复导出。[apps.zip](apps.zip) 内 first 保留首次失败。两档各六组的七帧均与参考匹配，但旧校验器固定要求五张不同图。改为按场景预定义的阶段数核验唯一图像数量，保留逐帧匹配、输入和释放断言。重新导出并用 LaunchServices 后台启动，Debug 和 Release 都通过。

两档库 UUID 与 [352b11c0b 的官方双档产物](../stable-4.8-main-refresh/README.md)分别一致，PCK 在本轮两档间相同。本地签名检查通过。12 次旋转窗口的触控轨迹与 C# 相同，七项清理为零，回调平衡。每帧按 960×540 核对控件和背景，并与补齐背景后的 C# 画面逐像素比较。另有两次基本窗口测试。有效采样均未激活窗口，前台和指针未变。

复核命令为 `python3 -B parity/touch-resize/verify_rotation.py logs/development/stable-4.8-touch-rotation --apps`。双语与包内合计 168 帧。实体触屏、官方原版窗口与最终发行包仍待测。[发布预检](preflight.log)显示有效签名身份为零，公证配置查询退出 69，GitHub CLI 认证退出 1。仍需 Developer ID Application 证书及私钥、可用公证配置和私有 Actions 读取权限。
