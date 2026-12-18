# 4.8-stable 归一化纹理快照

2026-12-18，基线 3766c87fa。Apple M3 Max，Debug 绑定 71a4a700f58c8418。新增 R/RG/RGBA 的 8 位 SNORM 与 16 位 SNORM、UNORM，连同原有 8 位 UNORM 共 12 种。17×7 双层数组和 3×5×17 体纹理分别检查五级数据、更新、旧快照、无效层和资源释放。仅比较原始字节，不验证着色器采样。

| 6b1d9928d 本地离屏构建，双语 × safe/separate | 归一化 | 整数回归 |
|---|---:|---:|
| 原始范围算法 Metal，直接异步错误复现 | 96 | 144 |
| 其中 Kotlin 逐级快照正确 | 48 | 72 |
| 修正范围的 Metal 与 MoltenVK，直接读回通过 | 192 | 288 |

按[整数读回](../stable-4.8-integer-mips/README.md)准备 BUILD 和 APP。运行 python3 -Bu dev.py build，再运行下列命令。未变更官方引擎，未复跑 Release、原生窗口、导出或全量 CI。构建保留本地原有 debug_store.kt 空白差异。

```sh
python3 -Bu parity/texture-async-mip-readback/integer.py "$BUILD" "$APP" "$BUILD/norm1" --normalized
python3 -Bu parity/texture-async-mip-readback/integer.py "$BUILD" "$APP" "$BUILD/norm-int1"
python3 -B -m unittest parity.test_window_mips
python3 -B logs/development/stable-4.8-normalized/verify.py
```
