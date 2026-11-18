# Godot 4.8-beta3 编辑器、动画、调试与 Git

固定引擎提交 `c51ff06e8836a70ea905701c081bf94124dcd6ce`，macOS Apple Silicon。全程无头。

| 入口 | 核对点 | 证据 |
| --- | --- | --- |
| CodeEdit 跳转 | 0、16 实参由 Analysis API 定位，17 实参由 FIR 定位 | [结果](../editor-arity-bounds.json) |
| CodeEdit 未保存缓冲区 | 8/9 个标签、256000/256001 字符、保留标记、磁盘摘要 | [结果](../editor-overlay-bounds.json) |
| Godot 调试器与 ScriptBacktrace | lazy 冷热值、捕获对象、换挂及构造失败 | [断点](../lazy-debug-break.log) · [场景](../lazy-debug-probe.log) |
| AnimationPlayer 轨道采样 | 浮点、Vector2、默认及恒等回调、销毁 | [正例](../mixer-post-process-restored.log) · [灵敏度反例](../mixer-post-process-negative.log) |
| Git 原生暂存区 | 已提交、新仓库、坏引用、悬空对象、索引锁、写授权 | [七组](../vcs-unborn-green.json) · [原缺陷](../vcs-unborn-red.log) |
| 异步跳转 | 有效对照、磁盘替换、活动缓冲区编辑、存活和已退出进程的超时 | [五组](../editor-async-navigation.json) |
| 跨行 try 表达式 | 七次断点、十组值、短路与 finally 顺序 | [专项](../try-continuation-evidence.json) |
| 原生断点标记 | CodeEdit、面板、远端断点表与三轮清理 | [专项](../editor-headless-breakpoints.json) |
| KLIB 附件 | 反引号加号名称的三处源码坐标、错配与重复条目拒绝 | [四组](../editor-binary-plus.json) |
| 可空 ULong 容器 | 精确签名、NIL、默认值、溢出拒绝、保存重载 | [专项](../nullable-ulong-result.json) |
| C# 与 Kotlin 编辑器 | 配置警告、资源导入、三语言调用栈 | [专项](csharp-editor-focused.json) |
| ResourceLoader UID | 编辑器扫描完成后测到 UID 序列与注册前后 0/1/2/2 次派发 | [专项](editor-resource-uid-focused.log) |
