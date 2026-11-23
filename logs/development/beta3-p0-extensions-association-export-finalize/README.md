# beta3 扩展导航、集合关联、导出覆盖及 Git 收尾

被测提交 `69dc269a2cf03970281901195f70aa4ef6e463c0`。基线 `e909c31212d5d5910a1a9256820fc736dd8b2f06`。工具锁 SHA-256 `950ef923f1484667f72e773aea75202e7ad904b3537e96512ae928cfbee736f4`。官方 beta3 十步无头全部退出 0，36 个共享 C# 探针及追加工作流通过。Debug／Release 各 64 场 ARM64 零失败，PCK SHA-256 均为 `023affeb9709bd65d2237eb0451ab10ce56c5886528236d06ea3ac91ec1575ff`。

- **P0-01／02 Kotlin Analysis API 扩展函数导航**。真实 CodeEdit 定位导入别名的泛型扩展、未保存实参引起的重载、安全调用和当前类成员扩展。四项由 Analysis API 选中，错型、歧义和私有声明拒绝，超 64 文件时 FIR 正确回退。
- **P0-03 集合关联、分组和映射断点**。六种同步 Iterable／Map 操作获得 18 个 IR 注入停点及 23 次实际远程停点和单步，验证局部值、重键覆盖、插入顺序、空输入、Sequence 限定及无额外求值。
- **P0-04／05／07 导出插件的预设覆盖**。原生 EditorExportPlugin 通过严格的布尔及文本覆盖调整实际导出。官方 Kotlin 与 C# 同输入核对锁定值、原配置保存、解除恢复、错形拒绝与注销清理，各启动并核对五个 PCK。
- **P0-06 引用已发布的单文件 Pull 断点收尾**。显式完成已有发布日志，保留原文件及索引 inode、旧描述符的迟到写入和活动状态。28 项新测试与 87 项既有 Git 生产回归通过。

源码反例使用旧可选后端得到空结果，旧全链路仍由 FIR 正确处理。新可选后端保留现有时限和文件预算。真实 CodeEdit 初跑命中了同页重绘的 minimap 诊断，按既有无头夹具关闭 minimap 后复验。外部文件在最终采样后写入的时隙、尚无引擎实例入口的测试仍待处理。

集合测试对相同输入核对调试注入前后的输出。范围为单选择器的同步 Iterable／Map 操作。两回调重载、惰性 Sequence、意图未知的重载保留既有行为。

导出覆盖只支持已验 Bool／String 选项和单个插件。C# 使用引擎字典形状。冲突策略、其他 Variant 形状和应用打包签名仍待验。

已发布单文件 Pull 收尾不重放文件交换或引用写入。官方 beta3 原生 Pull 端点返回 void，面板随后会重载打开场景。多文件和可以保全未保存编辑及撤销历史的原生操作入口仍待完成。环境复核确认 CodeLLDB 和 Developer ID Application 未检出，图形及 GPU 保留独立验收。

[统一验收](ci-results.json) · [C# 对照](csharp-reference.json) · [Debug 导出](macos-export.json) · [Release 导出](macos-release-export.json) · [Git 收尾](linked-pull-finalize.log) · [环境与原生边界](environment-and-vcs-boundaries.log) · [原始证据](raw-logs.zip)
