# 2026-12-15 · Kotlin 与 C# 脚本回调跨设备释放

基线 25a088807，Godot 4.8-stable 6b1d9928d，Apple M3 Max。官方引擎的无头模式未提供 GPU，普通版和 .NET 版均拒绝无设备捕获，读取为空，关闭返回 false。官方 Debug 和 Release 导出各 65 个场景退出 0，清理计数为零。下列 Metal 结果来自[可选源码构建](../stable-4.8-headless-metal/README.md)。

在[上一轮独立读回](../stable-4.8-queue-snapshots/README.md)之外，Kotlin 与 C# 脚本分别通过自己的 TextureGetDataAsync 回调保存字节，要求提交前无回调、同步后新增一份。每个接收者最多保留两份。无效 RID、关闭前提取、第三份请求、关闭后请求及耗尽后提取均拒绝或返回空。关闭两个设备后、脚本节点销毁前按顺序取回红色原图和洋红色重绘图，与 GDScript 读回和独立像素哈希比较。

两种线程模式和两种生产者顺序下，Kotlin 编辑器 8 份、Kotlin Debug 与 Release 包合计 16 份均与 C# 参考脚本一致。每次包内 GPU 运行的 Kotlin 回调调用计数为 34，连接、持有值和实例清零。六次包内运行核对加载镜像，绑定库 UUID 和部署摘要与本轮官方导出对应。两类包使用不同模板与场景，未把自定义模板的 GPU 结果计入官方结果。

复跑依次执行 python3 dev.py build、export-macos、export-macos-release，再按[双档命令](../stable-4.8-metal-products/README.md)运行 export_metal.py。编辑器使用 parity/compute-readback/run.py 的 stage_projects 暂存项目，按 lang-controls 日志首行执行。可选 GPU 组启用 GODOT_KOTLIN_QUEUE_SNAPSHOTS=1 和 GODOT_KOTLIN_HEADLESS_METAL=1。运行本目录 verify.py 离线复核 logs.zip。实体窗口仍需独立会话，[发行身份、公证及 Actions 授权](../stable-4.8-queue-snapshots/preflight.log)未补齐。
