# Godot 4.8-stable · Inspector 跨层节点引用

2026-12-14，macOS arm64，基线 74323fa98。新增验收路径，不改变部署库。官方普通版和 .NET 版 6b1d9928d 运行无头编辑及所有存盘读回，同提交的非激活 Metal 构建运行窗口。两窗口均记录未激活、前台和指针未变。

父场景有 First、Second、Third 三个分支，各有名为 Anchor 的 Node2D。派生场景的根和两个子实例共享父场景。按对象身份与相对路径同时检查，脚本字段另读回叶名，单靠 Anchor 无法判定实例。

| 检查 | C# 和 Kotlin 结果 |
|---|---|
| 四路编辑 | First/Anchor → Second/Anchor → 空 → 撤销至 Second/Anchor → 重做为空 → Unit/Third/Anchor。24 个状态一致 |
| 两窗口 | 还原按钮用窗口内输入点击，两种状态各一对 Inspector 行截图逐像素相同。无头还原与所有改绑用 EditorProperty.emit_changed，未验证节点选择弹窗 |
| 四份存盘 × 两次官方重载 | 根保持 Unit/Third/Anchor，Unit 从 First/Anchor 跟随父场景变为 Second/Anchor，Pinned 始终使用自身 Third/Anchor。共 24 次精确匹配，Kotlin 活实例及属性写失败均为零 |

首次 C# 重载脚本推断布尔类型失败，进程仍返回 0。保留 initial/csharp-reload1.log，显式标注 bool 后整组重跑。核验同时要求无错误日志、退出码及结果行。

本次复核[八步全量无头记录](../stable-4.8-main-ci/README.md)和[后续导出与 C# 对照](../stable-4.8-inspector-flags/README.md)，未重新打包。两档各 65 场景，36 对探针共 209 组，既有差异仍按矩阵跟踪。

本轮 preflight.log 显示有效签名身份 0，发布需带私钥的 Developer ID Application。公证配置 godot-kotlin 查询退出 69，需可用的 notarytool 配置。GitHub CLI 状态退出 1，私有 Actions 和远端构建物待有读取权限后核验。

```sh
i=parity/inspector-revert
e=logs/development/stable-4.8-inspector-paths
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$i/verify_paths.py" "$e"
# ordinary 与 managed 为同提交的非激活构建，mono_app 为官方 .NET 应用
out=$(mktemp -d)
python3 -B "$i/build_tool.py" "$out/fixture" --nodes
GODOT_KOTLIN_LONG_QUIET=1 python3 -B "$i/run.py" --nested --tool-fixture "$out/fixture" --engine "$ordinary" --mono "$managed" --official-mono-app "$mono_app" --logs "$out/run"
```
