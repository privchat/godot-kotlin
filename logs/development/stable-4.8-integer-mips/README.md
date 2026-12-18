# Godot 4.8-stable · 整数纹理逐级读回

基线 e6c546fdd，2026-12-18，Apple M3 Max。首次 R8_UINT 抛出 Unsupported staged readback format，进程退出 1，见 before.log。Kotlin 的 LocalRenderingDevice.readStagedMipChain 已增加 18 种整数格式，覆盖 R、RG、RGBA 的 UINT、SINT，各 8、16、32 位。按通道位宽计算每个 texel 的字节数，返回原始字节，不对符号位或颜色进行转换。要求独占空闲的本地设备、单采样、可复制源纹理。此接口等待队列完成，适合离线和低频快照。

每种格式实测 17×7 双层二维数组和 3×5×17 三维纹理。前者每层五级合计 150 个 texel，后者五级 278 个。初始图、第二层、更新图分别生成，核对同步和异步字节、首层隔离、旧快照、无效层拒绝、RID 和设备释放。Kotlin 额外逐级复制并在更新后复查原始内容。

| 构建 | 结果 |
|---|---|
| 保留原始异步范围算法的本地 Metal 编辑器 | Kotlin 与 C# 各两种线程模式，各 36 项，144 项均复现更新前后异步数据与预期不符。同步数据正确。Kotlin 72 项逐级读回通过。退出 0 表示符合反例预期。 |
| 加入范围修正的本地 Metal 和 MoltenVK 编辑器 | 两语言 × 两后端 × 两线程 × 36 项，288 项同步及直接异步读回通过。Kotlin 分级路径也通过。 |

本地 GPU 模板 Debug、Release × 两后端 × 两线程共 288 项通过，另跑同后端 C# 144 项对照。引擎与绑定加载 UUID 已核对，绑定与官方导出 SHA-256 一致。另复跑 8 组各 55 条原有纹理对照、在途退出、窗口投递、112 张 PNG 与 224 次快照。

官方 macOS 模板两档各 65 个场景通过。首次 Debug 导出另一档记录过期，在 Release 导出后重跑 Debug，最终双向检查通过，PCK 一致。官方模板未实跑 GPU。

## 复验

从项目根执行，BUILD 为本机离屏构建目录，包含 before-mono、after-mono 及 volume-vk 的 Mono 编辑器与临时驱动。APP 为官方 4.8-stable .NET 应用，OUT 为新目录。

```sh
python3 -Bu dev.py build
python3 -Bu parity/texture-async-mip-readback/integer.py "$BUILD" "$APP" "$OUT"
python3 -Bu -c 'import dev; dev.build(release=True); dev.export_macos(); dev.export_macos(release=True); dev.export_macos()'
```

按[双后端导出](../stable-4.8-packed-pixels/README.md)使用相同模板及命令，另加 --integer。官方导出及本地 GPU 模板分开记录。归档目录执行 python3 -B verify.py 和 shasum -a 256 -c SHA256SUMS。没有运行全量 CI 或官方原生窗口，未测试跨物理 GPU、XR 或系统级输入。本地修正模板仅用于离屏验证。构建包含工作区原有 debug_store.kt 空白差异，该文件不随本次提交。
