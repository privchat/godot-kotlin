# Godot 4.8-stable 后台悬停与原生 Connections

在 macOS Apple Silicon 上，基于锁定的 Godot 源码提交 `6b1d9928daae3867beddb1110a99468b4b09cf34` 构建可选后台引擎。第三份补丁仅在两个后台测试开关启用后识别保留设备号的进程内事件，按原生窗口 ID 更新测试指针位置，再走原有引擎输入回调。观察器记录十项窗口测试进程均未激活，前台应用和系统指针采样前后一致。

| 流程 | 实跑结果 |
|---|---|
| FileSystem 悬停 | 真实 Metal 编辑器窗口各显示两次 GDScript 和 Kotlin 提示框。Kotlin 提示框绘制帧已归档，移出后控件释放，四次实例与四次所有权记录均回收。 |
| 原生 Connections | 连接对话框和方法选择器拥有不同的原生窗口 ID，均未获得焦点。完成选目标、选 Kotlin 方法、撤销及重做，保存出持久连接。独立进程用未修改的官方 Godot 4.8-stable 无头加载该场景，验证 Kotlin 接收器得到 `hits=5 calls=1`，退出 0。 |
| 后台窗口与 Metal 回归 | MultiMesh、视频像素、鼠标单击和拖放、原生菜单、两种资源预览、断点槽、Gizmo、悬停和 Connections 共十项通过。 |
| 官方无头对照 | FileSystem 右键菜单两轮通过，退出 0。正式版 Debug／Release 导出及官方 .NET 同工作流结果见[全量无头回归](../stable-4.8-baseline/README.md#全量无头回归)。 |

首次悬停在预览尚未入缓存时触发了 Godot 的 `get_preview_metadata` 诊断，严格驱动判失败。复验先等 FileSystem 的同一预览器完成缓存，再发出悬停事件。归档保留首轮日志及退出判定，冷缓存诊断仍属上游边界。

待验边界包括实体指针、系统级对话框、独立应用经 LaunchServices 启动、XR VRS 兼容设备，以及发布签名、公证和远端 CI。

## 复验

在锁定上游源码目录依次应用 `macos-passive-window.patch`、`resource-preview-wait-trace.patch` 和 `macos-passive-pointer.patch`，然后执行以下命令。运行器依赖当前工作目录已部署的 Kotlin 原生绑定和仓库锁定的官方引擎。

```sh
BUILD_NAME=kotlin_passive scons platform=macos arch=arm64 target=editor metal=yes vulkan=no optimize=none debug_symbols=no scu_build=yes scu_limit=12 -j8
python3 -B parity/macos_passive.py --engine /path/to/godot/bin/godot.macos.editor.arm64 --logs /tmp/godot-passive-results
```

[命令、退出码与输入哈希](manifest.json) · [原始日志及应用内渲染帧](raw-logs.zip)
