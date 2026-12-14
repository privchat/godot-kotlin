# Godot 4.8-stable · macOS 原生弹窗关闭与快捷键派发

2026-12-14，main 基线 f83db8a33，Apple M3 Max，Godot 6b1d9928d。官方普通版与 .NET 版进行无头对照。真实弹窗使用同提交、非激活式的可选引擎及配套模板。未覆盖官方安装包，也未修改 Kotlin/Native 绑定。

## 故障和修复

[原始记录](routing.zip) 的 before 目录包含修复前 12 个窗口的结果。Metal Mobile 与 Forward+ 的 separate 模式在 Kotlin 和 C# 中均于改键后异常退出，监视器记录 child_exit=11。另八组通过。[四份崩溃摘要](crash-summary.json)显示线程 0 从 NSWindow 关闭通知进入 Metal 绘制，在 MDCommandBufferBase::_render_clear_render_area 中收到 SIGSEGV。独立渲染线程在本版 Godot 仍为实验功能。

源码路径为 DisplayServerMacOS::delete_sub_window → windowWillClose → window_destroy → RenderingDevice::screen_free。释放交换链会执行 _flush_and_stall_for_all_frames，可能在排队的绘制尚未结束时再次结束当前帧。[可选补丁](../../../patches/godot-4.8-stable/macos-subwindow-render-sync.patch)在拆除原生内容视图前等待已有渲染命令完成，等待发生在显示锁外。只在使用 RenderingDevice 且当前线程不是渲染线程时同步。没有屏蔽清屏、关闭独立线程或将弹窗改成内嵌。补丁以外的引擎组合保持不变，四个构建目标均与 [合成补丁摘要](inputs.json) 核对。

## 验收方法

两个语言脚本通过相同 Button、Shortcut 和 InputEventKey 实例操作各自工程。向 Viewport 发送成对的按下与松开事件，统计真实 pressed 信号。十个观察点如下。

|操作|累计触发|
|---|---:|
|F2 首次绑定|1|
|改绑到 F3 后按 F2|1|
|按 F3|2|
|F3 的 echo 事件|2|
|禁用按钮后按 F3|2|
|隐藏按钮后按 F3|2|
|显示按钮且仅隐藏提示里的按键后按 F3|3|
|解除绑定后按 F3|3|
|重新绑定按 F3|4|
|释放按钮，再将原快捷键改回 F2 并按下|4|

官方双语无头对照在补丁构建前后都检查以上十点。无头不计作原生弹窗。窗口另验证指针原地改键、旧快捷键断开、显示说明和纯快捷键、解绑消失、移出再进入、自定义提示抑制及释放。四张图分别为原始、更新、普通提示、仅快捷键。系统输入只做观察，按键和指针事件均在进程内发送。计入的窗口必须未激活且前台和指针不变。不同渲染器间不要求逐字节相同。

## 本轮结果

修复后 12 个双语窗口、12 个包内快捷键窗口及两个启动点击拖放窗口全部通过，退出码均为 0。另排除 2 次前台变化和 4 次指针变化，测试窗口均未激活。六种模式中每种分别比较 Kotlin、C#、Debug、Release 的四张图，共 96 张。双档均严格校验本地签名、绑定身份、清理七项和回调平衡，PCK 摘要同为 1777c41d5297b925c7b2063981d6b053bc13dd519e90d2cdeb80f3f3855cbbec。Debug 和 Release 绑定 UUID 与上一轮官方包相同。

## 复跑

从仓库根目录运行。ENGINE 指向锁定提交的本地引擎源码，P 指向按合成补丁构建的四份二进制，MONO_APP 指向锁定的官方 .NET 应用。构建使用 BUILD_NAME=kotlin_passive、macOS arm64、metal=yes、vulkan=no、optimize=none、debug_symbols=no、scu_build=yes、scu_limit=12、-j5。editor 的 .NET 变体增加 module_mono_enabled=yes，模板分别为 template_debug 和 template_release。

~~~sh
D=$(mktemp -d)
python3 -B parity/metal_profile.py --editor-preview --interactions --local-device --button-shortcuts "$ENGINE" "$D/combined.patch"
python3 -B parity/shortcut-tooltip/run.py --threads --compatibility --engine "$P/ordinary" --mono "$P/mono" --official-mono-app "$MONO_APP" --logs "$D/pair"
GODOT_KOTLIN_WAIT_QUIET=1 python3 -B parity/macos_launchservices.py --debug-engine "$P/debug" --release-engine "$P/release" --shortcut-tooltip "$D/pair/result.json" --logs "$D/apps"
E=logs/development/stable-4.8-shortcut-routing
(cd "$E" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/shortcut-tooltip/verify_routing.py "$E"
~~~

## 发布限制

[预检](preflight.log)显示有效签名身份 0，godot-kotlin 配置公证查询退出 69，GitHub CLI 认证状态退出 1。仍需 Developer ID Application 身份和私钥、有效公证配置以及远端 Actions 读取权限。官方发行版窗口行为仍待上游复验。此前[官方包内 130 个场景](../stable-4.8-media-gl/README.md)和[八阶段全量无头回归](../stable-4.8-main-ci/README.md)已离线复核，本批未重跑整套。
