# Inspector 多属性行事务

`EditorInspectorPlugin.addPropertyBatch` 在 Inspector 解析期间把声明的属性组纳入原生多属性行。`InspectorPropertyBatch.commit` 接收该组每个字段的一份新值。提交前核对实际绑定对象、最近的 Inspector、可写属性和完整原生 Variant 类型，再按登记顺序发送多属性信号。在同一次编辑器 UndoRedo 操作中绑定场景历史并提交，撤销和重做恢复整组值。属性自身的约束及副作用仍由其原生 setter 处理。

官方 beta3 的 `multiple_properties_changed` 信号声明中有两个参数，Inspector 实际连接的原生函数另外取一个 `changing` 参数。接口发送显式 `false`。共享驱动上的原始信号对照未预先绑定场景历史，导致两个字段写入两个历史项。一次撤销只恢复第二个字段。

在修改前，接口用无副作用的公开查询拒绝已分配的非全局动作。beta3 把已分配但未提交的全局动作和已提交后的全局重做都报告为可重做，接口保守拒绝两者。实测调用方动作可独立提交、撤销或重新执行，属性行保持原值。无上下文且无任何操作的手工草稿尚未分配历史，公开查询无法区分。调用方在其手工动作外使用此接口。未加此检查的标准版夹带场景动作，并使全局动作产生 history mismatch。

官方标准和 .NET 版用同一真实场景，将原生 Vector2、Color、PackedStringArray 和一个大于 2^53 的整数一起修改。末项错型、重复字段、非有限值和只读行均在写入及创建历史之前拒绝。成功只追加一个历史项。撤销、重做后，使用官方编辑器无预览保存并通过忽略缓存读回场景，确认四个字段。移除插件后原登记不再可用，行和插件均已释放。

从已部署 Debug 的合入工作树运行，输出目录须尚未存在。

```sh
python3 -B parity/inspector-property-batch/run.py /tmp/inspector-property-batch-result --mono-archive /path/to/Godot_v4.8-beta3_mono_macos.arm64.zip
```

`result.json` 记录签名、两版引擎输出、保存场景的摘要和 Kotlin 引用账本。全部通过时退出 0，顶层 `passed` 为 true。
