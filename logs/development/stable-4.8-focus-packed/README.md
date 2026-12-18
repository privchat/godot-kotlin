# 4.8-stable · 导出包拖动失焦回归

2026-12-18，基线 2a8f4da52。普通和 .NET 编辑器通过同一份 window_drag.gd 测试 19 项嵌入窗口操作。官方 6b1d9928d 的四次运行均复现第三窗口抢占焦点后，松开按钮仍在拖动。驱动先记录 POST，再显式清理。修正构建四次均在失焦时取消。无需抢占焦点的临时接收窗口在入树前设置 unfocusable。

按[编辑器对照](../stable-4.8-drag-focus/README.md)运行 --window-only 并保存为 packed-reference。沿用[包内对照](../stable-4.8-paired-export/README.md)两个后端的本地模板源码，追加 control-drag-focus-loss.patch，重编 template_debug 和 template_release。用相同 export_metal.py --clip-drag 命令分别指定两个后端输出目录 metal 和 vulkan。该参数现同时执行虚方法检查和嵌入窗口检查。Kotlin 导出包与修正版 C# 编辑器逐行核对每次投递、接收方局部坐标、失焦状态和释放。C# 窗口对照运行在无头编辑器，并非 C# 导出包。

在本目录运行 python3 -B verify.py 和 shasum -a 256 -c SHA256SUMS。inputs.sha256 为本次被测脚本指纹，应在本提交复核。此次没有运行系统窗口、全量 CI 或正式签名。设备为同一 Apple M3 Max，使用本机离屏补丁与临时 MoltenVK。发行及远端限制见[权限记录](../stable-4.8-paired-export/preflight.txt)。

实跑结果为 Metal、MoltenVK 各 Debug 和 Release，safe 与 separate 共 8 组，每组 19 项窗口行为和 30 条既有虚方法路径均通过。每组 45 个窗口控件实例全部释放。8 组各 55 条纹理与传输记录与 C# 一致，另核对 8 次在途退出和 4 次禁用设备。四份 PCK 摘要均为 f2571e7baac5e3c36f2f0da25c6323bc12eb25810063916ee78edcb3a496a3d5。对每组分别篡改拖动状态、接收坐标和实例释放计数，24 份反例全部拒绝。
