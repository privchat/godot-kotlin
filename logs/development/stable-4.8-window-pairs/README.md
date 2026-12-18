# 4.8-stable · 窗口与包内双纹理测试

2026-12-18，基于 dc6e53f64。窗口 run.py 和 LaunchServices --compute-readback 现在必须同时出现 46 个分级读回结果、8 对独立设备传输、同设备交替更新的 12 份释放后快照。原始算法仅用于负对照。LaunchServices 只接受全部正确。官方版无头解析包内注入脚本退出 0。

Apple M3 Max 局部 Metal 构建使用 6b1d9928d 和[此前的离屏入口](../stable-4.8-window-mips/README.md)。沿用该文档的 check_package.py、两条 headless_metal.py 命令，分别在新建目录 before 与 after 记录原始和修正算法。Kotlin Debug 和 C# 各跑 safe、separate。每组原始算法只有 4/8 对和 6/12 份正确，修正后 8/8 和 12/12。另有八次官方或禁用设备对照。16 次进程均退出 0。运行 python3 -B verify.py 复核 logs.zip，216 次删行、重复和错误关闭标记均被拒绝。

本轮仅改验收代码。没有启动原生窗口、LaunchServices 或重新导出。独立桌面、官方双档窗口、MoltenVK 及跨设备结果仍待复验。签名、公证和远端认证条件见根 TODO 的 P0-13、P0-14。
