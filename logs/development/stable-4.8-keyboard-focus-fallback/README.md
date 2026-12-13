# Godot 4.8-stable 菜单键盘焦点回退

动态菜单移除按钮后，显式焦点路径可能仍指向旧按钮。锁定的 4.8-stable 普通版和 .NET 版遇到失效路径时，Tab、Shift+Tab 和方向键会把焦点留在原处并打印错误。用非 Control 节点替换同路径按钮也会卡住。签名的官方普通版和 .NET 版在无头最小场景都复现了目标被删除后的行为。

[可选补丁](../../../patches/godot-4.8-stable/control-stale-focus-paths.patch)让三个导航入口在路径解析失败或目标类型不符时，回到已有的自动焦点搜索。有效的显式路径仍优先，方向键仍可沿隐藏控件上配置的路径继续寻找焦点。原路径可在目标同名重建后重新生效。

| 工作流 | 双语窗口验收 |
|---|---|
| 默认导航和有效路径 | Tab、Shift+Tab、方向键都到达预期按钮，显式路径可以跳过相邻项。 |
| 隐藏目标 | 正反向 Tab 选择其他可用按钮，方向键仍沿已配置的链继续。 |
| 删除目标或换成非 Control 节点 | 按菜单中按钮的顺序或布局找到可用焦点。 |
| 同路径重建与销毁 | 显式目标恢复，每次实际切换只收到一次焦点进入信号，释放菜单后清除焦点。 |

Apple M3 Max 的 Metal Mobile 和 Forward+ 各运行 Kotlin 与 C# 的修复前后对照，共 8 个窗口。旧引擎每次准确复现六条失效路径错误，补丁后相关错误归零。对应双语截图摘要一致。按键通过进程内输入事件触发真实 GUI 导航，观察器核对测试窗口未激活，前台应用和实体指针未变化。

[窗口、诊断与帧摘要](result.json) · [原始构建与运行证据](raw-logs.zip)

## 复跑

用 `python3 -B dev.py build-staged` 编译本轮 Kotlin 夹具。沿用此前的 [4.8-stable 被动窗口构建](../stable-4.8-viewport-render-target/README.md#复跑)，前后引擎使用同一组补丁，修复版额外应用上述 Control 补丁。归档带有普通版和 .NET 版的构建记录。

```sh
python3 -B parity/keyboard-focus-fallback/run.py \
  --before /path/to/baseline --before-mono /path/to/baseline-mono \
  --after /path/to/patched --after-mono /path/to/patched-mono \
  --official-mono-app /path/to/Godot_mono.app --logs /tmp/keyboard-focus
```

## 发布条件

仍缺有效 Developer ID 签名、公证配置 `godot-kotlin` 和私有仓库 Actions 读取认证。预检原始输出随归档保存。 [上一轮官方双档导出证据](../stable-4.8-viewport-render-target/exports.json)
