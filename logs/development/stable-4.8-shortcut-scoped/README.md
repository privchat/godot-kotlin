# 4.8-stable 面板作用域快捷键

在 85148e70b 的九条全局回放用例基础上，将处理器移到按钮之后，令其在逆序分发中先执行。按钮绑定有焦点的作用域，独立作用域和按钮父级分开测试。每次注入 F2 按下与释放，等待帧末，确认已排队删除的对象释放，再恢复或重建控件并复按。

官方普通版与 Mono、上一版可选补丁（prior）均在禁用快捷键、按钮延迟删除、父级延迟删除和独立作用域延迟删除时触发一次。新补丁四例均零触发，正常对照一次，全部恢复后一次。原九项的预期不变。每组 Kotlin 与 C# 各跑 safe 和 separate，共 12 次退出 0。仅覆盖无头 Viewport 输入。

按[全局测试](../stable-4.8-shortcut-rapid/README.md)的 rapid.py 命令运行，prior 使用 85148e70b 补丁。仓库根执行 `python3 -B parity/shortcut-context/verify_rapid.py logs/development/stable-4.8-shortcut-scoped --prior`。在本目录运行 `shasum -a 256 -c SHA256SUMS`。同时用 metal_profile.py 组合检查所有可选参数，未运行可见窗口。
