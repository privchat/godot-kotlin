# beta3 导入属性、显式类型 when、枚举行和 Git 树拼写

被测提交 `82a219d3a815a6f4d688ed7e35b57f30507ae730`。基线 `2558f2038c740a812b80f5c4a8c762c0f7497a29`。工具锁 SHA-256 `950ef923f1484667f72e773aea75202e7ad904b3537e96512ae928cfbee736f4`。官方 beta3 十步无头均退出 0。36 个共享 C# 探针及追加工作流通过。Debug／Release 各 64 场 ARM64 零失败，PCK SHA-256 均为 `0dd8a84df8e315d8f37b7b769298d004107d87f75631bd2bb2b9c9f74acfd953`。

- **P0-01／02 导入属性的 K2 导航**。真实 CodeEdit 通过 Analysis API 精确跳到直接导入属性和别名可变属性。完整候选范围和两阶段回执通过，保持 FIR 路径，并独立拒绝遮蔽、写入和不完整范围。
- **P0-03 显式类型 when 绑定调试**。简单类型和跨行限定类型的初始化器求值前命中源码断点。核对外层同名局部、分支绑定、返回值及原有副作用顺序。
- **P0-04／07 ULong 键的枚举与标志行**。真实方法、Inspector 及资源往返覆盖生成枚举和位字段，保留标志位和全宽键。官方 C# 对照两个相同非空容器工作流。
- **P0-06 Git 树目标拼写保全**。旧版单文件快进可在 Git 树含同名折叠目标时完成发布。新版在工作树写入前复核两个提交的根树；实时或归档证明中的目标别名均拒绝。

首轮专项的既有可调用属性补全在观察窗口内没有返回候选，原始失败日志随包保存。同一提交独立复测及正式回归通过，生产时限和夹具均未改。Git/APFS 已覆盖 ASCII、Unicode 折叠、目录同名、现有实时与归档证据。该护栏不扩展异树写入范围。源码最终采样后的外部写入、实际窗口、GPU、签名和私有 Actions 仍待相应入口与环境。

[统一验收](ci-results.json) · [C# 对照](csharp-reference.json) · [Debug 导出](macos-export.json) · [Release 导出](macos-release-export.json) · [Git 树拼写](linked-pull-tree-spelling.log) · [原始日志](raw-logs.zip)
