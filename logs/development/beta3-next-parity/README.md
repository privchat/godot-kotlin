# Godot 4.8-beta3 编辑器、动画、调试与 Git

固定引擎提交 `c51ff06e8836a70ea905701c081bf94124dcd6ce`，macOS Apple Silicon。全程无头。

| 入口 | 核对点 | 证据 |
| --- | --- | --- |
| CodeEdit 跳转 | 0、16 实参由 Analysis API 定位，17 实参由 FIR 定位 | [结果](../editor-arity-bounds.json) |
| CodeEdit 未保存缓冲区 | 8/9 个标签、256000/256001 字符、保留标记、磁盘摘要 | [结果](../editor-overlay-bounds.json) |
| Godot 调试器与 ScriptBacktrace | lazy 冷热值、捕获对象、换挂及构造失败 | [断点](../lazy-debug-break.log) · [场景](../lazy-debug-probe.log) |
| AnimationPlayer 轨道采样 | 浮点、Vector2、默认及恒等回调、销毁 | [正例](../mixer-post-process-restored.log) · [灵敏度反例](../mixer-post-process-negative.log) |
| Git 原生暂存区 | 已提交、新仓库、坏引用、悬空对象、索引锁、写授权 | [七组](../vcs-unborn-green.json) · [原缺陷](../vcs-unborn-red.log) |
