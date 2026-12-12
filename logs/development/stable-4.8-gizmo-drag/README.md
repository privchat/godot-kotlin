# Godot 4.8-stable Gizmo 手柄实测

本轮使用同一 Godot 4.8-stable 源码提交 `6b1d9928daae3867beddb1110a99468b4b09cf34` 的后台窗口构建，以及从当前项目重新部署的 Kotlin/Native 调试绑定。真实 macOS 3D 编辑器使用 Apple M3 Max 的 Metal 渲染。测试将点按、按住移动、松手和右键取消送进编辑器根窗口的输入分发，观察器未见测试应用激活。

- 自定义手柄由 Kotlin 插件绘制，屏幕坐标由 3D 视口相机投影确定。第一次拖动把投影坐标送进 Kotlin 回调，松手后核对实际缩放。
- 第二次拖动改变缩放后，用右键走编辑器取消路径。Kotlin 收到起始 Variant 值，实际恢复上次提交的 X 缩放，Y、Z 保持原值。退出插件后 Gizmo 消失，实例、所有权和引用计数回到基线。
- 官方 Godot 4.8-stable 无头 Gizmo 对照通过两轮注册、重绘、卸载及清理。后台窗口回归另外覆盖上批七项流程。

测试只把输入送入测试进程。焦点及指针的前后采样见各次原始报告。P0-11 还保留原生对话框、Connections 原生子窗口指针和正式发行包的 LaunchServices 游戏窗口。

[测试快照及回归摘要](manifest.json) · [原始日志及验收帧](raw-logs.zip) · [后台引擎构建和复验方法](../stable-4.8-passive-desktop/README.md)
