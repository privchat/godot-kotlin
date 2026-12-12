# Godot 4.8-stable macOS LaunchServices 应用包验收

从锁定源码 `6b1d9928d` 构建 Debug 和 Release 模板。在官方模板 ZIP 的副本中替换两个 ARM64 可执行文件，再以官方锁定编辑器从同一隔离项目重新导出两档应用。两档使用完全相同的 PCK。每档签名校验及模板、绑定 UUID 对照通过，PCK 内的 Kotlin 源码由导出器跳过。

`open -g -n -W` 经 LaunchServices 启动签名后的 .app，观察器核对应用注册与该进程的原生窗口。包内驱动通过 argv 接收探针请求，在 Metal Mobile 窗口执行 Kotlin 控件的单击与拖放，随后保存真实帧并写出清理账本。窗口输入经 Godot 的 Input 交付，系统指针与前台状态由同一观察器采样。退出校验包含 LaunchServices 退出状态、包内 GDScript 自己的通过记录及七项清理值。

Debug 和 Release 两次都记录窗口为 960×540，应用未激活，测试开始与结束时的前台应用和系统指针位置一致。每档跳过 411 个 Kotlin 源文件，两档截图的 PNG 摘要相同。现有直接启动的单击、拖放及原生菜单回归通过。将原版引擎当作后台模板传入的反例在窗口启动前被拒绝。

## 复跑

在两个锁定源码目录分别应用 [后台窗口](../../../patches/godot-4.8-stable/macos-passive-window.patch)和[后台指针](../../../patches/godot-4.8-stable/macos-passive-pointer.patch)补丁。构建参数如下，Release 使用 `target=template_release`。

```sh
BUILD_NAME=kotlin_passive scons platform=macos arch=arm64 target=template_debug metal=yes vulkan=no optimize=none debug_symbols=no scu_build=yes scu_limit=12 -j6
python3 -B parity/macos_launchservices.py --debug-engine /path/to/passive-debug \
  --release-engine /path/to/passive-release --logs /tmp/launchservices-proof
```

本轮签名是本地 ad hoc 签名。Developer ID 签名、公证、正式模板的前台启动及实体指针待对应环境复验。

[输入与验收结果](manifest.json) · [导出、启动与窗口帧证据](raw-logs.zip)
