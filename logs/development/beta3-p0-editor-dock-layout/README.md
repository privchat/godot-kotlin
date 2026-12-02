# EditorDock 的独立布局状态

Godot 的 Dock 管理器通过已注册的 `layout_key` 为每个 Dock 分配 `docks/<layout_key>` 区段。原有 Kotlin `ConfigFile` 回调允许直接操作引擎布局文件。新增的 `EditorDockLayoutDraft` 只提交该区段的 `workspace_state`，并在正常返回、完整值树通过校验时生效。回调返回后草稿失效。读取端 `EditorDockLayoutSnapshot` 接收分离快照，遇到不支持的持久化内容直接拒绝进入作者回调。

锁定的官方标准和 .NET beta3 编辑器各运行四次独立的无头进程。同一插件注册两个 Dock，经 `EditorPlugin.queue_save_layout()` 进入原生保存，第二次保存先暂存合法状态再提交非有限值，验证失败不会覆盖第一份，并验证另一 Dock 同次写入仍然成功。正常重启读取两份状态，随后编辑器配置中的首份合法值被替换为不受支持的 Color。再次启动确认只有首个恢复回调被拒绝。恢复原始布局文件后，最后一次启动重新读取两份状态。验证了具体 StringName 键和 Variant 类型、同区段其他键、独立区段以及注销释放。

精确基线的脚本表生成器拒绝同一作者脚本的 `EditorDockLayoutDraft` 参数。候选生成器也拒绝普通脚本方法声明该草稿参数。输出的原始诊断、正式构建、进程日志和布局文件在 `raw-logs.zip` 中。

从已部署 Debug 的合入工作树运行，使用尚未存在的输出目录。

```sh
python3 -B parity/editor-dock-layout/run.py /tmp/editor-dock-layout-result --mono-archive /path/to/Godot_v4.8-beta3_mono_macos.arm64.zip
```

`result.json` 的 `cases.{csharp,kotlin}.phases` 包含四个进程的退出码、逐字追踪、布局摘要和诊断。Kotlin 侧还记录实例与所有权账本。全部通过时退出 0，顶层 `passed` 为 true。
