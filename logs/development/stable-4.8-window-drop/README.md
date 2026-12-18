# 4.8-stable · 双窗口投递与像素检查入口

2026-12-18。运行 `python3 -B parity/clip-hover/headless.py --window-only "$BIN" "$MONO_APP" "$LOGS"`。同一脚本的嵌入路径在两个窗口间按实际位置差计算移动量。固定相对位移曾让源负载变成 200,40，修正后为 20,30，目标局部坐标 70,40。正常、裁剪、恢复、主动拒收四例 × 双语 × 两线程 × 两构建共 32 行。官方四组保留裁剪误投，修正构建四组取消过期目标。每次 Kotlin 运行释放全部八个实例。归档内执行 `shasum -a 256 -c SHA256SUMS` 和 `python3 -B verify.py`。

## 原生待验

仅在已确认的独立图形会话中，为该命令设置 GODOT_KOTLIN_DEDICATED_DESKTOP=1。该变量是操作者声明，无法创建或探测独立桌面。使用第二版保护构建执行
`python3 -B parity/clip-hover/window_pair.py --engine "$BIN/godot.macos.editor.arm64" --mono "$BIN/godot.macos.editor.arm64.mono" --official-mono-app "$MONO_APP" --logs "$NEW_LOGS" --compatibility`。

原生分支向接收窗口注入引擎内部悬停位置，将捕获事件送回源窗口。要求两窗口不嵌入且无焦点，正常像素为绿色，裁剪后为红色，两语言图像一致。核对 12 组真实窗口记录及监控器前台和指针状态。未运行该分支，未验实体鼠标。本轮只核对未声明环境时拒绝启动与历史激活日志拒绝路径。
