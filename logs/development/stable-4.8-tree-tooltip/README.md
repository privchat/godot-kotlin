# Godot 4.8-stable 多列 Tree 原生提示

在游戏窗口的任务树第二列悬停，Kotlin 和 C# 都能通过公开 API 更新单元格说明，但旧构建的原生弹窗仍显示旧文案。可选引擎在重新绘制后复核指针命中的提示。单独修改说明、标题提示或自动提示开关，也会请求重绘。

| 路径 | Metal 窗口实测 |
|---|---|
| 单元格 | 同一位置显示新说明。另一列更新时保留当前原生弹窗。清空自定义说明后显示单元格文案，改名后即时刷新。 |
| 开关 | 关闭自动提示会清理当前弹窗。重新开启时等到下一次悬停。 |
| 行内按钮和列标题 | 只修改提示文字即可刷新原生弹窗。清空标题提示会关闭弹窗。 |
| 结构变化 | 折叠、展开和移除子项会重新命中该位置的行。清空树后没有旧提示，也没有残留节点。 |

普通版和 .NET 版由同一锁定源码构建。修复前后在 Metal Mobile 和 Forward+ 各用 Kotlin 与 C# 复跑，共八组。四个修复版运行各抓取四张真实原生提示窗口的图像。每个后端及构建的 Kotlin 与 C# 对应图像 SHA-256 一致。观察器在全部窗口运行中确认测试应用未激活，前台应用和实体指针保持不变。

## 复跑

先在 Godot 4.8-stable 锁定源码上应用被动窗口和进程内指针补丁，再叠加资源提示、场景树及 ItemList 刷新补丁。保留普通版和 .NET 版对照二进制，再应用 [Tree 刷新补丁](../../../patches/godot-4.8-stable/tree-tooltip-refresh.patch)。官方签名的 .NET app 为 C# 探针提供 SDK。

```sh
python3 -B dev.py build-staged
python3 -B parity/tree-tooltip/run.py \
  --before /path/to/original --before-mono /path/to/original-mono \
  --after /path/to/fixed --after-mono /path/to/fixed-mono \
  --official-mono-app /path/to/Godot_mono.app --logs /tmp/godot-tree-tooltip
```

[双语窗口结果](result.json)

同一修复构建复验了场景树的连续更新、节点删除和标签切换。ItemList 同样通过两个 Metal 后端的原生列表提示回归。[场景树结果](scene-regression.json) · [ItemList 结果](item-regression.json) · [构建、原生窗口日志与截图](window-logs.zip)

修复随可选引擎补丁交付。正式 Developer ID 签名、公证和远端 Apple Silicon CI 仍需对应凭据。

## 官方无头回归与双档导出

官方 4.8-stable 的初次全量运行通过工具安装、构建和 Kotlin/Native 门禁。运行时、调试器、源码分析、VCS 和编辑器用例执行完成后，检查在最后的场景标识门禁退出 1。录制夹具缺少场景 UID 和根节点 `unique_id`。使用 Godot 生成并保存两项标识，复核场景内容仅增加这两项元数据。重新执行失败门禁、随后的 LLDB 检查和完整剩余阶段。清单保留初次退出码与复跑日志。

- 场景标识门禁覆盖 142 个受版本控制的场景。LLDB 断点、步进、局部变量、调用栈和异常定位通过。
- 受修复影响的 MovieWriter 真实 Metal 录制夹具单独复跑 9 组。Kotlin 与 C# 的受支持录制、拒绝、释放和原生 AVI 回归通过。
- 官方 Debug 和 Release 各通过 65 项包内探针。两档 PCK 的 SHA-256 一致。实际绑定 UUID、签名和产物摘要已核对，产物无 JVM 链接。无头示例通过。
- 官方签名的 .NET 编辑器与 .NET SDK 10.0.403 通过 36 项共享探针，共 337 行行为输出一致，另有 209 组专项通过。

[回归与复跑清单](full-ci.json) · [原始日志、产物报告与录制对照](full-ci-logs.zip)
