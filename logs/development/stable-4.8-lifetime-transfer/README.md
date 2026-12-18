# Godot 4.8-stable 双语场景释放与信号重连

2026-12-18，基线 ef2c5d846，官方普通版与 .NET 版 6b1d9928d，无头。两端各 8 个共享场景和 1 个信号驱动，18 次退出码均为 0。共享输出沿用原顺序约束，9 条预期错误来自重复连接及错误资源类型。

| 观测对象 | 每端数量 | 释放场景后四帧 Kotlin / C# 存活 | 结束时 |
|---|---:|---:|---:|
| null_slot、export_object、ref_life、logger_virtuals、audio_stream_virtuals、video_stream_virtuals | 7 | 0 / 7 | 0 / 0 |
| bind_meta、signal_ownership | 15 | 0 / 0 | 0 / 0 |

只保留实例 ID 或弱引用，另持有强引用作存活对照。测试副本在 .NET 端执行三轮 GC 和终结器等待，每轮后两端均等待四帧。不能据此推断自然回收延迟或其他对象的寿命。未改变游戏运行时。Kotlin 实例与连接创建释放计数平衡。

持久发送者连续替换 32 个接收者。每轮单次连接发两次只响应一次，延迟连接交付一次，再发一次后立即销毁接收者。下一帧旧 ID 失效，连接数回到初始值 Kotlin 0、C# 1。该差异保留。此项未测图形窗口关闭时的 GPU 回调。

从仓库根目录复核，先把 runs.zip 解到空目录，再运行 `python3 -B parity/lifetime-transfer/verify.py 解压目录/full`。实跑需要 APFS、已部署的 test-project 和同基线官方 C# 共享项目 godot-kotlin-csharp-work/project，执行 `python3 -B parity/lifetime-transfer/run.py 新输出目录`。原始命令和逐次退出码见 full/*.log。
