# Godot 4.8-beta3 CodeEdit 标签页与导航验收

使用工具锁中的官方 macOS arm64 编辑器，全程无头。切换活动 Kotlin 标签页时，停止使用旧请求，删掉编译器的临时源快照，由辅助进程观察清理并退出。旧答案不显示预览，两个缓冲区保持原文。切换前后对照使用编译器实际产生的结果，保留旧版未及时取消的失败日志。

混合标签页专项同时打开了 JSON 文本和未保存的 Kotlin 脚本。实际编辑器返回两个脚本资源和三个标签控件。由于无法可靠配对，跳转保持在原缓冲区，磁盘上的 Kotlin 源码摘要也保持一致。首跑还发现 Inspector 在资源切换期间收到空对象，补齐空对象检查后复验未出现脚本错误。

真实 CodeEdit 同时复验私有、歧义和缺失声明拒绝，未保存重载精确落点，0／16／17 参数边界以及其余异步取消和缓冲区限制。构建、Inspector、Native 门禁、C# 30 个对照场景及 Debug／Release 各 62 个导出场景均通过，两配置 PCK 摘要一致。

[命令与产物摘要](results.json) · [修复前](before/editor-async-navigation-switch-tab.log) · [异步导航](async/editor-async-navigation.json) · [缓冲区](overlay/editor-overlay-bounds.json) · [可见性与重载](small/kcaretoverload-small.log) · [参数边界](arity/editor-arity-bounds.json) · [Inspector](editor-placeholder.log)
