# beta3 类型导入、集合查找、Inspector 与 Git

被测提交 `0e0ef58a277c798cf98ed18a19bd8f94ef11d3e1`。基线 `9eba141d0754c9d2a5f0c0caf3ae41f64508ce1e`。工具锁 SHA-256 `950ef923f1484667f72e773aea75202e7ad904b3537e96512ae928cfbee736f4`。官方 beta3 十步无头全部退出 0，36 个共享 C# 探针及追加工作流通过。Debug／Release 各 64 场 ARM64 零失败，PCK SHA-256 均为 `5ffbd9b95119736606547e67953dfdb8831bd781e6420c9a57333381b3710cb4`。

- **P0-01／02 Kotlin 类型导入导航**。真实 CodeEdit 定位普通类、类型别名、嵌套类型、注解及其外层声明。16 项核对同时覆盖旧的函数和属性导航、缓冲区及磁盘保留、歧义和不可见拒绝。
- **P0-03 Kotlin 集合查找谓词断点**。Iterable 的 firstOrNull、find、lastOrNull、singleOrNull，以及 List 的 lastOrNull 和 findLast 经 18 次真实远程停点验证。核对局部值、正反向遍历、空集合、重复命中提前结束和 Sequence 控制。
- **P0-04／05／07 自定义 Inspector 分组与属性行**。官方 Kotlin 与 C# 同输入验证真实 Inspector 分类和分组、只读切换、属性更新、撤销重做、注销恢复及脚本持有者清理。
- **P0-06 关联工作树 Add Remote**。真实 Git 面板仅在上游 Git 已启用 worktreeConfig 且存储库与本地裸仓均获精确授权时写入私有配置。16 项核对覆盖锁、同名、路径改写与配置行续接拒绝和相邻工作树保全。

原生部署预检曾因新 Inspector 脚本未进入编辑器专用白名单失败。归档保留第一次退出和断言。Git 对照同时复现了 CRLF 转义续行吞掉新配置段，本候选保留该输入的原始配置。

类型导入只定位编译器完整解析的路径。关联工作树异树 Pull 的持久归档恢复和源码最终采样后的独立写入窗口仍保留在 TODO。

[统一验收](ci-results.json) · [C# 对照](csharp-reference.json) · [Debug 导出](macos-export.json) · [Release 导出](macos-release-export.json) · [Git 专项](focus-linked-remote.json) · [Inspector 专项](focus-inspector-result.json) · [原始证据](raw-logs.zip)
