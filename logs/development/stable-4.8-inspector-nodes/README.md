# 4.8-stable · Inspector 清空继承节点后重开场景

在 610e6ccbb 上扩展双语工具脚本。官方 6b1d9928d 普通版与 .NET 版无头编辑器通过 EditorProperty 写入，同源[非激活 Metal 构建](../stable-4.8-word-hover/inputs.json)使用原生还原按钮。窗口内注入操作，两条窗口日志均记录未激活、前台和系统指针未变。没有改动游戏库或导出模板。

## 实测行为

工具脚本仅实现可还原判断，允许还原。根节点和 Unit 各有自己名为 First 的子节点。加载及撤销时按对象身份验证引用，清空、重做及清理历史后验证根节点字段为空，Unit 保留自身引用。保存后检查场景文本，再用官方游戏进程分别加载两个版本的父场景。

| 对象 | 保存后的覆盖 | 父场景指向 First | 父场景改指 Second |
|---|---|---|---|
| 根节点 body | 无 | 自己的 First | 自己的 Second |
| Unit 的 body | 无 | Unit/First | Unit/Second |
| Pinned 的 body | 显式 NodePath | Pinned/Third | Pinned/Third |
| 根节点 icon 和 settings | 显式 null | 空 | 空 |

首次假设 body 与纹理一样会保存 null，官方 C# 首次重载即失败。归档 initial 中的 csharp-saved.tscn 未写 body，csharp-reload1.log 中 cleared=false。随后要求两种语言都必须解析到本实例的具体子节点，加入 Pinned 显式覆盖对照。没有放宽为任意非空。若需要在重新打开后保持禁用，应独立保存启用状态。

四条路径均退出 0，含纹理与标签样式对照共 60 个编辑状态、24 次逐字段重载检查。12 张属性行截图跨语言逐对 RGB 相同，点击前后有变化。Kotlin 实例退出归零，属性写入失败为零。本次仅验证 Node2D 直接子节点路径。没有重跑全量 CI 或正式发行包。[发布所需权限](../stable-4.8-inspector-refs/README.md#发布条件)仍待补齐。

## 复核

在项目根目录运行。离线图像校验需要 Pillow。复跑时提供官方 .NET 应用和同源非激活编辑器路径。

```sh
i=parity/inspector-revert
e=logs/development/stable-4.8-inspector-nodes
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$i/verify_refs.py" "$e"
out=$(mktemp -d)
python3 -B "$i/build_tool.py" "$out/fixture" --nodes
GODOT_KOTLIN_LONG_QUIET=1 python3 -B "$i/run.py" --tool-fixture "$out/fixture" --engine "$ordinary" --mono "$managed" --official-mono-app "$mono_app" --logs "$out/run"
```
