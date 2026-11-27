# beta3 连续导航、循环条件调试、布尔行和 Git 文件恢复

被测提交 `f7fa782fb2466dbd75077bae667e72aa8982d235`。基线 `0502aae6ed21c17a5e3e92528c96efd63be9efa4`。工具锁 SHA-256 `950ef923f1484667f72e773aea75202e7ad904b3537e96512ae928cfbee736f4`。官方 beta3 十步无头均退出 0。36 个共享 C# 探针及追加工作流通过。Debug／Release 各 64 场 ARM64 零失败，PCK SHA-256 均为 `705203c921ca4f9f7929742ae121a29a6eeae3134e5037fd6c01718c769e604b`。

- **P0-01／02 连续 CodeEdit 导航**。真实编辑器中，新的不同跳转取代仍在等待的旧请求。同目标请求合并，验证选中的声明和未保存内容。
- **P0-03 do/while 尾条件的局部变量**。初始化完成后的 continue 可在尾条件停下并读取局部变量。真实远程调试得到三个停点，保留绕过初始化路径的拒绝。
- **P0-04／07 ULong 键布尔行**。覆盖原生方法、可空单元、类型拒绝、Inspector 撤销重做和资源存储。官方 C# 同输入核对六项非空形状行为。
- **P0-06 关联工作树 Pull 的已结算文件恢复**。已结算且保全原 inode 的文件可在 Git 引用继续推进后只读复制。保留编辑器迟到写入，十二个实际 Git 用例覆盖拒绝和忙状态。

Git/APFS 实跑覆盖所有权、归档身份、拒绝覆盖及并发索引锁。引用已发布但尚无结算证明的事务在 Git 继续变更后保留为未决。源码最终采样后的外部写入、实际窗口、GPU、签名和私有 Actions 仍待相应入口与环境。

[统一验收](ci-results.json) · [C# 对照](csharp-reference.json) · [Debug 导出](macos-export.json) · [Release 导出](macos-release-export.json) · [Git 已结算恢复](linked-pull-sealed.log) · [原始日志](raw-logs.zip)
