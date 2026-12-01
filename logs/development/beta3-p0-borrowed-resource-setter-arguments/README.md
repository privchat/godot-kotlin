# P0-03 · RefCounted 与 Resource 形参的借用 ID

锁定官方 Godot `4.8.beta3.official.c51ff06e8`（macOS arm64）。基线 `74fcbe1c` 与候选编译同一新增 fixture，通过真实无头远程调试核对类型、对象 ID、暂停帧及引用释放。

独占的 `RefCounted` 在进入 setter 时只有一个实际持有引用。首个停点显示引擎 `EncodedObjectAsID` 和分配时的完整带符号 ID。由原持有者调用 `release()` 后，同一 setter 帧下一停点显示 `Nil`。传入 null 的两个停点也显示 `Nil`。

显式 `Resource` 参数测试两个真正的持有引用。释放原引用后计数从 2 变为 1，第二个停点继续报告同一 ID。剩余持有者可以读取修改过的 `resourceName`，之后成功释放最后一个引用。调用方的同名局部值恢复为 `83`。真实 `LabelSettings` 作为尚未接纳的具体静态类型仍不显示，`GodotObject` 继续拒绝。

新增类型复用独立的数字 ID 信封。运行时没有持有原包装对象、对原对象做原生类型转换、访问原对象指针或增减它的引用。构造与释放路径只拥有 ID 信封，ObjectDB 仅用于存活判空。源码依据、构建校验、退出码和回归日志见 `result.json`。
