# P0-03 · Kotlin 私有 inline 访问器的块体断点

以 `35e29d0f` 为基线，在 macOS arm64 上使用锁定的官方 Godot `4.8.beta3.official.c51ff06e8` 编译并无头运行同一 Kotlin fixture。

候选版在有作者语句的私有块体 inline getter 和 setter 中建立独立帧，核对作者断点与真实调用方行。正常返回和抛异常两次调用均通过。setter 的形参 `assigned = 31` 和局部值 `setterLocal = 33` 同时可见，getter 仅显示其局部值，调用方恢复 `assigned = 81`。另一 Kotlin 实例执行同属性没有额外停点。实际结果和写入副作用与旧版本一致。

保留原 IR 返回目标、真实 dispatch receiver 和 finally 清理。新增路径要求块体具有作者 `get()/set(name) {` 头与实际语句钩子，保留原表达式路径以及公开、非标量、委托和内联扩展访问器的限制。
