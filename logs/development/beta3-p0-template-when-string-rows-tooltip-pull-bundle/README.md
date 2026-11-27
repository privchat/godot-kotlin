# beta3 模板导航、when 调试、字符串行、提示翻译与 Git 打包

被测提交 `16cd5c103696d902614589bd7532552f7c5c3a85`。基线 `7c6eb252ed980ab82797720021771ae21e4dbebc`。工具锁 SHA-256 `950ef923f1484667f72e773aea75202e7ad904b3537e96512ae928cfbee736f4`。官方 beta3 十步无头均退出 0。36 个共享 C# 探针及追加工作流通过。Debug／Release 各 64 场 ARM64 零失败，PCK SHA-256 均为 `94881c2a8d9372a58a26f836bbfc0891dbdc87234678777698eb57fdf5fa04be`。

- **P0-01／02 字符串模板导航**。CodeEdit 在普通、原始和嵌套字符串模板中定位真实表达式。同一输入经 Analysis API 和 FIR 回退核对，并拒绝普通文本、转义和嵌套字符串正文。
- **P0-03 多行 when 主体调试**。远程调试在两个主体求值前停下，六个既有停点的局部快照保持一致，并保留短路和副作用顺序。
- **P0-04／07 ULong 键字符串行**。完整 ULong 键域及 Unicode 和可空字符串行经过真实方法、Inspector 撤销重做和资源存储。官方 C# 对照非空形状的六条行为判据。
- **P0-05／07 原生 Control 提示文字翻译**。真实 SubViewport 的默认 TooltipLabel 按控件本地坐标选择翻译模式。官方 C# 与 Kotlin 同时核对翻译文字、默认提示专用范围、取消和释放。
- **P0-06 关联工作树 Pull 的已结算文件打包**。在 Git 引用继续推进以后，可直接将已验证的多文件终止记录打包，保留原文件的晚写入和模式。覆盖完成、回滚、8 文件及禁止覆盖。

Git/APFS 实跑覆盖所有权、归档身份、拒绝覆盖及并发索引锁。引用已发布但尚无结算证明的事务在 Git 继续变更后保留为未决。源码最终采样后的外部写入、实际窗口、GPU、签名和私有 Actions 仍待相应入口与环境。

[统一验收](ci-results.json) · [C# 对照](csharp-reference.json) · [Debug 导出](macos-export.json) · [Release 导出](macos-release-export.json) · [Git 已结算打包](linked-pull-bundle.log) · [原始日志](raw-logs.zip)
