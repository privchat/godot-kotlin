# 2026-12-15 · macOS 窗口启动保护

[前次失败](../stable-4.8-clip-hover/README.md)只记录了激活和子进程退出 15，无法确定触发激活的具体调用。检查发现旧版直到 show_window 才设置 no_focus。OS_MacOS_NSApp 先设置 Regular，GodotWindow 在注册前还会允许窗口成为 key 或 main。

[新增可选补丁](../../../patches/godot-4.8-stable/macos-passive-startup.patch)只在 GODOT_KOTLIN_PASSIVE_WINDOW=1 时使用 Accessory 策略，若策略未生效或应用已激活则退出 75。主窗口与子窗口从创建起拒绝 key 和 main 身份。Accessory 本身不能保证应用绝不激活。正式 Godot 安装包未改动。

[监视器](../../../parity/macos-passive/watch.swift)在启动前核对可执行文件标记和参数。旧版二进制、禁用环境变量、缺失或重复的应用参数返回 78。标记仅用于兼容性检查，不证明运行时行为。依赖该监视器的旧版非激活构建均需叠加启动补丁并重编。

在[关闭同步构建](../stable-4.8-shortcut-routing/inputs.json)的三份临时引擎源码上应用相同补丁，核对两个平台源文件逐字节一致。BUILD_NAME=kotlin_passive，SCons 参数为 platform=macos arch=arm64 scu_build=yes vulkan=no optimize=none，editor 分普通与 module_mono_enabled=yes，template_debug 和 template_release 均关闭 Mono。[构建日志](build.zip)和[无头版本](versions.log)覆盖四个目标。

[预检](preflight.log)按每个目标运行六种组合，16 次拒绝，8 次允许，均未创建子进程。复验用 xcrun swiftc 编译 watch.swift，再运行 `python3 parity/macos-passive/check_startup.py WATCH OLD_ENGINE NEW_ENGINE`。应用形式以临时测试包验证参数和路径读取，未调用 LaunchServices。

尚待独立图形会话复验注册、窗口创建、提示框关闭与前台变化，未重跑可见窗口。签名、公证和私有 Actions 仍需[发行预检所列条件](../stable-4.8-touch-rotation/README.md)。
