# Godot 4.8-stable · BC 压缩纹理分级读回

2026-12-18，基于 d95ea38e1 和本批改动。Apple M3 Max，使用[深度轴对照](../stable-4.8-depth/README.md)相同的 6b1d9928d 离屏构建。未替换官方引擎，未测交换链、实际窗口、第二块物理 GPU 或压缩内容解码。此项为 GPU 专项，未重新执行完整 CI。

在设备创建线程、独占且空闲的本地队列调用 `owner.readStagedMipChain(this, texture, layer)`，源纹理须为单采样、可复制读取的 2D 或 2D 数组，返回一层从大到小排列的原始压缩块。调用会提交并等待同步。压缩 3D 仍拒绝。此前仅支持 BC3，其他 BC 格式会抛出 IllegalArgumentException。

| 新测格式 | 每块字节 | 每层字节 |
|---|---:|---:|
| BC1 RGB 和 RGBA 的 UNORM、SRGB，BC4 UNORM、SNORM | 8 | 72 |
| BC2 和 BC7 的 UNORM、SRGB，BC5 UNORM、SNORM，BC6H UFLOAT、SFLOAT | 16 | 144 |

两层数组从 16×4 至 1×1，每级独立向上取整为 4、2、1、1、1 块。双语对照初值、更新、旧快照、层越界、释放。Metal 修复前后双语各两种线程模式共 8 跑，原始算法对新增 14 种格式的直接异步读回均错，修正构建均正确；两种构建 Kotlin 分级结果均正确。

Debug、Release × Metal、MoltenVK × safe、separate 共 8 跑，每跑 13 个基础及 33 个扩展用例，368 项通过，其中新增 112 项。与 C# 各后端相应模式对照。另验 8 次在途退出、4 次设备禁用。签名检查仅限本地包。预检见 preflight.log。

从项目根先运行 python3 -B dev.py build 和 python3 -B dev.py build-release，按上述深度轴记录运行 tail_pair.py 和两次 export_metal.py。归档内 product-pairs 为前后对照，metal、vulkan 各含 products.json、导出和实跑日志。离线复核执行 python3 -B logs/development/stable-4.8-bc/verify.py。
