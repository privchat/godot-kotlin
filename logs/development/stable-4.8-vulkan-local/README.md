# 4.8-stable 无窗口 Vulkan 与 Metal 双后端验收

2026-12-15，项目基线 94537ead2，macOS arm64，Apple M3 Max。默认 Vulkan loader 仍返回 -9。Homebrew molten-vk 1.4.2 的 arm64_golden_gate 包核对 SHA-256 后仅在临时目录展开。用 VK_DRIVER_FILES 指定其中的 MoltenVK_icd.json，配合 DYLD_LIBRARY_PATH=/opt/homebrew/lib，未做系统安装。vulkan_preflight.c 枚举到 1 个设备，FSR、FDM 扩展与 R8、RG8 对应附件格式位均为 0。本机不能完成 Vulkan XR 可变着色率验收。

## 输入和复跑

从 Godot 6b1d9928daae3867beddb1110a99468b4b09cf34 的 git archive 解包，按 logs.zip 内 patches.sha256 应用三个补丁。归档构建不带 Git 版本后缀，已将三个修改文件与同一基线重新打补丁的文件逐字节比较。使用 BUILD_NAME=kotlin_offscreen，scons platform=macos arch=arm64 metal=yes vulkan=yes use_volk=yes optimize=none debug_symbols=no scu_build=yes scu_limit=12 -j6，依次 target=editor、editor 加 module_mono_enabled=yes、template_debug、template_release。测试开关 GODOT_KOTLIN_HEADLESS_VULKAN=1 仅在无头模式创建局部设备所需的 Vulkan 上下文，不创建表面，不改官方程序。Metal 对照使用[原可选构建](../stable-4.8-headless-metal/README.md)。

以下命令从项目根运行，BIN 指向 Vulkan 构建的 bin，MONO_APP 指向官方 .NET 程序，ICD 指向临时驱动清单。Metal 导出复跑使用相应四补丁构建，移除 --vulkan-icd 参数和 loader 环境设置，并单独保存日志。

```sh
export DYLD_LIBRARY_PATH=/opt/homebrew/lib
python3 -B parity/texture-async-mip-readback/headless_metal.py --editor "$BIN/godot.macos.editor.arm64" --mono "$BIN/godot.macos.editor.arm64.mono" --official tools/Godot.app/Contents/MacOS/Godot --official-mono-app "$MONO_APP" --vulkan-icd "$ICD" --logs "$OUTPUT/first"
python3 -B parity/texture-async-mip-readback/export_metal.py --debug "$BIN/godot.macos.template_debug.arm64" --release "$BIN/godot.macos.template_release.arm64" --mono "$BIN/godot.macos.editor.arm64.mono" --official-mono-app "$MONO_APP" --vulkan-icd "$ICD" --logs "$OUTPUT/products"
python3 -B logs/development/stable-4.8-vulkan-local/verify.py
```

## 结果与边界

- 双语编辑器 safe、separate 各 7 组 Vulkan 纹理读回，合计 28 组，官方无头和关闭开关共 4 次无设备对照。dyld 记录实际加载的 Vulkan loader 和 MoltenVK。
- 两后端各 Debug、Release × 禁用、safe、separate、两种线程带请求退出，共 20 次包内运行。核对加载 UUID、签名校验、相同 PCK、读回、计算、生产者退出、重绘、双语回调及清理。每个后端使用对应 C# 编辑器对照。Metal 设备名带 (Apple9)，Vulkan 不带，分别严格核对。像素和计算结果一致。
- Vulkan 两个局部设备间通过 CPU 读回实际字节再上传。Metal 仍用原生纹理句柄保留。未验证 Vulkan 零拷贝共享、跨物理显卡、窗口交换链、实体输入或真机 XR。单一桌面未开窗口。签名身份 0，godot-kotlin 公证配置查询退出 69，gh 认证退出 1，见归档 preflight.log。未重跑全量 CI。
