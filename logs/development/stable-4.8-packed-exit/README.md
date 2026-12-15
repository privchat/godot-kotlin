# Debug 和 Release 带未完成读回退出

2026-12-15，基于 eb99a6454。沿用[节点退出专项](../stable-4.8-device-exit/README.md)的可选 4.8-stable Metal 模板及 .NET 编辑器。官方编辑器导出临时项目，未改默认游戏入口。Apple M3 Max，无窗口。未触发系统窗口关闭，也不代表官方未打补丁的无头引擎有 GPU。

运行 parity/texture-async-mip-readback/export_metal.py，传入 --debug、--release、--mono、--official-mono-app 和 --logs。products.json 记录模板、PCK、签名校验与二进制标识。两档 PCK 相同，绑定库 UUID 不同。每次启动核对实际加载的主程序和绑定库。

两档保留禁用设备、safe、separate 三次常规运行，另在两种线程模式传入 --pending。包内节点提交 2×1 RGBA8 后直接请求场景树退出，退出前不主动 sync。四次均按顺序打印提交成功、回调一次、字节匹配、设备关闭，退出码 0，回调与实例计数归零。两次 .NET 编辑器对照通过相同 GDScript 函数调用 C# 脚本，结果相同。未测 C# 导出包。

离线复核用 python3 -B logs/development/stable-4.8-packed-exit/verify.py。发行签名、公证和远端 CI 仍需[独立凭据](../stable-4.8-queue-snapshots/preflight.log)。
