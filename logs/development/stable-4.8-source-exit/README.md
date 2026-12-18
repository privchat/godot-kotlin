# 4.8-stable · 拖动期间关闭嵌入源窗口

基线 14676825e，2026-12-18。进入拖动后先释放无关窗口，要求原拖动继续有效。随后隐藏源窗口、从场景树移除、queue_free 或 free，立即在同一 SubViewport 新建另一扇源窗口重新拖动，检查目标局部坐标、投递次数以及所有实例释放。每项覆盖正常按下拖动和不可聚焦源调用 force_drag 两种入口。

官方 6b1d9928d 普通及 .NET 版均能复现关闭后仍在拖动、新源无法开始的情况。上次失焦补丁仅恢复普通拖动。不可聚焦源没有失焦通知，旧日志见 exit-force。新增 control-drag-source-exit.patch 在移除嵌入窗口后、清除 embedder 前检查该窗口自身是否持有拖动，若持有则取消。关闭旁边的无关窗口不触发取消。修正后 8 种路径均可再次投递至 (70,40)，无残留拖动。C# 与 Kotlin 共 8 组，官方反例和修正行为各 32 项。每次 Kotlin 创建和释放 24 个控件。

按[失焦修正构建](../stable-4.8-drag-focus/README.md)复跑。--control-hover 已包含新补丁。扣除 headless-local-metal.patch 后源码差异与组合补丁摘要一致。BIN 指本地修正编辑器目录，APP 指官方 .NET 应用。

```sh
python3 -B parity/clip-hover/headless.py --source-exit "$BIN" "$APP" checked
python3 -B parity/clip-hover/headless.py --window-only "$BIN" "$APP" packed-reference
```

按[双后端导出](../stable-4.8-focus-packed/README.md)在两种模板源码上追加同一补丁，重编双档，运行 export_metal.py --clip-drag。归档目录运行 python3 -B verify.py 验证脚本指纹、引擎和绑定 UUID、配对日志与错误对照。系统窗口及手动交互未测，保持官方程序不变。发行权限见[预检](../stable-4.8-paired-export/preflight.txt)。

Apple M3 Max 上 Metal 和 MoltenVK 修正模板各 Debug、Release，safe、separate 合计 8 组。包内 64 项源退出与 152 项窗口交互均与修正版 C# 编辑器一致。另有 240 条拖放路径，8 × 55 条双语 GPU 输出、8 次在途退出、4 次禁用设备通过。56 份篡改对照被拒绝。四份 PCK 摘要相同。未重新运行八步全量 CI。
