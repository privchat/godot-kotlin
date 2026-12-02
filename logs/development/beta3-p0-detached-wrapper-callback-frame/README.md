# 具体引擎类型的存储回调独立调试帧

官方 Godot 4.8-beta3 在 macOS arm64 上无头运行游戏和远程调试进程。使用同一真实引擎调用探针，先运行原编译器插件，再运行接纳已核验类型的候选。实参分别为生成的 Control 与拥有单一引用的 Resource。断点验证回调声明位置、外层调用位置、同一引擎对象 ID、回调局部变量作用域、释放后清空、异常后恢复外层帧，以及异实例调用屏蔽和不遍历混合对象集合。另一个单步探针在释放前单步进入未设置断点的 `node?.free()` 行，覆盖有效参数、可空参数和抛出异常的调用。编译器根据 Kotlin/Native 已解析的父类关系复用既有的借用对象快照，运行时同一脚本实例及主线程门禁继续生效。

从锁定输入执行 `dev.py setup --from <archives>` 与 `dev.py build`，通过 `parity/debugger_authored_conditions.py --case detached-wrapper-callback-frame --log <log>` 检查。在仓库根目录运行 `python3 step-repro.py <log>` 可复现单步。对照覆盖原来的 Node/RefCounted 声明及标量回调、外来回调。

[实跑结果](result.json)
