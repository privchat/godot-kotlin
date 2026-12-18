# 立方体贴图与贴图数组的逐面读回

2026-12-19，基线 12414ae5a。旧版 LocalRenderingDevice.readStagedMipChain 的类型分支只接受 2D、2D 数组、非压缩 3D，传入 CUBE 或 CUBE_ARRAY 会抛出 Unsupported texture type。既有 depth_cube 是三维体纹理，不能证明六面贴图可用。

新实现将源面逐级复制到单层 2D 暂存纹理，不创建非法的单层立方体。调用者仍持有源 RID。仅用于创建线程上的空闲、独占本地设备，调用会提交并等待同步。异线程回调不能写入暂存结果，缺少任一级回调会拒绝返回结果。

## 使用

传入 layer = 6 × 立方体序号 + 面序号，二者从零开始。以第二个立方体的第一面为例，使用 `owner.readStagedMipChain(this, texture, 6L)`。纹理需具有 CAN_COPY_FROM_BIT，样本数为 1。面顺序由 Godot RenderingDevice 定义。未验证全部格式、压缩立方体或其他 GPU。

## 验收方法

- 8×8 RGBA8，4 级，每面 (64+16+4+1)×4 = 340 字节。各面按面号偏移初始字节。6 面测试只改第 0 面，12 面测试只改第 6 面。两种语言均在更新后核对每一面及更新前快照，检查释放源 RID 和本地设备。
- C# 使用 Godot 的同步 TextureGetData。Kotlin 同时核对同步和逐级暂存结果，并要求 -1、等于面数的层索引在复制前被拒绝。首轮枚举名与 C# 泛型数组声明编译错误见 compile-errors.txt，修正后双档构建退出 0。
- 官方 Godot 4.8-stable 无头和关闭设备的运行只作为无 GPU 对照。实测设备为本机修正的离屏引擎和模板，Metal 与 MoltenVK 使用同一块 Apple GPU。官方 .NET 提供 GodotSharp。官方 Debug、Release 导出各 65 个场景通过，导出报告按绑定 UUID 和 SHA-256 与离屏包核对。官方原生窗口待独立桌面验证。
- reference.zip 复用[静止指针恢复](../stable-4.8-restore-hit/README.md)的编辑器图像，供本轮包内回归逐帧对照。不是本轮新截图。

## 复跑

从仓库根运行。依赖[离屏设备构建](../stable-4.8-mip-owner/README.md)。control.sh 和 run.sh 需新输出目录。最后一条可单独核对归档。

```sh
e=logs/development/stable-4.8-cube-faces
python3 -Bu -c 'import dev; dev.build(); dev.build(release=True); dev.export_macos(); dev.export_macos(release=True); dev.export_macos()'
zsh "$e/control.sh" cubes1-editor
zsh "$e/run.sh"
python3 -B "$e/verify.py"
```

设备实跑 20 次，另有 8 次无设备对照。包内复验 128 张图和 256 份快照。归档回放退出 0，36 个面索引错误、失败标志或多余记录的反例均拒绝。
