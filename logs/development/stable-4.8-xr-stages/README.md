# Metal 双队列绘制阶段计时

2026-12-14，main 基线 6a03a89e1，Apple M3 Max。Godot 4.8-stable 源码 6b1d9928d，使用[非激活构建](../stable-4.8-word-hover/inputs.json)与本地签名模板。本轮新增测试扩展测量，未改产品库、官方程序和工具锁。

## 结论与适用范围

在 Kotlin、C#、Debug、Release 四个入口各跑 Metal Mobile 的 safe 和 separate 模式。每个入口使用 Godot 主设备与本地设备的两条不同 Metal 队列。每个窗口两轮串行提交、八轮并行提交，交换先提交的队列。16 轮串行对照没有重叠。64 轮并行提交均观察到一个队列的顶点阶段与另一个队列的片元阶段有正时长交集。交集在本次采样中从 36333 到 905417 个原生时间戳单位不等，见[逐轮复算](verified.log)。

这证明同一 GPU 的两条队列在本次负载下出现绘制阶段时间区间重叠。时间戳无法证明每个 GPU 核心逐周期同时运行，也不保证任意负载都会重叠。XR 接口由 Kotlin 或 C# 模拟。测量命令由测试扩展直接编码到 Godot 提供的 Metal 队列，使用两张实际导入的密度图和独立的颜色附件。没有测量两个 SubViewport 自身的绘制重叠。跨物理 GPU、Vulkan 和真机 XR 仍待验。

## 测量与复核

- [原生探针](../../../parity/xr-vrs-metal/stages.h)在两个编码器上分别采集顶点开始、顶点结束、片元开始、片元结束四个时间戳。对照轮等待首个命令缓冲区完成后才提交另一个。其余轮提交完两个再等待。每轮都等两端完成再回收，不引入无同步的共享写入。
- [离线复算](../../../parity/metal_stages.py)直接从 160 行 METAL_STAGE 重建各轮区间，双向计算交集，每轮最多计一次。不以 CPU 提交耗时或整段命令缓冲区时间代替阶段交集。要求串行对照无重叠，每个窗口至少一轮有重叠，核对原生统计。拒绝零值、错误哨兵、倒序和缺失记录。以独立实现重算 160 个着色器输出像素的 RGBA。
- 重新核对[密度图交接和释放](../stable-4.8-xr-dual/README.md)的 392 张主设备图和 16 张本地设备图。八个验收窗口和双档基础交互均使用非激活观察器。官方普通版及 .NET 共四次无头对照只验证无 GPU 时的行为。两档应用实跑使用 LaunchServices。之前的整套 CI 和官方双档 130 个场景不重复计入本次运行。
- windows.zip 保留原始时间戳、PNG、签名检查和退出日志。pilot 目录保留首次测试扩展构建时参数读取函数缺少右括号的失败记录，修正后正式构建通过。单测额外拒绝串行对照重叠、只有整体时间范围相交、像素错误和统计不一致的样本。

## 复跑

沿用[双队列验收命令](../stable-4.8-xr-dual/README.md#复核)，使用新的输出目录。实际绘制阶段计时要求 Metal 支持阶段边界计数器采样，不能用无头结果替代。离线复核需 Python 和 Pillow。

```sh
set -e
e=logs/development/stable-4.8-xr-stages
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B -m unittest -v parity.test_metal_stages
python3 -B parity/verify_xr_dual.py "$e" | diff - "$e/verified.log"
```

## 发布条件

[预检](preflight.log)有效签名身份 0，公证配置 godot-kotlin 查询退出 69，GitHub CLI 认证检查退出 1。仍需 Developer ID Application 证书和私钥、公证配置以及私有仓库 Actions 读取授权。SSH 推送和本地应用签名完整性均不能证明正式签名、公证或 Apple Silicon 远端 CI 已完成。
