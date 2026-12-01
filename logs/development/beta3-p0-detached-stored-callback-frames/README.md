# P0-03 · 脱离原引擎帧的存储 lambda

以 `73b3bb95` 为基线，在 macOS arm64 使用锁定的官方 Godot `4.8.beta3.official.c51ff06e8` 编译并无头运行同一 Kotlin fixture。

第一个注册调用将同步 lambda 存入局部测试的文件级位置后退出。原脚本实例之后通过新的注册调用执行 lambda，正常和抛异常各报告独立帧及真正的调用者行。回调显示 `value = 7` 和 `callbackLocal = 50`，调用方局部在返回或捕获异常后恢复。另一个真实 Godot 脚本实例调用同一已保存 lambda，行为正常且仅报告调用方，保全其局部值。日志逐次校验调用索引和接收者 ObjectID，确保该拒绝并非在同一实例上模拟。两个实际脚本实例都正常释放。

捕获 token 仅记录主线程上的脚本 incarnation 身份，不持有旧帧、ScriptObject、借入 Variant 或原生引用。只有原 token 不在当前主线程栈、当前普通引擎帧确属同一 script incarnation、并满足检查抑制等条件时，才借当前调用状态短暂建立栈帧，由 finally 清理。新增作者形态限明确的多行 `{ name ->`、同步、单标量形参与可定位语句。原调用内的旧快照规则保留，既有复杂回调、异脚本、异线程和 IR-only 未证形态继续拒绝。
