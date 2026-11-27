# beta3 反引号模板、绑定 when、窄整数行与 Git 对象证明

被测提交 `bce8a736f547f964406f9ed61a07e2d86178d866`。基线 `28f99a35b1f19dbdbdd914f75b91cb47445de169`。工具锁 SHA-256 `950ef923f1484667f72e773aea75202e7ad904b3537e96512ae928cfbee736f4`。官方 beta3 十步无头均退出 0。36 个共享 C# 探针及追加工作流通过。Debug／Release 各 64 场 ARM64 零失败，PCK SHA-256 均为 `9796c75ec3dff0f3aaf9265332012afa4e2ed563aed81b6301543be3a3cf8776`。

- **P0-01／02 字符串模板内反引号导航**。真实 CodeEdit 在普通、原始和嵌套模板内定位反引号名对应的准确重载。完整范围的 Analysis API 与 FIR 均通过，并核对字面文本、转义、注释和未保存内容。
- **P0-03 带绑定的分组 when 主体调试**。两个主体在求值前命中源码断点，停点显示绑定前的同名局部，分支内绑定值及退出后的外层局部保持正确。
- **P0-04／07 ULong 键的窄整数行**。Byte、UByte、Short、UShort 的非空与可空 Kotlin 行覆盖方法、Inspector、范围拒绝及资源往返。官方 C# 用四个对应非空形状核对同输入结果。
- **P0-06 发布 Git 恢复日志前保存对象证明**。将受限且核验的 Git 对象与暂存日志一起发布。实际 SHA-1 和 SHA-256 仓库回收后，可只读取回挂起、完成或回滚保留的文件，覆盖坏证明和超限拒绝。

新日志在发布前保存 1 MiB 上限内的 commit、tree 和逐文件 blob，超限日志回到原有实时 Git 校验。归档证明用于只读复制，工作树写入及结算仍验证实时状态。源码最终采样后的外部写入、实际窗口、GPU、签名和私有 Actions 仍待相应入口与环境。

[统一验收](ci-results.json) · [C# 对照](csharp-reference.json) · [Debug 导出](macos-export.json) · [Release 导出](macos-release-export.json) · [Git 对象证明](linked-pull-journal-proof.log) · [原始日志](raw-logs.zip)
