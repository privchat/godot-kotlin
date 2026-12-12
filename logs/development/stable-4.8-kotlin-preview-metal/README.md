# Godot 4.8-stable Kotlin 资源预览与 Metal

上游源码为 `6b1d9928daae3867beddb1110a99468b4b09cf34`。在 Apple M3 Max 的后台 Metal 窗口内，使用可选 Kotlin 预览代理从 Godot 的真实预览队列交付纹理。两次通过的运行均无测试进程激活。一次运行的前台应用和系统指针采样前后一致，另一次观察到两者变化，归档保留两次结果。

| 流程 | 验收结果 |
|---|---|
| 线程与像素 | Metal 选择正常的预览工作线程。Kotlin 回调断言主线程，重复请求命中同一张 8×4 纹理。在 SubViewport 渲染该纹理并从 GPU 回读校验两个像素。 |
| 缩略图及元数据 | 直接及自动小图、拒绝与回退、空图保护及恢复通过。资源和路径预览的缓存、文本元数据、错误纹理拒绝及延迟回写拒绝通过。 |
| 生命周期 | 注销、重载和停机各取消一个已排队的请求。重载后重新注册并成功生成。两个 Kotlin 映像的实例和所有权账本均归零。 |
| 无头对照 | 已补丁版本的工作线程和 idle 调度通过。官方未改动版本成功加载 Kotlin 生成器，并拒绝可选注册。 |
| 后台回归 | 同一源码构建的十二项窗口与 Metal 用例均通过。内置预览线程在等待绘制时也可安全关闭。 |

测试补丁仅开放显式后台验收的调度观察点。Metal 的线程选择沿用渲染后端能力。XR VRS 仍需支持 VRS attachment 的后端和设备。

## 复验

在上游源码副本依次应用 [后台编辑器三份补丁](../stable-4.8-native-pointer/README.md)、[预览九份补丁](../../../docs/KOTLIN_RESOURCE_PREVIEW.md)及 [本轮观察点补丁](../../../patches/godot-4.8-stable/resource-preview-passive-worker-probe.patch)。构建与运行命令如下。

```sh
BUILD_NAME=kotlin_passive scons platform=macos arch=arm64 target=editor metal=yes vulkan=no optimize=none debug_symbols=no scu_build=yes scu_limit=12 -j8
python3 -B parity/editor_kotlin_preview.py --godot /path/to/godot/bin/godot.macos.editor.arm64 --metal
python3 -B parity/editor_kotlin_preview.py --godot /path/to/godot/bin/godot.macos.editor.arm64 --official-app tools/Godot.app
```

[退出码、环境与输入哈希](manifest.json) · [原始日志](raw-logs.zip)
