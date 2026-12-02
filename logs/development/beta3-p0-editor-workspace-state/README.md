# EditorPlugin 的类型化场景工作区状态

基线 `b346069aa21b0bbec0869f8874626dcd702f3b08` 的 Kotlin/Native 库不能编译引用新工作区快照类型的候选插件。原有字符串表回调保留。新作者类型用于真实的 `_get_state` 和 `_set_state`，读取和写入分离的 StringName 字典、无类型数组及受支持的值，拒绝循环、非有限值和超限草稿。

官方 beta3 标准与签名 .NET 版无头编辑器用同一个场景驱动。启用插件，然后从两个真实场景分别保存工作区状态，核对项目编辑器 .cfg 中独立的原生字典标签、嵌套键、NodePath、Float32 Vector2、Unicode、空值、布尔和超过 2^53 的精确整数。清除作者的原始可变容器后，保存的值仍完整。关闭与重新打开场景触发实际恢复回调。

通过 ConfigFile 写入并确认可被 Godot 解析的 Color 值，实际闭开时作者恢复回调的接收次数及上一次有效状态均保持。写回有效 .cfg 后可恢复，两场景状态互不影响。编辑器禁用插件并释放 Kotlin 实例。引擎先解析项目 .cfg，再交付给插件的值校验。

从已部署 Debug 的独立合入工作树运行。输出目录须尚未存在。

```sh
python3 -B parity/editor-workspace-state/run.py /tmp/workspace-state-result --mono-archive /path/to/Godot_v4.8-beta3_mono_macos.arm64.zip
```

`result.json` 记录两个编辑器签名、构建和部署摘要、真实回调逐字追踪、退出码、诊断及 Kotlin 生命周期计数。两侧通过时退出 0，`passed` 为 true。
