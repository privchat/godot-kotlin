# Godot 4.8-stable CodeEdit 普通标识符范围替换

[可选引擎补丁](../../../patches/godot-4.8-stable/codeedit-completion-edit-range.patch)把扩展语言候选的显式单行范围送到原生 CodeEdit。Kotlin 在支持该入口的引擎上，以光标左侧为匹配前缀，以整个普通标识符为替换范围。回车和 Shift+Tab 使用同一个原子编辑，撤销会恢复原文。缺少入口时，Kotlin 保留词中安全拒绝。

范围候选只适用于一个光标且无选区。CodeEdit 在提交时校验范围边界、光标和缓冲区版本，拒绝越界、多光标、光标移动或缓冲区变化。现有 GDScript 语言服务器编辑范围和未指定范围的候选沿用已有行为。

- 官方 4.8-stable 无头确认原生范围入口缺席，并复验 Kotlin 异步候选缓存与过期拒绝。
- 可选引擎无头通过两种确认方式、撤销、越界、多光标、光标移动及过期拒绝。
- 可选引擎的真实后台窗口以两种按键将 `windowChoOld + 7` 替换为选中的候选，完整保留 `+ 7`，两次撤销均恢复原文。旧后台引擎仍安全拒绝词中补全，既有悬停复验通过。窗口均未激活，前台和系统指针采样不变。

带引号标签、未闭合字符串以及跨行编辑仍待完成。无头直接试跑在沙箱内收到系统证书读取错误，使用相同引擎与参数重验后，干净日志确认通过。首次原生编译因用数组接口访问链表失败，改用链表尾项访问后构建通过。

使用带[后台窗口补丁](../stable-4.8-native-pointer/README.md)和本页补丁的锁定源码构建，再运行：

```sh
python3 -B dev.py build-staged
python3 -B parity/macos_passive.py --engine /path/to/passive/Godot \
  --logs /tmp/codeedit-ranges --case codeedit-completion --case codeedit-hover
```

[结果和输入摘要](manifest.json) · [原始日志及窗口帧](raw-logs.zip)
