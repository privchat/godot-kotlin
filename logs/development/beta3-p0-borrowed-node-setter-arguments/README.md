# P0-03 · setter 中 Node 与 Node2D 的借用 ID

在 macOS arm64 上使用锁定的官方 Godot `4.8.beta3.official.c51ff06e8`。基线 `30042ef2` 与候选编译同一份新增 Kotlin fixture，使用真实无头远程调试核对帧、调用方和局部变量。

探针在实际杀死一个 Node 前收到原生 `EncodedObjectAsID`，释放后的同一帧收到 `Nil`。另验可空实参的两个停点保持 `Nil`。Node2D 的对象 ID 与原调用方创建的 ID 相同，停点恢复后调用方仍能改名并释放。名字相同的调用方局部值恢复到 `73`。实际传入宽泛 GodotObject 和 RefCounted 的参数均不显示，RefCounted 仍由原调用方释放。外部 Kotlin 接收者没有产生多余停点。

编译器仅接纳静态类型为 Node 或 Node2D 的形参。入口信任编译器的静态声明和运行时 Kotlin Node 包装器，在主线程通过 ObjectDB 判空检查实例是否存在。帧只保存 ObjectID。变量读取在临时 `EncodedObjectAsID` 上写入 ID，并在局部 Variant 接手后释放该小对象的构造引用。原 Node 没有作为 Kotlin 包装器、指针或引擎对象 Variant 留在帧或数据包内。写入前会再次核对主线程和 ID 存活，已经失效的对象用 `Nil`。关闭 full-object 编码的 Godot 源码依据见 `result.json`。

结果保留实际进程退出码、通过或拒绝证据及工具校验值。该证据验收主线程停点。离树节点并发释放时，检查和发送之间可能出现已过期的数字 ID，读取或发送过程没有重新转换或解引用目标指针。其他节点声明类型、资源、容器及未验访问器形态仍由 P0-03 跟踪。
