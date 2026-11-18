# 官方 beta3 脚本与普通文本标签页

同时打开 JSON 和未保存的 Kotlin 脚本时，Godot 的编辑器列表包括普通文本标签页，脚本资源列表只包括脚本。旧实现拒绝了这次合法导航。过滤已知的普通文本编辑器后，在 JSON 位于目标 Kotlin 标签页之前或之后的两种顺序中，真实 CodeEdit 都跳到未保存的 Int 重载第 25 行，磁盘文件和原标签缓冲区保持原样。[基线](before.json) · [修复后](after.json)

覆盖标签页数和合计字符数的界内与越界，以及受保留标记污染的缓冲区，共七组无头测试通过。[专项记录](focused.log)

整合功能提交 `3e57b4d1533bfbe4f93887a28f7c9b5cec40bc27` 通过官方 beta3 十步无头回归，Debug 和 Release 各运行 64 个场景，PCK SHA-256 一致。[整批回归](ci-results.json) · [原始日志和产物清单](raw-logs.zip)
