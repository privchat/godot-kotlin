# Godot 4.8-stable 简单字符串模板补全

在已验收的[原生候选范围](../stable-4.8-codeedit-completion-range/README.md)上，[字符串过滤补丁](../../../patches/godot-4.8-stable/codeedit-completion-string-ranges.patch)让同一显式范围的候选以范围内的前缀匹配。此前 CodeEdit 把整段字符串前缀用于过滤，并给插入文本加引号，导致这种候选不可用。

Kotlin 只在普通字符串的简单美元模板里启用该入口。编译探针必要时临时补一个结束引号，以便编译器证明指向的名字。实际编辑只更换标识符，保留美元符号、原引号状态和后续的字面文本。

| 试验 | 结果 |
|---|---|
| 未闭合字符串里的回车和 Shift+Tab | 只替换模板词，保留后续文本，两次撤销均恢复原文 |
| 闭合字符串 | 同一范围机制补全，保留闭合引号 |
| 字面文本及转义美元 | 不显示 Kotlin 候选，草稿与磁盘源码保持原值 |
| 原生对照 | 改动前两种字符串范围确认均缺少候选，改动后均通过 |
| 回归 | 普通标识符、带反引号的具名参数、官方无头补全交付缓存均通过 |

观察器未发现测试窗口激活。窗口试验只向 Godot 输入队列发键盘事件。前台与指针的系统采样曾出现变化，原样保留在日志中。复杂模板、原始字符串和跨行编辑方式仍待验收。初次窗口夹具的未声明变量类型导致脚本加载失败，修正类型后复验通过。首轮官方无头补全交付超时，复跑通过。驱动已补超时日志留存。

在锁定源码上依次应用候选范围补丁和字符串过滤补丁，构建带后台窗口支持的引擎并部署 Kotlin 绑定后运行：

```sh
python3 -B parity/macos_passive.py --engine /path/to/passive/Godot \
  --logs /tmp/codeedit-string --case codeedit-string --case codeedit-completion --case codeedit-quoted
```

[结果与输入摘要](manifest.json) · [原始日志与窗口帧](raw-logs.zip)
