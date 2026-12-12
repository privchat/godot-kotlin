# Godot 4.8-stable CodeEdit 窗口键盘补全

在基于锁定源码的后台 Metal 编辑器窗口里打开 Kotlin 脚本标签。从项目内的闭合依赖解析两个接收者属性，实际窗口绘制原生 CodeEdit 候选列表。

| 输入 | 观察 |
|---|---|
| Ctrl+Space | 发出真实的补全请求，原生列表显示两个候选 |
| 下键及回车 | 选择第二个候选，提交到 Kotlin 草稿 |
| Command+Z | 撤销完整编辑 |
| Ctrl+Space 再按 Escape | 重新出候选并取消，草稿保持原值 |
| Shift+Tab | 词尾替换保留后续的 `+ 7`，整次操作可撤销 |
| 词中 Ctrl+Space | 请求确实进入 CodeEdit，安全拒绝存在标识符尾部的候选，草稿保持原值 |

运行只向窗口自身的输入队列发送键盘事件。测试应用未激活，系统前台及指针采样保持不变，临时项目磁盘上的 Kotlin 文件保持原值。

首轮词中替换试验发现 Kotlin 按现有逻辑拒绝光标位于标识符中间的请求。词尾替换试验也发现 CodeEdit 会保留上一次选中的候选，最终按实际选项核对提交内容。归档保留探索轮的失败和最终复验。正式版官方 CodeEdit 无头重跑[原生范围夹具](../beta3-p0-authored-trailing-lambda-completion/codeedit-range/probe.gd)仍显示，普通确认会保留不同的词尾，强制替换可能删除未闭合字符串里的无关后缀。候选级明确编辑范围仍是待办。

同次复跑后台 CodeEdit 悬停，以及官方无头的异步补全缓存与过期候选拒绝。

```sh
python3 -B parity/macos_passive.py --engine /path/to/passive/Godot \
  --logs /tmp/codeedit-window --case codeedit-completion --case codeedit-hover
python3 -B parity/editor_completion_delivery.py --mode receiver --phase warm-cache \
  --log-dir /tmp/codeedit-delivery
```

[结果和输入摘要](manifest.json) · [原始日志和候选列表画面](raw-logs.zip)
