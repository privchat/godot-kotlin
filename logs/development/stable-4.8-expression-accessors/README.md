# 官方 4.8-stable 调试器 · 表达式属性与显式求值

基线 074aca2d1，macOS arm64，官方 6b1d9928d。用 python3 -B parity/debugger_expression_accessors.py 加空输出目录运行。归档 baseline 和 final 使用逐字相同的 break_store.kt。

- 修复前，ordinary 的两次远程成员枚举各调用一次导出 getter。脚本只调用一次 mark，结果却为 12:ggg。现在生成表区分自定义 getter 和仅有 setter 的导出。自动枚举不调用已识别的自定义 getter。
- 普通、内联、成员扩展、内联成员扩展和只读导出五例均使用显式 Long 表达式 getter。十个停点核对完整栈、局部变量、扩展接收者和属性占位符。五个结果均为 12:g。游戏与接收端均退出 0。
- 主项目原有终端测试又发现 private Long 的显式求值被占位符拦截，见 expr-before-watches.log。对有明确非空标量类型的普通计算属性保留显式读取桥接，自动枚举继续跳过。运行 parity/debugger_member_watches.py 和 parity/debugger_engine_accessors.py 各带 --log 路径，3 个停点 47 次终端求值及 5 个引擎访问器停点通过。显式请求仍可能执行用户代码。
- 在 final 专项的测试项目用归档 expr-read.gd 运行 --headless -d -b res://scripts/break_store.kt:11。依次 p ordinaryValue、p continuationTrace、p publishedValue、p continuationTrace、c。当前访问器返回 active getter，追踪为空，另一属性返回 12，追踪为 g，继续后得到 12:gg。
- 依次运行 python3 -B dev.py build、export-macos、export-macos-release。双档各 65 场景。用 python3 -B logs/development/stable-4.8-expression-accessors/verify.py 离线核对。未重跑整套 CI。未覆盖带注解导出访问器、所有可空或泛型返回类型及跨语言栈。
