# P0-12 · 设备状态和纹理回调顺序

2026-12-19，主目录 main，基线 73820be5d，Apple M3 Max。运行 python3 -B logs/development/stable-4.8-gpu-control/verify.py 可复核归档。logs.zip 分目录保留每次运行的命令、退出码、引擎与输入摘要及原始输出。复跑沿用 [106 项命令](../stable-4.8-window-106/README.md)，输出目录前缀改为 strict-control-。

此前设备关闭对照会接受额外的线程、异步回执、普通或压缩立方体日志，甚至同时接受 rd=false 与 rd=true。现要求唯一设备声明。两阶段共用检查还要求基础传输和格式传输各先收到所属线程记录，基础结果结束后才允许进入格式传输。执行期间加入的顺序判据已用最终版本完整回放全部 24 次日志。另用上一版双档导出归档 stable-4.8-mip-owner/verify.py 复核通过。

| 环境 | 实跑结果 |
|---|---|
| 本机 4.8 修正 Metal、MoltenVK | Kotlin/C# × safe/separate 各 106 行，两后端共 848 行符合预期，每次 318 个回调 |
| 本机未修正 Metal | 4 × 106 行符合反例预期，已知非方形异步差异仍可复现 |
| 官方普通版、官方 .NET 和本地禁用设备 | 12 次无设备对照均未运行 GPU 探针 |

24 次均退出 0。另对每个无设备日志注入 5 种错误，每个有设备日志重排线程标记 3 次，96 次均拒绝。未运行原生窗口和全量 CI。官方无头对照不证明官方窗口 GPU 通过。

同次预检只有一个 console 登录，未使用共享桌面。security find-identity -v -p codesigning 返回 0 valid identities，gh auth status 未成功。签名与公证仍需 Developer ID、私钥和公证配置，远端 CI 仍需 Actions 读取权限。
