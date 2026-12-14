# 4.8-stable · Inspector 可空资源引用

2026-12-14 在 main 的 39983d05e 上增加专项驱动。独立编译 Kotlin/Native 工具脚本，未改游戏绑定、已部署库或导出模板。普通版与 .NET 版使用 6b1d9928d，官方应用均通过 codesign 完整性检查。窗口使用[同源非激活构建](../stable-4.8-word-hover/inputs.json)。

父场景提供一张 32×16 的 PlaceholderTexture2D 和字号 21 的 LabelSettings。Kotlin 与 C# 工具脚本都允许还原这两项，不提供还原值。派生根节点与 Unit 引用同一父场景。官方无头编辑器通过 EditorProperty 写空，后台 Metal 窗口直接点击原生还原按钮，均核对初始对象、清空、撤销恢复原对象、重做和清理历史。查询返回 NIL。两个脚本分别读取纹理尺寸和字号，不依赖界面文案。

四条路径退出 0，40 个编辑状态一致。8 张属性行截图跨语言逐对 RGB 相同，同一字段清空前后图像不同。保存后根节点显式记录两个 null，Unit 没有这两项覆盖。每条路径在官方游戏进程读回两次，父资源改成 48×16 和字号 27 后，Unit 跟随更新，根节点仍为空。共 16 次属性核对。Kotlin 日志显示实例归零且无属性写入失败。本项未覆盖 Node 引用、枚举、位标志或实体鼠标。

首次驱动解析失败，进程退出 0 但无检查记录，判失败。为 GDScript 比较结果指定 bool 类型后复跑。一次 Kotlin 窗口观察到前台及指针状态变化，窗口未激活，该次剔除。复跑两种语言均未激活窗口，前台及指针保持不变。refs.zip 中保留 parse-error、desktop-change 日志、构建摘要、实际脚本、场景、图片及最终进程记录。

[八步完整 CI](../stable-4.8-main-ci/README.md)与[之后的导出和官方对照](../stable-4.8-inspector-math/README.md)本轮均复核归档，未重跑全量。当前 Debug 与 Release 库 SHA-256 分别为
`e4ce88726a426271d5ed34c37bd137a05ba613f36388567dc5a3fba4c96e97cc` 和
`78da9f59e6c8aa550894658612635025e47169af4f7961f938175a381c64b12b`，与后者部署记录一致。

## 复核

在仓库根目录执行，离线图像核对需 Pillow。复跑时 mono_app 为官方 .NET 应用，ordinary 与 managed 为后台构建的可执行文件。

```sh
i=parity/inspector-revert
e=logs/development/stable-4.8-inspector-refs
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$i/verify_refs.py" "$e"
out=$(mktemp -d)
python3 -B "$i/build_tool.py" "$out/fixture" --refs
GODOT_KOTLIN_LONG_QUIET=1 python3 -B "$i/run.py" --tool-fixture "$out/fixture" --engine "$ordinary" --mono "$managed" --official-mono-app "$mono_app" --logs "$out/run"
```

## 发布条件

[只读预检](preflight.log)发现 0 个有效签名身份。需要带私钥的 Developer ID Application 身份。notarytool 使用 godot-kotlin 配置查询历史退出 69，需有效公证配置。gh auth status 退出 1，尚无法通过 GitHub CLI 核对私有 Actions 的 Apple Silicon 作业和产物。SSH 推送与上述权限分别验证。
