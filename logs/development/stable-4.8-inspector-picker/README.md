# Godot 4.8-stable · Inspector 原生节点选择器

2026-12-14，macOS arm64，基线 597e48d73。复用 [跨层节点](../stable-4.8-inspector-paths/README.md) 的 Kotlin/Native 工具库，SHA-256 6832d3bc261fc2e518910881719c6c2be24ab1c14b71aca9bd12062857a4f662。客户端和部署库没有变化。

在同提交 6b1d9928d 的非激活普通版和 .NET 版 Metal 编辑器中，用窗口 ID 定向发送进程内点击。两次窗口运行均保持前台应用和系统指针不变。SceneTreeDialog 必须是未获焦点的独立子窗口。官方签名版负责无头对照和所有存盘重载。无头改绑使用属性信号，未计入原生弹窗次数。

| 实际操作 | Kotlin 与 C# 观察 |
|---|---|
| 打开 body 的选择器 | 每次均能选中根和 Unit 下各三个同名 Anchor。仅 Unit 开放子节点编辑，Pinned 内部的 Anchor 未列为可选项 |
| 点 Third/Anchor 后取消 | 原引用仍为 First/Anchor |
| 点 Second/Anchor 后确认 | 对象身份和相对路径匹配。点击原生还原、撤销、重做依次得到空、Second/Anchor、空 |
| 从 Assign 打开并确认 Unit/Third/Anchor | 重新保存后根指向跨实例目标，Unit 自身引用跟随父场景变化，Pinned 保留自己的 Third/Anchor |

两种语言共六次选择器操作，三对 700×1400 弹窗 PNG 逐字节一致，三个选中状态互不相同。另有四张 Inspector 行截图、24 个编辑状态及两版父场景共 24 个引用读回。归档含日志、脚本、截图、保存场景与工具库构建记录。本轮未验证实体键鼠或系统文件选择器。发布权限沿用[同日预检](../stable-4.8-inspector-paths/preflight.log)，有效签名身份为零，公证配置查询退出 69，GitHub CLI 认证检查退出 1。正式发布和远端 CI 仍待核验。

```sh
i=parity/inspector-revert
e=logs/development/stable-4.8-inspector-picker
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$i/verify_picker.py" "$e"
# ordinary 和 managed 为同提交的非激活编辑器，mono_app 为官方 .NET 应用
out=$(mktemp -d)
python3 -B "$i/build_tool.py" "$out/fixture" --nodes
GODOT_KOTLIN_LONG_QUIET=1 python3 -B "$i/run.py" --nested --picker --tool-fixture "$out/fixture" --engine "$ordinary" --mono "$managed" --official-mono-app "$mono_app" --logs "$out/run"
```
