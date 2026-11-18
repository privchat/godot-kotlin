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

## 最终候选的统一验收

`3e1f67af` 完成干净副本的 10 项无头验收。首跑在场景 ID 门禁发现三份夹具缺少标识。修正只涉及场景及节点 ID，受影响探针与最后两道门禁在同一副本复验，后续步骤续跑。见 [首跑退出码](combined/ci-before-scene-uid.json) 与 [续跑日志](combined/ci-dev-check-resumed-last-gates.log)。说明中的专项日志保留原始验证，统一回归的源码和产物摘要见 [结果索引](combined/summary.json)。C# 与 Kotlin 对照覆盖 30 个共享场景，281 条行为行相同，另有编辑器配置警告、实际导入和三语言调用栈。Debug／Release 导出分别跑通 62 和 62 个场景，PCK SHA-256 一致，均无 Kotlin 源码和 JVM 链接。见 [逐步退出码](combined/ci-results.json)、[整组回归](combined/ci-dev-check.log)、[C# 对照](combined/csharp-reference.json)、[Debug 产物](combined/macos-export.json) 和 [Release 产物](combined/macos-release-export.json)。
