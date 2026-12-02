# EditorDock 固定槽迁移

`EditorPlugin.mountRelocatableDock` 接收未挂载且具有唯一非空标题的 Dock。成功后，`EditorDockMount` 持有 Dock 及其内容。将同一个控件迁移到已支持的固定槽后，调用方才会收到带槽号与朝向的通知。同槽调用无副作用。缺少槽、MAX 哨兵、未启用的布局、已离开受控槽或重入都会拒绝。宿主插件在退出前关闭句柄，注销后释放 Dock 和子控件。

Godot beta3 先在 `EditorDockManager::add_dock` 写入目标槽，再在 `_move_dock` 比较朝向与槽。官方标准和 .NET 版都实测原生左侧到右侧的同朝向重新注册改变了实际父控件，原生虚方法记录仍为原先的 `0:1`。受控路径依据实际重新挂载返回一次位置通知，原生虚方法仍按引擎的规则派发。

两版用同一无头编辑器驱动迁移右侧、底部与主屏。验证原 Dock 与 Label 仍为同一实例，原始标题、内容和唯一注册保持。原生延迟保存把同一布局键写入实际三个槽。关闭到隐藏位置期间迁移拒绝，重新打开后继续操作。重复标题与不兼容布局保持原状。反复关闭及关闭后迁移无效，最后对象与 Kotlin 账本归零。

R151 预构建 Kotlin/Native 库没有新的管理句柄入口。同一作者工具脚本的独立编译失败，实际原生旧行为在正式用例内保留。

从已部署 Debug 的合入工作树运行，输出目录须尚未存在。

```sh
python3 -B parity/editor-dock-relocation/run.py /tmp/editor-dock-relocation-result --mono-archive /path/to/Godot_v4.8-beta3_mono_macos.arm64.zip
```

`result.json` 包含两版退出码、精确原生与受控通知序列、布局配置摘要及 Kotlin 所有权账本。全部通过时退出 0，顶层 `passed` 为 true。
