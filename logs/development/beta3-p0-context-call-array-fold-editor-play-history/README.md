# beta3 上下文导航、数组调试、编辑器 Play 与 Git 历史

被测提交 `296cf43421eb0673bc6eb9d69a5e8d50f6da82aa`。基线 `214b3f2e3cfe9b6234a1190c75d63bd0ea9fde1b`。工具锁 SHA-256 `950ef923f1484667f72e773aea75202e7ad904b3537e96512ae928cfbee736f4`。官方 beta3 十步无头均退出 0。36 个共享 C# 探针及追加工作流通过。Debug／Release 各 64 场 ARM64 零失败，PCK SHA-256 均为 `9d5a127654b19019d5c38422ebe1d4e5ad41feaa87fda3827d59b28e683f71b5`。

- **P0-01／02 Kotlin 上下文参数导航**。真实 CodeEdit 通过 K2 Analysis API 定位源码扩展函数和属性，覆盖带类型的上下文参数、重载、未保存覆盖，验证五次索引定位和四次拒绝或回退。
- **P0-03 数组折叠、归约和扫描调试**。官方 Godot 原生调试器在 23 个停点验证回调次序、索引、累加器、步入以及空和单元素输入，原有 25 个归约停点通过。
- **P0-05／07 编辑器插件 Play 工作流**。真实编辑器与官方 C# 同输入复验两轮启动拒绝、定制启动参数、远程断点、恢复、卸载及卸载后启动。两条实现的游戏产物校验值一致，Kotlin 实例计数清零。
- **P0-06 异树 Pull 历史回收后恢复**。对新退役归档核验有界 Git 对象证明。Git 回收原对象后仍能核验及复制保留的原 inode 数据，15 项专项及 182 项既有 Git/APFS 控制通过。

上下文作用域超预算或来自尚无源码声明的 context 块时继续交由 FIR。独立宿主对照中，数组探针修改前后业务结果一致，新探针捕获 18 次真实执行回调。Play 验证在无头模式中覆盖编辑器的生命周期，图形界面操作另行验收。超过 Git 对象证明限额的归档及旧归档仍依赖现场 Git 对象。

[统一验收](ci-results.json) · [C# 对照](csharp-reference.json) · [Debug 导出](macos-export.json) · [Release 导出](macos-release-export.json) · [Git 恢复](linked-pull-history-gc.log) · [原始日志](raw-logs.zip)
