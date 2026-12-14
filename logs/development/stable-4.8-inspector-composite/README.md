# 4.8-stable · 枚举别名与复合位标志

基于 f036552fa，在独立编译的工具脚本复验三种生成类型。真实项目的部署库未修改。官方 6b1d9928d 普通版与 .NET 版无头通过 EditorProperty 和 CheckBox 信号驱动。两个[同源非激活 Metal 窗口](../stable-4.8-word-hover/inputs.json)在 Inspector 中滚动到对应控件，按窗口坐标注入复选框与还原按钮点击。两个观察器都确认未激活窗口，前台和系统指针未变。未使用实体鼠标。

| 属性 | 复验结果 |
|---|---|
| Control.LayoutDirection | 7 个名字合并成 6 个选项。ApplicationLocale 与 Locale 同为 1。加载、还原、撤销、重做依次为 1、0、1、0。 |
| Control.SizeFlags | 从 ExpandFill 取消 Fill 后只剩 Expand。撤销、重做、选中组合、清空组合、再选 Expand。七步值为 3、2、3、2、3、0、2。 |
| PropertyUsageFlags | Storage 与 NoEditor 同为 2。取消 NoEditor 时 Storage 和 Default 同步取消，Editor 保留。切换组合后，七步值为 6、4、6、4、6、0、4。 |

两种语言各两路，每路 18 个状态均逐步比对展开的选项、引擎读值和脚本字段。枚举额外检查选择索引与每项整数元数据。20 张窗口图包含 16 张点击前复选框与 4 张枚举行。离线复算在本次 macOS 默认主题及 2 倍缩放下检查蓝底和白色勾选像素，并确认枚举行发生变化。未要求双语标签大小写相同。

每路保存派生场景后，在官方游戏进程用两版父场景重开。派生根保持 0、2、4，未编辑实例从 1、3、6 跟随父场景改为 2、8、16。合计 24 次属性检查。Kotlin 各次退出时存活脚本实例及写入失败计数均为零。仅覆盖上述三类，其他类型仍须分别验证。

## 复核

composite.zip 包含原始日志、工具脚本、场景、图像及构建摘要。离线核对使用 Pillow。本次也复核了[上一批导出与双语归档](../stable-4.8-inspector-flags/README.md)，没有重新构建两档游戏包。签名、公证与远端 CI 的先决条件见[发布预检](../stable-4.8-inspector-flags/README.md#发布条件)。

```sh
i=parity/inspector-revert
e=logs/development/stable-4.8-inspector-composite
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$i/verify_composite.py" "$e"
out=$(mktemp -d)
python3 -B "$i/build_tool.py" "$out/fixture" --composite
GODOT_KOTLIN_LONG_QUIET=1 python3 -B "$i/run.py" --tool-fixture "$out/fixture" --engine "$ordinary" --mono "$managed" --official-mono-app "$mono_app" --logs "$out/run"
```
