# 可选资源预览补丁

Godot beta3 `c51ff06e8` 复用 beta2 的资源预览补丁。锁定源码检查已通过。补丁构建与运行记录仍以 beta2 为准。

按下面顺序应用：

1. [预览工作线程同步](../godot-4.8-beta2/editor-resource-preview-thread-safety.patch)
2. [Kotlin 主线程代理](../godot-4.8-beta2/editor-resource-preview-kotlin-main-thread.patch)
3. [无头工作线程探针](../godot-4.8-beta2/editor-resource-preview-headless-probe.patch)
4. [Kotlin 调度观察点](../godot-4.8-beta2/editor-resource-preview-kotlin-probe.patch)

前两项为可选引擎改动，后两项仅用于验收。仓库工具锁继续使用官方发行版。参见 [源码检查与复验](../../docs/KOTLIN_RESOURCE_PREVIEW.md)。
