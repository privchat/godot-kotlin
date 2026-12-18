# P0-07 · 场景释放后的对象寿命（2026-12-18）

官方 4.8-stable 双语无头 18 次通过。场景释放后观察 300 帧，Kotlin 首次采样已释放全部 22 个目标，C# 仍有 7 个存活，期间 GC 计数未变。强制回收后两端均归零。

每端 8 个场景及 32 次信号接收者替换。延迟释放涉及 export_object、null_slot、ref_life（两个）、logger_virtuals、audio_stream_virtuals、video_stream_virtuals。仅按实例 ID 观察，last=-1 表示首次采样已消失。每秒最多 60 帧，约 5 秒后再等 4 帧并执行三轮回收。结果不能推断自然回收上限或泄漏。游戏逻辑应在离场时显式解除订阅，避免依赖终结时间。

从仓库根执行 `python3 -B parity/lifetime-transfer/run.py binding/build/natural-new --natural`，输出目录须不存在。离线重查用 `python3 -B logs/development/stable-4.8-natural-lifetime/recheck.py`，包括错帧、计数倒退和已释放 ID 再现三个反例。
