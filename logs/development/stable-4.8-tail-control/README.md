# 257×129 末级读回复验

基于 92d8953ad。使用 4.8-stable 源码构建的本地设备，[引擎差异](../stable-4.8-vulkan-mip-control/README.md)与前次一致。独立 GDScript 探针绕过语言绑定，不能作为官方窗口或 Kotlin/C# 双语验收。

同一提交队列先读 3673×12 单级纹理，再读 257×129 九级纹理。两份 RGBA8 都有 176304 字节。每轮更新两份输入，检查目标同步读回、两次回调、首份完整内容、目标前 176300 字节及最后一个像素。偶数轮让两份末像素相同，奇数轮不同。每个引擎分别用 safe、separate 各跑八轮。

| 读回路径 | 相同末像素 | 不同末像素 |
|---|---|---|
| 原始 Vulkan 读回逻辑 | 8/8 相符 | 0/8 正确，全部沿用上一份末像素 |
| 修正 Vulkan | 8/8 | 8/8 |
| 修正 Metal | 8/8 | 8/8 |

原始 rendering_device.cpp 在分发回调时复用同一字节数组。末级高度 129 右移 8 位为零，复制循环不写这一行。前一份的末像素恰好相同时，完整比较也可能通过。此前单次通过没有记录前一份内容，不能反推当时的具体路径。修正路径按至少一个块计算宽高。负对照退出 0 表示预期错误被稳定检出。

从项目根执行 python3 -B parity/texture-async-mip-readback/tail_control.py，参数 --original、--vulkan、--metal 指向三份引擎，--icd 指向 MoltenVK ICD，--logs 指向新目录。runs.json 记录脚本、ICD、引擎摘要和退出码。离线复核使用本目录的 python3 -B verify.py 和 shasum -a 256 -c SHA256SUMS。
