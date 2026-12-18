# 导入场景前检查显式属性

把场景中的外部脚本引用改为目标项目的对应脚本，在目标工程中对可信的场景执行以下命令。运行工具会加载资源，请只处理可信工程副本。

```sh
tools/Godot.app/Contents/MacOS/Godot --headless --path /path/to/project \
  --script "$PWD/parity/scene-transfer/preflight.gd" -- res://level.tscn "$PWD/parity/scene-transfer/rules.json"
```

复制 [rules.json](rules.json) 并按项目调整。外层键为相对场景根的节点路径，根节点用 `.`。内层键为必须明确保存的属性。可选规则如下。

- `int32` 要求整数且在有符号 32 位范围内。
- 整数数组表示允许的枚举值。
- `nonnull_slots` 要求数组且顶层各槽均非 null。

脚本从 SceneState 检查覆盖值，不实例化场景或写回文件。支持普通实例和继承场景。使用完整节点路径，例如 `Right/Stats`。检查从基类到本地的每一次显式赋值，包括后来被覆盖的值。重复实例按各自路径检查。缺失节点、未明确保存的字段、占位实例、循环及超过 128 层的嵌套按不通过处理。只有退出 0 且输出 PREFLIGHT_RESULT failures 字段为 0 时才继续导入。退出 1 查看 PREFLIGHT_FAIL 的路径和下标，退出 2 检查输入。按业务语义修正源数据后再导出。不要自动删除空槽，否则后续索引会改变。对有意保留空位的字段可在 Kotlin 明确声明可空元素类型并调整规则。

检查范围限于列出的字段和规则。源端整数截断后若结果仍在范围内，须在写入源属性之前校验。详见[双向实测](../../logs/development/stable-4.8-scene-transfer/README.md)。

## 防止源端截断

把 [checked_int32.gd](checked_int32.gd) 放入源项目，在从 GDScript 写入普通 Int32 存储属性前调用。只在确认该字段是 Int32 时使用，Godot 的 TYPE_INT 元数据不能区分 Int32 与 Int64。

```gdscript
const CheckedInt32 = preload("res://checked_int32.gd")

func update_lives(stats: Node, value: Variant) -> bool:
    return CheckedInt32.try_set(stats, &"lives", value)
```

输入无效时拒绝调用 setter。输入合法时写入并读回比对。自定义 setter 的副作用不会回滚。这个入口需要显式调用，直接 set 仍保留原有语言行为。参见[嵌套与写入实测](../../logs/development/stable-4.8-scene-branches/README.md)。
