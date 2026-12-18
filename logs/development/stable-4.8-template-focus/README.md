# 普通 Kotlin 脚本标签的异步补全焦点

2026-12-19，main 基线 773e9a313，官方 4.8-stable 6b1d9928d。普通脚本标签在候选列表出现前切换到 LineEdit、切走后同帧切回、按 Esc。旧插件三项均在六帧后仍有待处理请求，编辑器退出 1。此记录证明取消缺失，不能据此推断每次都会抢回焦点。

修复后，在视口将焦点交给其他控件时清除请求；编辑器持有焦点时 Esc 可取消等待。显示列表前断开监听，列表自身的确认和取消照旧。保留原检查并增加即时清理、焦点信号断开检查，等待一秒核实没有新列表、残留元数据、文本修改或焦点回跳。示例与测试项目使用相同插件。

复验命令（输出目录需未占用）

```sh
python3 -Bu parity/editor_source_root_completion.py --case script-keys --case script-template --case helper-self --case stock --log-dir binding/build/template-focus/after
```

使用编辑器内部视口事件，未验证跨原生窗口切换、实体键鼠与菜单点击，未重跑全量 CI 或导出。
