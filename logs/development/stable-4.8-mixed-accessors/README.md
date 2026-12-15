# 4.8-stable 调试器 · 注解、泛型与空值

2026-12-15，main 基线 8fe0e2ed5，macOS arm64。通过 python3 -B parity/debugger_mixed_accessors.py 加空输出目录构建 Kotlin/Native 测试项目，使用官方 Godot 6b1d9928d 无头远程调试器。归档中的脚本、停点和返回值可用 python3 -B logs/development/stable-4.8-mixed-accessors/verify.py 核对。

| 阶段 | 实测结果 |
|---|---|
| mixed-before | 导出属性的 @Suppress 后跟 get，生成器在第 43 行拒绝。 |
| mixed-after | 生成器识别注解，编译器仍漏掉第 43 行，只有调用者第 48 行。 |
| mixed-fix | 识别访问器注解后前五例通过。新增实际返回 null 的两例，泛型扩展的安全调用只停在第 71 行。 |
| mixed-final | 与 mixed-fix 同源。编译器核对安全调用临时变量与判空分支，从接收者起点重新匹配 getter 头，补回第 66 行。七组 14 个停点均与预期匹配。 |

普通和内联 Long? 属性、Packet<Long> 接收者上普通和内联 Packet<Long>? 属性、带注解的导出 Long getter 各返回 12:g。空值标量与空值泛型扩展返回 -1:n。额外核对只写了 setter 的属性仍可读取，后续 @Export 未被吞掉。将 getter 的 @Suppress 换成 @Signal 后单跑 generateScriptTables，按预期失败并退出 1。

终端使用 mixed-main-read.gd 在第 43 和 48 行各执行 p publishedValue、p continuationTrace、c。正在执行的 getter 不重入，回到调用者显式读取后只新增一次 g。此项未启用复杂对象的隐式求值。

主项目执行 dev.py build、debugger_engine_accessors.py、debugger_member_watches.py、dev.py export-macos 和 dev.py export-macos-release。未跑整套 CI、C# 逐帧对照、真实窗口或发行签名。
