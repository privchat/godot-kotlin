# 4.8-stable · 无窗口 Metal 实际画面和触控路径

基线 fd8e5165b。Apple M3 Max，本地 Godot 6b1d9928d 普通及 .NET 编辑器构建，未修改官方应用。测试宿主使用无窗口 Metal 设备与 RD 合成器。首次试验启动图请求不存在的交换链，已在无头合成器跳过启动图。保持 480×260 根视口，使用 force_draw(false) 提交绘制，不向屏幕呈现。没有桌面输入、窗口交换链、LaunchServices、实体触控或发行签名验收。

先在含子视口补丁的宿主上验证绘制。最终两组均移除 subviewport-stretch-mapping.patch，重新编译并使用同一对宿主。runs.zip 含完整宿主差异 canvas-host.patch、编译日志、两组报告及原始图像。对照组 canvas-test2 使用默认触控路径，canvas-test3 加挂可选脚本。两组均为本地构建，官方未改版的无头对照见[官方归档](../stable-4.8-touch-mapped/README.md)。

| 条件 | 进程 | GPU 图像 | 结论 |
|---|---:|---:|---|
| 默认触控 | 8 | 40 | 实际画面五组正确，右边、下边和右下角三组漏接 |
| 脚本适配 | 8 | 40 | 相同五张画面均命中，逐组摘要与默认一致 |
| 适配后动态缩放、交叉、取消、复用、旋转 | 8 | 56 | 七阶段全部正确 |

每组包含 Kotlin 与 C#、Mobile 与 Forward+、safe 与 separate。实际回调核对主线程与独立线程。24 次退出 0。Kotlin 各次实例创建与释放一致，最终存活为零。136 帧共 16,972,800 个像素按独立几何预期验证。原生窗口呈现与新版包的 GPU 实跑仍需验证。

仓库根目录执行 python3 -B logs/development/stable-4.8-touch-metal/verify.py 和 shasum -a 256 -c logs/development/stable-4.8-touch-metal/patches.sha256。复现时在 6b1d9928d 干净源码应用归档内完整补丁。仅增加离屏能力时可在已有 headless-local-metal.patch 上应用 headless-metal-canvas.patch。用以下两种配置编译，BIN 指向该引擎 bin，SDK 为官方 .NET 应用路径。

```sh
for mono in no yes; do
  BUILD_NAME=kotlin_passive scons platform=macos arch=arm64 target=editor metal=yes vulkan=no optimize=none debug_symbols=no scu_build=yes scu_limit=12 module_mono_enabled=$mono -j4
done
# 回到 godot-kotlin 根目录
python3 -Bu parity/touch_canvas.py --bin "$BIN" --sdk "$SDK" --logs "$OUT/canvas-test2" --stock-control
python3 -Bu parity/touch_canvas.py --bin "$BIN" --sdk "$SDK" --logs "$OUT/canvas-test3"
```
