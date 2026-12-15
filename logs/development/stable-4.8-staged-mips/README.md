# 4.8-stable · Kotlin 逐级纹理快照

在创建本地设备的线程上调用 `local.readStagedMipChain(this, texture, layer)`。输入为可复制的单采样 RGBA8 UNORM 二维、二维数组或三维纹理，或 BC3 UNORM 二维及二维数组。仅在设备空闲、独占且无待提交工作时使用。返回的 PackedByteArray 按 mip 从大到小排列。源 RID 仍由调用方释放。

对每一级创建单级纹理并执行 GPU 复制，各自排队异步下载，按级号收集回调，统一 submit、sync 后释放临时资源。会阻塞调用线程并占用额外 GPU 内存。需要实时异步调度的应用仍须处理原接口的限制。原 textureGetDataAsync 和 C# 对照实现均未改动。

## 对照方法

- [构建差异](../stable-4.8-vulkan-mip-control/README.md)。staged-original 保留原始读回逻辑，staged-fixed 使用修正，均为离屏 MoltenVK。staged-metal 使用修正后的离屏 Metal。官方普通版与 .NET 无头进程仅验证没有设备，不算 GPU 通过。
- 每组 safe 和 separate 分别检查 square、wide、tall、thin、volume、multi_region、bc3。逐字节核对初始和更新后的最末层，双层纹理还验证第零层不变。更新后重读旧快照，并拒绝越界层。原始路径 Kotlin 和 C# 同为 1/7，新接口 7/7。修正路径均 7/7。
- C# 直接对照原始接口。新接口使用相同的独立生成输入验证，无 C# 同名接口。普通二维非数组输入未单列实测。未覆盖实体窗口、跨 GPU 或签名发行。

## 导出与离线复核

在主目录依次执行 python3 -Bu dev.py build、export-macos、export-macos-release（后二者替换 build 参数）。官方两档各 65 场景通过。另用 parity/texture-async-mip-readback/export_metal.py 在修正后的 Metal、MoltenVK 两种临时模板运行 Debug 和 Release，各档 safe、separate 均为 7/7，共 56 组。还核对了待处理回调退出、计算与绘制对照、两档 PCK 一致和绑定库 UUID 不同。官方导出结果和临时 GPU 结果分开记录。

在此目录执行 shasum -a 256 -c SHA256SUMS 和 python3 -B verify.py。logs.zip 包含三轮编辑器日志、两组 GPU 导出日志、官方导出摘要与构建记录。
