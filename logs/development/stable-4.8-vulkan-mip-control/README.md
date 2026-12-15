# 4.8-stable 异步纹理读回对照 · 2026-12-15

Apple M3 Max，MoltenVK 1.4.2。使用[离屏构建](../stable-4.8-vulkan-local/README.md)和同一组探针。保留本地 Vulkan 设备与退出补丁，撤销 texture-async-mip-extent.patch 后重建普通版和 .NET 版。两轮 Kotlin 库及探针源码摘要一致，C# DLL 分别构建。官方二进制无头对照没有 GPU 设备。

| 读回实现 | Kotlin 和 C# 各自的 safe、separate 模式结果 |
|---|---|
| unfixed-baseline，原始读回逻辑 | 同步全部正确。异步仅 square 正确，wide、tall、thin、volume、multi_region、bc3 在更新前后均错误 |
| first，最小块尺寸修正 | 同步与异步在更新前后均为 7/7 |

反例模式 expected_bug=true 的退出 0 代表复现成功。原始实现右移后某一维可能为零，修正将其限制到至少一个纹理块。需要正确数据时可在上述用例使用同步读回，注意阻塞成本。官方窗口仍待验，此次没有改变绑定或发布引擎。

运行 python3 -B verify.py 复核 16 份日志。logs.zip 内 runs.json 记录命令、退出码和引擎摘要，inputs.json 记录探针输入。
