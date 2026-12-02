# Inspector 撤销动作中的伴随字段

`EditorPlugin.attachInspectorUndoRedoHook` 使用原生 Inspector 撤销注册入口。它接受已分配到本地场景历史的现有动作。作者收到主属性的拟议值，可在回调内暂存同一对象的伴随字段。键及值全部通过原生 Variant 类型校验后才附加到现有动作，整次提交继续由 Inspector 负责。伴随字段目前支持非引用标量和数学值。字段原生 setter 仍负责自身属性约束。

回调退出后暂存对象失效。主属性不能同时成为伴随字段，重复或错型的伴随项使整批伴随值拒绝。插件在退出回调中注销登记，先移除原生引用，再释放 Kotlin Callable。类型化回调中变更登记会拒绝，以保全正在派发的原生回调列表。

共用场景在官方标准和 .NET beta3 实际启用 addon、检查 Sprite2D 并通过原生 offset 行提交。正常编辑由同一个动作修改 offset、position 和 modulate，撤销和重做全部匹配。错型末项只保留主编辑，位置与颜色在提交、撤销和重做中都保持逐值相等。关闭 addon 后提交只改变 offset。无预览保存并忽略缓存读回后的值一致。两版核对注销和过期对象，Kotlin 额外核对原生 Callable 销毁和实例引用归零。

对照在同一原生 Inspector 动作中提前追加了伴随位置后遇到错误颜色值，实际提交留下部分写入。该对照仅添加操作，编辑及提交仍由 Inspector 发起。R150 预构建 Kotlin/Native 库也缺少新的类型化注册入口。

从已部署 Debug 的合入工作树运行，输出目录须尚未存在。

```sh
python3 -B parity/inspector-undo-redo-hook/run.py /tmp/inspector-undo-redo-hook-result --mono-archive /path/to/Godot_v4.8-beta3_mono_macos.arm64.zip
```

`result.json` 包含两版编辑器输出、结构化检查、已保存场景摘要与 Kotlin 所有权账本。全部通过时退出 0，顶层 `passed` 为 true。
