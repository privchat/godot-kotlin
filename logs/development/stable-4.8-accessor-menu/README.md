# 4.8-stable · Inspector 右键还原与跨进程重载

2026-12-18，基线 15d7a6469。使用官方签名的 macOS Godot 和 Godot .NET 6b1d9928d，启动参数为 --headless --single-window --editor。每个临时项目只放入对应语言的两个非工具脚本和所需依赖。引擎和脚本库 SHA-256、签名结果、构建过程、编辑器与重载日志、场景文件见 runs.zip。

通过 EditorInterface 打开场景，定位 EditorProperty，向根窗口注入右键按下与释放。确认弹出的 PopupMenu 中存在可用的 Revert Value，聚焦该项并向根窗口注入回车。要求菜单关闭，核对属性值，在编辑器历史中撤销和重做，再用 EditorInterface.save_scene_as 另存。没有调用 emit_changed 模拟还原。初试直接调用菜单方法失败，直接向弹窗投键也没有触发还原。正式复跑只接受真实菜单路径。没有打开原生窗口、移动鼠标或验证实体键盘。

| 路径 | 结果 |
|---|---|
| 普通场景 | 两种语言各 11 个属性。hp 从 67 回到 10。title 在 Kotlin 占位对象显示 Knight，C# 占位对象显示空串。其余字段一致。 |
| 继承场景 | 各 11 个属性均回到父场景值，包括 hp 49、title PARENT 和 count 8589934592。 |
| 文件与运行时 | 44 次撤销均恢复原覆盖值，重做再次还原。四份另存场景均不再写入这些覆盖值。继承引用保留。四个新进程分别加载原场景和另存场景，普通场景的 title 在两种语言中都读到 KNIGHT，继承场景均读到 PARENT。Kotlin 两次运行各创建和释放 4 个实例。 |

运行时 Object.property_can_revert 与 property_get_revert 的两条既有差异仍保留。只读 doubled 仅检查运行时读取值 8，不计入可编辑字段。未覆盖工具脚本的自定义还原钩子、原生界面像素或导出包。

从仓库根目录运行。第一条复用已解包的官方 .NET 应用，第三条起为归档复核。

```sh
python3 -B parity/inspector-revert/accessors.py binding/build/accessor-menu-new
(cd logs/development/stable-4.8-accessor-menu && shasum -a 256 -c SHA256SUMS)
out=$(mktemp -d)
unzip -q logs/development/stable-4.8-accessor-menu/runs.zip -d "$out"
python3 -B parity/inspector-revert/verify_accessors.py "$out/official"
```
