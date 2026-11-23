# beta3 导入导航、集合谓词及引擎工作流

被测提交 `375b290700227d6be7cac84b481645d2376cd17a`。基线 `67d1b889b403567e2eb6bcc8d33acce1e85b73c6`。工具锁 SHA-256 `950ef923f1484667f72e773aea75202e7ad904b3537e96512ae928cfbee736f4`。官方 beta3 十步无头全部退出 0，36 个共享 C# 探针及追加工作流通过。Debug／Release 各 64 场 ARM64 零失败，PCK SHA-256 均为 `f3eb23860955b1a187a502e275efa8f9633fa79c0ea5ceed765df177d90da758`。

- **P0-01／02 Kotlin 导入别名与源声明定位**。真实 CodeEdit 能从唯一可见的顶层函数、扩展属性导入名和别名声明跳到源码。既有别名用法保持精确，拒绝有歧义、不可见或无法证明的导入。
- **P0-03 标准集合 any、all、none 谓词断点**。Iterable 和 Map 的作者条件经十四个远程停点验证。核对解构、真假、提前结束、空集合和副作用顺序。
- **P0-04／05／07 glTF 导入子节点注入**。允许 appendGltfNode 的源场景节点为空。官方 Kotlin 与 C# 同输入验实际插入、映射、打包、拒绝、注销及引用释放。
- **P0-06 关联工作树固定提交 Git daemon 接收**。显式授予规范 URL 和独立获授权的完整提交 OID。32 项真实编辑器验证覆盖地址、同树 Pull、错误授权和不安全写入拒绝。

导入导航的正反例等待真实 Kotlin 信号处理器就绪。拒绝控制采用冲突别名，锁定编译器接受并告警的运算符别名保留原跳转行为。

首次正式回归中，新增 8 项导入导航通过后，既有编辑器总时限先于命名参数探针耗尽。总时限补入新增探针自身的 180 秒额度，单项期限和断言维持原约定。首次退出、日志和后续正式结果分别归档。

关联工作树异树 Pull 的归档恢复和源文件最终采样后的并发窗口继续保留在 TODO。

[统一验收](ci-results.json) · [C# 对照](csharp-reference.json) · [Debug 导出](macos-export.json) · [Release 导出](macos-release-export.json) · [Git 专项](editor-vcs-linked-git-daemon.json) · [原始证据](raw-logs.zip)
