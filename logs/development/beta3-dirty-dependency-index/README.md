# 官方 beta3 未保存标签页的索引依赖

跳转请求需要另一个未保存标签页中的声明时，预算证明同时检查该声明的磁盘依赖。未参与解析的标签页不加入这项证明。

实际无头 CodeEdit 使用 773 个 Kotlin 文件。旧宿主在依赖声明因磁盘索引预算落下时仍返回一个只读坐标。修复后拒绝这一不完整的结果，完整依赖和无关标签页两个对照仍准确跳到 Int 重载。各轮均保留缓冲区原样。真实 CodeEdit 的 20 组回归和宿主 61 组用例全部通过。[真实编辑器](focused.log) · [宿主对照](index-before.json) · [修复后](index-after.json)

功能提交 `c5e51ed5a445efbd2f57e886ceaeb97d0bb241e2` 通过官方 beta3 十步无头回归。Debug 与 Release 各运行 64 个场景，PCK SHA-256 一致。[回归记录](ci-results.json) · [产物与原始日志](raw-logs.zip)
