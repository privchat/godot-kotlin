# 在 Inspector 拖放 Texture2D

2026-12-14，main 起点 9bfb42241，macOS arm64，Godot 4.8-stable 6b1d9928d。本轮增加测试，使用[空引用修复](../stable-4.8-inspector-unique/README.md)后编译的 Kotlin 工具脚本与同属性的 C# 工具脚本。测试不改动开发项目的部署库。

## 验收路径

- 后台非激活编辑器使用 Metal Mobile。在继承场景的原生 EditorResourcePicker 上用 force_drag 提供拖动数据，向 Godot 窗口注入移动和松开事件。验证原生拾取、松开、写入和拖动结束。未操作系统鼠标，未覆盖从 Finder 拖入或从 FileSystem 按下起拖。
- 拒绝 LabelSettings、来源为自身的资源和多文件列表。每次拒绝均无 resource_changed 信号，属性、相邻实例及历史不变。有效纹理触发一次信号并产生一条历史。撤销回到 32×16，重做恢复 64×16。
- 初版要求赋值后保持传入对象身份，官方双语无头均失败。4.8 的 editor/inspector/editor_inspector.cpp 在内置资源来源和场景路径不同时复制外层。本例传入无路径副本，赋值后将来源宽度改为 96，场景副本宽度仍为 64，二者共享新渐变。另一实例保留旧渐变。两次编辑器写入路径均检查了此边界。
- 官方无头普通版和 .NET 版只通过 EditorProperty 写入、撤销、重做及保存，不把无头跳过的拖放计为真实交互。每次存盘后另起官方进程加载两版父场景。独立覆盖保持 64 像素、红色，另一个实例随父场景由 32 变为 48 像素、黑色。
- [窗口和无头原始记录](drop.zip)包含初次身份假设失败的日志、丢弃的桌面变化记录、完整工具构建日志、场景和 GPU 图。仅接受未激活且前台与指针均未变化的窗口。逐行核对两块纹理首尾颜色，双语整图一致，检查退出时实例和持有对象归零。

## 复验

在仓库根目录运行。变量 ordinary 与 managed 指向同提交非激活编辑器，mono_app 指向官方 .NET 应用。

```sh
set -e
i=parity/inspector-revert
e=logs/development/stable-4.8-inspector-drop
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$i/verify_drop.py" "$e"
out=$(mktemp -d)
python3 -B "$i/build_tool.py" "$out/fixture" --nodes
export GODOT_KOTLIN_LONG_QUIET=1
python3 -Bu "$i/run.py" --unique --resource-drop --tool-fixture "$out/fixture" --engine "$ordinary" --mono "$managed" --official-mono-app "$mono_app" --logs "$out/drop"
```

[发布预检](preflight.log)显示有效签名身份为零，公证配置 godot-kotlin 查询退出 69，GitHub CLI 认证退出 1。仍需 Developer ID Application 和对应私钥、有效公证配置、私有仓库 Actions 读取授权。编辑器专项未重新打包或执行全套 CI。
