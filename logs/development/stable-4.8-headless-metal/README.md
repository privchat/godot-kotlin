# 2026-12-15 · 无窗口 Metal 本地设备

基线 f79478837，macOS arm64，Apple M3 Max。官方 4.8-stable 普通版和 .NET 版在 --headless 下均返回空设备。新增可选源码补丁保留 dummy 合成器，只在无头驱动且 GODOT_KOTLIN_HEADLESS_METAL=1 时创建没有窗口表面的 Metal 设备，供脚本创建局部设备。初始化失败时记录错误并留在无头驱动，避免 Main 回退到窗口。未修改安装包。

Kotlin 和 C# 在 safe 与 separate 两种线程模式下各测方形、宽、高、细长、体纹理、多区域和 BC3。共 28 组同步、异步、更新后读回与快照检查一致，越界拒绝，RID 和局部设备释放通过。separate 保留上游实验性提示。两个版本的反例与正例各有四次空设备对照，包含官方程序和关闭开关的测试构建。

- first.log 取自早期组合构建，读回通过但空帧栅栏未触发。加入 metal-empty-frame-fence 修复。
- minimal 缺少 render-thread-device-shutdown，独立线程退出时报 finalize 线程错误和两个对象泄漏。进程退出 0 仍判失败。
- negative 仅去掉 texture-async-mip-extent。每组仅方形正确，另六种首次和更新后异步结果均不符，合计 24 组错误。驱动明确要求复现才通过。
- final 为四补丁构建。两个阶段逐项记录程序摘要、输入和退出码。C# 每次在临时目录重编，DLL 摘要不同，源码和 Kotlin 库摘要相同。

## 复跑

在 Godot 6b1d9928daae3867beddb1110a99468b4b09cf34 源码应用 patches.sha256 所列补丁。以如下参数编译，再追加 module_mono_enabled=yes 编译 .NET 版。kotlin_passive 为构建名，不代表本批启用了窗口补丁。

```sh
BUILD_NAME=kotlin_passive scons platform=macos arch=arm64 target=editor metal=yes vulkan=no optimize=none debug_symbols=no scu_build=yes scu_limit=12 -j4
```

从 godot-kotlin 根目录运行，使用已部署的 Debug 绑定库。反例重编后追加 --expect-incorrect-mips 并换新输出目录。

```sh
python3 -B parity/texture-async-mip-readback/headless_metal.py --editor "$BIN/godot.macos.editor.arm64" --mono "$BIN/godot.macos.editor.arm64.mono" --official tools/Godot.app/Contents/MacOS/Godot --official-mono-app "$MONO_APP" --logs "$OUTPUT"
python3 -B logs/development/stable-4.8-headless-metal/verify.py
```

仅证明局部 GPU 设备读回，不涵盖交换链、实体输入、XR、跨 GPU 或官方窗口。共享桌面未跑可见窗口。未重新导出应用。[签名身份、公证和 Actions 授权预检](../stable-4.8-multi-writeback/preflight.log)仍待满足。
