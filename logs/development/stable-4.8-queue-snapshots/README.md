# 2026-12-15 · 设备关闭后的跨队列快照

基线 0396baa3e。按[双档模板命令](../stable-4.8-metal-products/README.md)重新导出并运行。沿用 4.8-stable 的四补丁无窗口引擎和官方 .NET SDK。只有专项启用 GODOT_KOTLIN_QUEUE_SNAPSHOTS=1。GDScript 驱动调用局部设备的异步读回，设备由 Kotlin 或 C# 脚本创建和释放。没有测试 Kotlin 独有的异步回调封装。

生产者与接收者交换 37 和 59 像素宽度。生产者退出后，接收者对导入纹理排队读回，提交前不得收到回调，同步后恰好一份。重绘后再次读回。关闭两个设备后分别核对原图和新图。Debug 与 Release 各跑 safe 和 separate，16 份异步快照、40 份绘制摘要与按色块计算的预期和同版本 C# 记录一致。另有两次禁用对照。

六次包内运行均通过 DYLD_PRINT_LIBRARIES 核对模板与 Frameworks 中的库属于同一进程，路径及 UUID 符合导出报告。日志仅保留这两项加载记录。snap1 首次使用 /var 临时路径，加载器报告 /private/var，严格检查拒绝。snap2 在导出前解析真实路径，未放宽比较。

运行本目录 verify.py 可复核 logs.zip。26 个离线反例覆盖错档 UUID、缺失加载记录、错误目录、重复和损坏的快照。未替换真实签名包。预检 preflight.log 依次为一个控制台、零个有效签名身份、godot-kotlin 公证配置查询退出 69、GitHub CLI 认证退出 1。未操作桌面。官方可见窗口、Developer ID 公证和远端 Actions 未通过本轮验收。
