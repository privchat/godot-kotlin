# Godot 4.8-stable · Inspector 选择性复制与外部渐变

2026-12-14，基线 81a460929。使用上轮已修复的 Kotlin/Native 工具库。官方普通版和 .NET 版 6b1d9928d 无头检查属性与存盘结果，同提交非激活编辑器负责原生菜单、弹窗和 Metal 渲染。最终四次窗口运行的前台与系统指针均未变化，进程均未激活。输入只发送到对应窗口。

## 同一个外部渐变的两份纹理

在 Inspector 的 Make Unique (Recursive) 中保留 GradientTexture2D 的勾选，点击取消 Gradient 的勾选。先点取消，确认对象和撤销历史未变。再次打开并完成同样选择，点确认。纹理成为独立对象，外部 ramp.tres 仍共享。修改副本宽度不会修改另一实例，修改渐变会同时更新两份纹理。无头路径直接提交浅复制属性，未计入窗口操作。

| 检查 | Kotlin 和 C# 的结果 |
|---|---|
| 原生递归弹窗 | 两种语言各两次。截图可见根勾选，渐变未勾选。两对 PNG 逐字节相同 |
| 渲染、撤销与重做 | 修改首色后两侧均为红色。恢复黑色再撤销复制，两侧黑色，重新指向同一纹理。重做恢复 64×16 副本 |
| CACHE_MODE_IGNORE | 从磁盘重新读场景和内置纹理，外部依赖复用。改动首色，两侧均为绿色 |
| CACHE_MODE_IGNORE_DEEP | 依赖也绕过缓存。本例的两条加载路径得到独立渐变，改动后左绿右黑。初次按共享断言失败的日志保存在 selective.zip 的 initial 目录 |
| 独立官方进程读回 | 存盘指向外部 ramp.tres。两版父场景宽度 32、48，渐变首色黑、绿。副本宽度保持 64，与另一实例共享每一版的外部渐变 |

[选择性复制](selective.zip) 覆盖 36 个状态、8 帧 Metal 画面、4 张弹窗截图和 8 次独立读回。[全选对照复跑](control.zip) 使用内置渐变，覆盖 44 个状态、4 帧 Metal 画面、4 张弹窗截图和 8 次独立读回。每帧均逐行检查两份纹理的首尾像素并对比双语整图。所有 Kotlin 结果的属性写入失败、退出时的脚本实例和持有对象计数为零。

仅变更验收驱动，未改动产品绑定。离线复核[上一批双档导出和官方 C# 对照](../stable-4.8-inspector-unique/README.md)，本轮未重新打包。正式签名需要带私钥的 Developer ID Application，公证配置和私有 Actions 读取权限仍待补齐，见[同日预检](../stable-4.8-inspector-unique/preflight.log)。

## 复验

```sh
i=parity/inspector-revert
e=logs/development/stable-4.8-inspector-selective
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$i/verify_selective.py" "$e"
# ordinary、managed 为同提交的非激活编辑器，mono_app 为官方 .NET 应用。
out=$(mktemp -d)
python3 -B "$i/build_tool.py" "$out/fixture" --nodes
export GODOT_KOTLIN_LONG_QUIET=1
python3 -B "$i/run.py" --unique --selective --tool-fixture "$out/fixture" --engine "$ordinary" --mono "$managed" --official-mono-app "$mono_app" --logs "$out/selective"
python3 -B "$i/run.py" --unique --tool-fixture "$out/fixture" --engine "$ordinary" --mono "$managed" --official-mono-app "$mono_app" --logs "$out/control"
```
