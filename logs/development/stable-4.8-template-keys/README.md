# 模板补全键盘操作

2026-12-19，基于 963faaf85，macOS 官方 Godot 4.8-stable 6b1d9928d。普通脚本标签调用插件命令后，通过编辑器视口注入按下与释放事件。仅候选列表持有焦点时由插件处理方向、确认和取消。

修复前 diagnostic.json 记录编辑器退出 1。两种字符串均显示正确候选，但下键未选中第二项，回车未替换。修复后 after.json 记录四组退出 0，磁盘原文保留。对应 log 摘录列出选中与替换结果。未运行原生窗口、GPU 或全量 CI。

```sh
python3 -B parity/editor_source_root_completion.py --case script-keys --case script-template --case helper-self --case stock --log-dir binding/build/template-keys/after
```
