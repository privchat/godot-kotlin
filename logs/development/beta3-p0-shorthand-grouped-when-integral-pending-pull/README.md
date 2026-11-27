# beta3 简写模板、分组 when、整型行与待结算 Git 文件保全

被测提交 `70966792c9657b6baafae322951f00e8104691e1`。基线 `2c570d6857a37ffebacb6e7e1a3d58d5ff207c52`。工具锁 SHA-256 `950ef923f1484667f72e773aea75202e7ad904b3537e96512ae928cfbee736f4`。官方 beta3 十步无头均退出 0。36 个共享 C# 探针及追加工作流通过。Debug／Release 各 64 场 ARM64 零失败，PCK SHA-256 均为 `04725c025fb910ee24e98f4ef4adf08109d7b7656443af52bccecd9223c8cf21`。

- **P0-01／02 简写字符串模板导航**。CodeEdit 对普通、原始和嵌套模板内的短变量引用跳转。Analysis API 在完整项目候选范围内复核顶层属性，FIR 回退及原有带括号表达式保持通过，拒绝字面、转义、引号正文和注释。
- **P0-03 括号分组的 when 主体调试**。远程调试在两个已分组主体求值前命中，保留五个既有停点、局部快照、返回值和副作用顺序。
- **P0-04／07 ULong 键的 Int64 与 UInt32 行**。覆盖方法、Inspector、值域、资源往返和可空单元。在官方 C# 对照中，两个非空类型的默认值、边界和持久化结果一致。
- **P0-06 保全关联工作树的待结算原文件**。中断且引用已变化时，可在仍能核对 Git 对象和原 inode 的条件下只读复制原文件，保留迟到写入。部分交换仅暴露已验证原文件，完整多文件才可一次打包。

Git/APFS 实跑覆盖发布后继续提交、部分交换、丢失 Git 对象、替换 inode、覆盖拒绝及活动锁。没有结算证明的事务仍保持未决。源码最终采样后的外部写入、实际窗口、GPU、签名和私有 Actions 仍待相应入口与环境。首轮构造函数悬停未通过夹具的 18 秒观察窗口。同一候选的专项复跑通过。最终夹具按现有 20 秒生产预算加交付余量观察，生产超时未改。

[统一验收](ci-results.json) · [C# 对照](csharp-reference.json) · [Debug 导出](macos-export.json) · [Release 导出](macos-release-export.json) · [Git 待结算原文件](linked-pull-pending-preimages.log) · [原始日志](raw-logs.zip)
