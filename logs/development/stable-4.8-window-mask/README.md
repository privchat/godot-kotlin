# 4.8-stable · 双窗口拖放的图像与事件检查

2026-12-18，基线 6f11a6c08。原验收要求所有 PNG 不同，但截图在恢复布局和释放指针前采集，改变接收策略不会改变绘制。修正为组内图像一致、组间必须不同，其他驱动默认仍要求全部不同。接收区逐像素核对 160×160 图片，不再仅采样 (90,60)。事件仍按各自模式独立核对。

| 采集时状态 | 绿色区域，右下不含 | 释放时行为，修正构建 |
|---|---|---|
| normal、reject、ignore、reenable | (20,20) 到 (120,120) | 依次接收、拒收、取消、恢复接收 |
| clip、restore | (20,20) 到 (50,120) | 取消、恢复接收 |
| shift | (30,40) 到 (130,140) | 接收，目标局部 (60,20) |
| shift_out | (100,20) 到 (160,120) | 取消 |

官方和可选修正版在两种语言、两种线程模式下各跑八种嵌入窗口拖放，共 64 行。官方 clip、ignore、shift_out 仍投递，修正构建取消。另以[本地离屏构建](../stable-4.8-bc/README.md)直接取接收控件及父控件的矩形，用 GPU 剪裁绘制，Metal 和 MoltenVK 合计 64 张图，每张两次异步快照在设备关闭后核对，破坏一个像素的 64 张反例全部拒绝。图像是独立绘制的对照，未测原生窗口合成、焦点或系统事件。保留 Vulkan 模板拒绝 --path 的日志，改用同后端 Mono 编辑器运行两端。未启动原生窗口。

从项目根运行，APP 是官方 .NET 应用，M 是本地 Metal 构建目录，V 是本地 Vulkan Mono 编辑器可执行文件，ICD 指向 MoltenVK 清单，BIN 为带布局修正的引擎目录。输出目录必须不存在。

```sh
python3 -B parity/clip-hover/test_guard.py
python3 -B parity/clip-hover/headless.py --window-only "$BIN" "$APP" final
python3 -B parity/clip-hover/mask.py "$M/after" "$M/after-mono" "$APP" metal
DYLD_LIBRARY_PATH=/opt/homebrew/lib python3 -B parity/clip-hover/mask.py "$V" "$V" "$APP" vulkan "$ICD"
python3 -B logs/development/stable-4.8-window-mask/verify.py
```

独立桌面后续使用[原生双窗口入口](../stable-4.8-window-drop/README.md)和带布局修正、启动保护的构建，按本表八种模式检查。保留前台与指针不变的要求。
