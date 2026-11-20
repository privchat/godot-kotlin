# 官方 beta3 编辑状态、路径搜索与 Git 传输验收

精确提交 `cdb2db6ffd4f4008dedf34fba9e4ec53adffca93` 的官方 Apple Silicon beta3 十步无头回归全部退出 0。36 组共享 C# 对照通过。Debug 与 Release 各 64 场 ARM64 零失败，PCK SHA-256 同为 `8b4ce24aa94c34f8c17be4d42a20d09562d52f70fa818045a71ca44a8ecaff37`。

- P0-01。真实 CodeEdit 从空结果和旧候选未变两种状态，都能重新分析，显示跨文件新出现的匹配。核对等待中的请求去重及活动缓冲区。
- P0-02。点击源码导航会取消低优先级的补全和悬停，真实 CodeEdit 验证抢占与缓冲区不变。原整批两类属性定位曾超出测试时限。保留原始失败及旧队列复现。可空库类型别名链通过真实 CodeEdit 查询，精确跳转。保留 KLIB 和构造器源码的等宽错配附件被拒绝。
- P0-03。真实远程调试器验证 takeIf、takeUnless 和两个 runCatching 的动态局部值。两处 repeat 控制保留保守快照，结果和副作用顺序经 Kotlin/Native 对照。
- P0-04。八种 Int32 行字典通过原生方法、存储、Inspector 和 C# 枚举键对照。整数溢出和错型均整次拒绝，保持原值。
- P0-05／07。通过真实 AStar3D 引擎搜索核对精确点 ID、权重、估算、过滤、禁用、严格与部分路线、脚本替换和清理。官方 C# 与 Kotlin 对比同输入。托管最终释放时机独立记录。
- P0-06。经授权的规范相对路径通过实际分支 Push、Fetch 和同树 Pull。十九场也覆盖符号链接、别名、地址重写、钩子和授权拒绝。子模块继续沿用已验收的地址规则。

[十步结果](ci-results.json) · [C# 对照](csharp-reference.json) · [Git 证据](editor-vcs.json) · [原始日志](raw-logs.zip)
