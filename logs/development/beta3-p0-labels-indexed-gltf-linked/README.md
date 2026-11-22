# beta3 命名实参、索引映射断点、glTF 图像及关联工作树 HTTPS

被测提交 `fc6ff9c4d5e2a6ba60b32bc08da254fb5cf14cea`，基线 `e545f982e50e8781a174c3c2989dba10a3a66f12`，工具锁 SHA-256 `950ef923f1484667f72e773aea75202e7ad904b3537e96512ae928cfbee736f4`。官方 beta3 十步无头全部退出 0，36 个共享官方 C# 探针和追加同输入工作流通过。Debug 和 Release 各 64 场 ARM64 零失败，PCK SHA-256 均为 `2ffd8444d3428a8b78f73d5214c7909cebc4a9cbcffa8cdb98bb71209a09449e`。

- CodeEdit 的命名实参从 FIR 已解析的实参到形参映射取得真实源码位置。两种重载和构造器参数精确跳转，普通调用名仍精确，未知标签与歧义调用拒绝。
- `Iterable.mapIndexed` 官方远程调试验逐项作者表达式停点、索引、解构局部值、副作用顺序和离开作用域。空集合、自定义重名及惰性 Sequence 控制通过。
- glTF 官方 C# 与 Kotlin 通过实际 GLTFDocument 导出内嵌 GLB 和外部 glTF／PNG，再冷读恢复同一像素。格式回退、Kotlin 错误 MIME／图片索引拒绝、注销和对象清理通过。工作流使用真实 CPU 图像，走官方无头引擎。
- 关联工作树 HTTPS Fetch 和同树快进 Pull 实跑 21 个面板用例。准备阶段持有分支、跟踪引用和 HEAD 锁后再检查真实引用类型。迟到的同 OID 符号引用被保留，锁超时、脏态、异树、错误授权均拒绝。未扩展到异树写入。

[统一验收](ci-results.json) · [C# 对照](csharp-reference.json) · [Debug 导出](macos-export.json) · [Release 导出](macos-release-export.json) · [原始证据](raw-logs.zip)
