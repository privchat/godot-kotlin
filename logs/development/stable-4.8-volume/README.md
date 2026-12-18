# 4.8-stable · 浮点三维纹理与双后端导出

基于 aeea7c127 的 Kotlin 双档库，复用[上轮 Metal 模板与命令](../stable-4.8-metal-formats/README.md)。6b1d9928d，Apple M3 Max。新增 R、RG、RGBA 的 16 位和 32 位浮点体纹理。逐级尺寸 13×7×5、6×3×2、3×1×1、1×1×1，共 495 个体素。检查 990、1980、3960、1980、3960、7920 字节，覆盖初始与更新内容、旧快照、非法层、RID 释放及设备关闭。

- product-pairs 为 Metal 原始与修正范围算法对照。Kotlin 和 C# 在原始算法下六种体纹理均复现直接异步差异，修正后与同步相符。Kotlin 逐级路径在两种算法下均正确。
- 按[临时 MoltenVK 步骤](../stable-4.8-vulkan-local/README.md)复跑，核对相同的 bottle SHA-256。构建日志、补丁和三份源文件摘要、设备库与可执行文件摘要见 logs.zip。首次应用漏掉无头入口，已补齐并与重新解包应用补丁的三份源文件逐字节比对，确认三份程序含无头入口。编译 Mono 编辑器和两种导出模板。使用同一版本的本地 Metal 与 Vulkan 修正构建，无系统安装。
- 分别运行 export_metal.py，输出 metal 和 vulkan。每个后端使用同后端 .NET 编辑器执行 textures-cs 与计算绘制对照。每个导出包在 safe、separate 各跑一次，13 个基础用例与 16 个扩展用例共 232 项，其中三维浮点 48 项。扩展格式、双纹理及复用结果逐行比对 C#，Kotlin 独立检查分级快照。四份 PCK 摘要一致。另有 8 次在途退出、4 次禁用设备对照。
- 在此目录执行 `shasum -a 256 -c SHA256SUMS`、`python3 -B verify.py`。同一物理 GPU 上两种 API，未涉及官方窗口交换链、其他显卡、Vulkan 零拷贝、XR、发行身份或远端 CI。未复跑全量 CI。
