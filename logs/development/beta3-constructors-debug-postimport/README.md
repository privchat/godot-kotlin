# Godot 4.8-beta3 构造器、调试器与场景后处理验收

macOS arm64 上使用工具锁中的官方引擎和导出模板。所有进程以无头模式运行，官方 C# 对照使用锁定的 .NET 归档和 SDK 10.0.403。

- **KLIB 继承声明跳转**。旧编译插件漏掉派生类父类型列表的委托构造调用。修复后，以编辑器选中范围、FIR 所属构造器与 IR 签名核对只读源码。七项覆盖主构造器、String 和 List 次构造器、含类体派生类、internal 拒绝、歧义拒绝与普通构造调用对照。分别编译独立 Native 消费者，真实 CodeEdit 及宿主选择都符合预期。 [修复前](constructors-before/editor-secondary-constructors.json) · [修复后](constructors/editor-secondary-constructors.json)
- **布尔续行调试**。同一个 Debug scene 在引擎调试器停 12 次，逐次比对完整局部值。纯 `if` 或无主体 `when` 组合用作内联调用条件时，断点显示已经更新的值。无法证明纯度时保持保守快照，副作用顺序和结果维持原有契约。 [旧版新判据](debugger-before/boolean-1118-old-green-contract.log) · [修复后](boolean-choice-debug.log)
- **场景后处理**。同一编辑器驱动实际导入 `.escn`。Kotlin 与官方 C# 的七条行为逐字一致，检查每次导入产物、修改选项、无效脚本类型、注销后的回退和对象释放。两侧首次导入和工作流都退出 0。 [C# 对照结果](csharp-reference.json) · [C# 原始日志](csharp-reference-postimport-csharp.log) · [Kotlin 原始日志](csharp-reference-postimport-kotlin.log)

引擎按脚本语言分别返回调用栈。官方 C# 的引擎局部值与成员回调为空。此处已复核工具锁对应源码，并保留既有混合语言运行对照。 [固定引擎源码摘录](csharp-debugger-source-boundary.txt)

场景后处理负对照改错子节点名，C# 与 Kotlin 均退出 1 并报告两个失败。还原后两侧退出 0。 [负对照](postimport-controls/postimport-reference-negative.json)

统一验收初跑发现新的布尔调试夹具缺少脚本注册表要求的 `kotlin_state()`。补齐夹具和镜像源码后，从干净副本重新执行原门禁。主体检查记录 123 条通过标记。Debug 和 Release 各实跑 64 场，两边 PCK 摘要一致，产品中没有 Kotlin 源文本。 [首次回归日志](whole-suite-before-registry-fix/ci-dev-check.log) · [最终回归日志](ci-dev-check.log) · [导出报告](macos-release-export.json)

最终候选 `86520711` 的干净副本十步均退出 0。官方引擎的 31 个共享场景有 285 条逐字相同的行为输出，场景后处理再有 7 条逐字相同。 [十步退出码](ci-results.json) · [来源与产物摘要](results.json)
