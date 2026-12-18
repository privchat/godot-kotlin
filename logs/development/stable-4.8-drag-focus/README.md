# 4.8-stable · 嵌入窗口拖放失焦

2026-12-18，基于 31f03a4ac。用官方 6b1d9928d 普通版及 .NET 版在嵌入窗口拖动中创建第三个可聚焦窗口。第三窗口获得焦点，源窗口失去鼠标捕获，松开后 gui_is_dragging() 仍为 true。四次均复现，记录 POST 后才由驱动显式取消清理。initial、post 为初查日志。此项仅在无头嵌入环境执行。

可选 --control-hover 组合新增 control-drag-focus-loss.patch，在嵌入源窗口失焦时仅对本地 gui.dragging 调用无目标取消，避免其他窗口共享的全局状态触发错误取消。修正构建四次均在松开前结束拖动，无投递。需要接收拖放的临时面板可在入树前设 unfocusable=true。已有或临时第三窗口收到 (65,30)，移回第二窗口仅第二窗口收到 (55,60)。缩小或平移再恢复的窗口仍收到 (70,40)。

按[组合构建](../stable-4.8-passive-v2/README.md)在带 headless-local-metal.patch 的构建缓存副本编译普通和 Mono 编辑器。去除该离屏驱动文件后源码 diff 与 metal_profile.py 生成结果逐字节相同，额外补丁反向应用预检通过。BIN 为重编目录，APP 为官方 .NET 应用。

```sh
python3 -B parity/clip-hover/headless.py --window-only "$BIN" "$APP" checked
python3 -B parity/clip-hover/headless.py --virtual-only "$BIN" "$APP" regression
```

两语言 × 两构建 × 两线程模式，每组 19 个窗口用例和 30 条既有路径。16 个进程退出 0。checked 中四次 Kotlin 各 45 个实例均释放。运行本目录 verify.py 复核。未替换官方引擎，未重新导出，未打开系统窗口。独立桌面待验 18 项原生窗口投递，焦点抢占反例不在用户桌面执行。
