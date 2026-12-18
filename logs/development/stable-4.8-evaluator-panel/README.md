# 4.8-stable · 调试面板选帧与 Node 成员

2026-12-18，基线 77172950c。官方普通版和 .NET 版均为 6b1d9928d。使用真实无头编辑器、CodeEdit 断点和远程游戏进程。在 Debugger 的 Evaluator 内交替发送 LineEdit 的 text_submitted 和 Evaluate 的 pressed 信号，通过 EditorInspector 的实际属性模型检查表达式、值和类型。选择 Stack Frames 的调用者行后，等待新成员表到达再求值。检查 Clear 和 Clear on Run。没有向系统发送键鼠事件。

## 根因与适用范围

旧实现的 _debug_get_stack_level_instance 固定返回空。Godot 的 remote_debugger.cpp 用该返回值构造 self 行及 Expression 的基对象。before.log 记录普通 Object 上六次成员失败，局部变量正常。新实现只对主线程上仍有原脚本的 Node 借出 script_instance_create3 返回的实例，释放回调在丢弃 Kotlin 引用前撤销借用资格。按状态对象身份校验，旧实例清理不能删掉新实例。没有把 userdata 当作 ScriptInstance，也不持有额外的引擎引用。

普通 Object、RefCounted 及工作线程仍不提供此入口。私有调试字段能在成员表查看，不因此成为引擎公开属性。自动枚举计算属性仍显示占位符，显式表达式可能运行用户代码。不要把自动枚举的保证应用到手动方法调用。

## 结果

两次独立运行各启动三轮游戏。第一轮设置两个有效断点和一个不可执行行，第二轮只留外层断点，第三轮全清。每次 16 个面板结果，三轮退出后实例数均为零。下表两个 Node 的 ID 同时由游戏进程报告并由面板核对。

| 选中帧 | hits | self.label | 额外检查 |
|---|---:|---|---|
| 外层入口 | 0 | breakstore | note.substr(0, times - 1) 得到 hea |
| 内层入口 | 12 | nested | value + 1 得到 5 |
| 重新选择外层 | 4 | breakstore | 实例 ID 回到第一个 Node |
| 下一轮普通 Object | 0 | 无 self 行 | 局部变量正常，上轮结果已清空 |

四次成员枚举的 transferAccessorTrace 都为空。结束时两节点计数分别为 4 和 16。官方 .NET 用相同局部变量及对应的两个 C# Node 显式执行 Godot.Expression，14 项名称和值逐一一致。未连接 C# IDE 调试器，也未验证原生窗口、物理操作或工作线程实例。

## 复跑

从仓库根运行，OUT 指新的归档目录。重复两次编辑器命令并分别保存日志。另按[调试回归](../stable-4.8-watch-index/README.md)复跑 11 组终端、16 组远程协议和 27 项表达式对照。工作区已有 debug_store.kt 空白差异参与本机构建，未纳入本次提交。

```sh
python3 -Bu dev.py build
python3 -Bu dev.py verify-editor-headless-breakpoints
cp logs/development/editor-headless-breakpoints.log "$OUT/editor-1.log"
python3 -B parity/debugger_panel_reference.py "$OUT/editor-1.log" "$OUT/managed"
python3 -Bu parity/lifetime-transfer/run.py "$OUT/lifetime" --natural
python3 -Bu -c 'import dev; dev.build(release=True); dev.export_macos(); dev.export_macos(release=True); dev.export_macos()'
python3 -B logs/development/stable-4.8-evaluator-panel/verify.py
```

18 次对象生命期与重绑复验通过。两端各跟踪 22 个对象和 32 次接收者替换。两档均实跑预览和 65 个包内场景，最终双向核对 PCK 一致、各自绑定 UUID 正确且不同、无清理残留。未跑全量 CI。仓库根执行 `python3 -B logs/development/stable-4.8-evaluator-panel/verify.py` 重查归档。
