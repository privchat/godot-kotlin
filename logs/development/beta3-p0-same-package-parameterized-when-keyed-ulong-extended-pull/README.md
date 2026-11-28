# beta3 同包重载、可空泛型 when、无符号单元与多文件 Pull

被测提交 `faef1bb7d74e2cd05099eb481a8246bfcd68369e`。基线 `ab85b33bfbb0ea36e613f7b9d846b2b817274ec4`。工具锁 SHA-256 `950ef923f1484667f72e773aea75202e7ad904b3537e96512ae928cfbee736f4`。官方 beta3 十步无头均退出 0。36 个共享 C# 探针及追加工作流通过。Debug／Release 各 64 场 ARM64 零失败，PCK SHA-256 均为 `fdb6501b794f900af9daf95b580cf655206f7ec9fd7f82ef5524cd4849b95a08`。

- **P0-01／02 K2 同包跨文件重载导航**。真实 CodeEdit 在完整候选范围定位同包的 Int 和 String 重载，保持 FIR 对照与未保存内容，单测独立拒绝不完整范围、不同包、通配导入、私有及歧义的 K2 请求。
- **P0-03 可空与泛型 when 绑定断点**。可空标量和嵌套泛型主体在求值前命中，保留绑定前局部、分支绑定、退出后的局部和副作用顺序。
- **P0-04／07 全宽 ULong 行的整数及引擎键**。整数键、枚举键与标志键通过实际方法、Inspector、类型拒绝和资源往返。官方 C# 同输入核对已验的非空形状。
- **P0-06 关联工作树 9 至 32 文件的异树快进**。只在显式授权下替换既有根目录普通文件，验证 32 个长文件名、强制中断后的续跑、回滚、收尾及 Git 对象回收后的归档。

9 至 32 文件沿用原文件所有权、每份 1 MiB 和 16 KiB 日志证明上限。嵌套路径、增删与重命名由原有门禁拒绝。源码最终采样后的外部写入、实际窗口、GPU、签名和私有 Actions 等待对应条件。

[统一验收](ci-results.json) · [C# 对照](csharp-reference.json) · [Debug 导出](macos-export.json) · [Release 导出](macos-release-export.json) · [Git 多文件 Pull](linked-pull-extended.log) · [原始日志](raw-logs.zip)
