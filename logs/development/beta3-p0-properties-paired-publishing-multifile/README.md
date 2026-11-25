# beta3 属性导航、双选择器调试、发布预设及多文件 Pull

被测提交 `bcfff391e6c4168704baf48075c6bb8e16edecdd`。基线 `259318a6b81bac0bb1e0b7db0300010529540538`。工具锁 SHA-256 `950ef923f1484667f72e773aea75202e7ad904b3537e96512ae928cfbee736f4`。十步官方 beta3 无头全部退出 0，36 个共享 C# 探针及追加工作流通过。Debug／Release 各 64 场 ARM64 零失败，PCK SHA-256 均为 `6527eb08812f33ad2d6aced854e98bf1daf5015b27ccd54e0fa89917a6fa7d15`。

- **P0-01／02 Kotlin Analysis API 扩展属性读取导航**。真实 CodeEdit 通过 Analysis API 定位泛型和可空接收者、导入别名、未保存接收者类型修改、可变属性读取和类内成员扩展。五次精确定位、三次拒绝及 65 文件 FIR 回退通过。
- **P0-03 集合双选择器断点**。Iterable 的双回调 associateBy 和 groupBy 各自停在键和值表达式。20 次真实远程停点含三次单步进入帮助方法，核对局部值、键值求值顺序、重复键、可空分组、提前退出及空输入。
- **P0-04／05／07 类型化发布预设**。支持精确 Int64、有限 Float64、Vector2i 和具有范围或枚举提示的选项。Kotlin 和官方 C# 同输入核对实际预设、用户值保存、策略覆盖与清理，各启动六个 PCK，覆盖错误配置、Debug、Release 和强制配置。
- **P0-06 有界多文件异树 Pull**。显式事务支持 2 至 4 个现有根目录普通文件。逐文件中断可回滚重试，引用已发布可收尾，保留历史 inode 和迟到写入并可按文件导出。27 项新增及 115 项单文件回归通过。

旧引擎全链路通过 FIR 正确定位这些扩展属性，可选 Analysis API 没有选中。新后端接通普通读取，赋值、复合赋值和增减操作保留 FIR。文件预算与最终采样之后的外部写入窗口未扩大。

双选择器宿主红绿同输入输出相同，新增 15 个作者表达式停点。原生和远程探针另核对原语义、同名外的局部隔离和 Sequence 对照。双选择器范围限已核实的 Iterable 重载。

发布预设对比实际 PCK 特征和载荷，分别记录各次哈希。超出类型化发布选项合同的任意 Variant 和多插件冲突顺序仍待核对。

现有单文件命令保持 v1。新版支持根目录中原有普通文件，嵌套路径、增删重命名和超文件预算会拒绝。官方原生 Pull 回调无成功返回，后续可能重载已打开场景。保全未保存编辑及撤销历史的原生入口仍待完成。

本机未检出 Privchat SDK 默认位置、CodeLLDB 与 Developer ID Application。实际窗口、GPU、签名、公证及远端 CI 保留各自验收条件。

[统一验收](ci-results.json) · [C# 对照](csharp-reference.json) · [Debug 导出](macos-export.json) · [Release 导出](macos-release-export.json) · [多文件 Git 证据](linked-pull-multi.log) · [环境边界](environment-and-vcs-boundaries.log) · [原始日志](raw-logs.zip)
