# P0-01 · 官方脚本标签的模板范围补全

2026-12-19，基线 38c742e46，官方 4.8-stable 6b1d9928d macOS arm64。上批普通标签没有可用的模板替换范围。本批通过 Kotlin 编辑器插件的 Complete Kotlin Template 命令请求 K2 候选，使用独立列表确认，保留普通 CodeEdit 原有补全路径。

在启用内置 Kotlin 编辑器、插件及编译器宿主的项目中打开已注册 .kt 文件。将单一光标放在模板表达式的标识符中，从项目工具菜单选择命令。插件验证脚本、路径、当前编辑器、版本、光标、文本和超时。有效候选只替换一行内指定范围，支持撤销。关闭或切换标签后丢弃请求。示例工程同步插件。

- script-template 10 项。普通脚本标签验证中文与 emoji 后的扩展调用、可空接收者上的属性别名、保留尾文、去掉 Junk、撤销、移动光标、修改文本、超时、选区拒绝、旧菜单事件及请求清理。
- helper-self 18 项和 stock 4 项。各驱动均检查磁盘未改、编辑器退出 0、日志无错误或退出泄漏。
- failed-deferred.log 保留功能断言通过但失焦延迟回调访问已释放菜单的三次报错。改为传递实例 ID 后复跑通过。
- 官方 Debug、Release 导出各 65 场景，校验库 UUID、PCK、实例清理和可调用对象平衡。未运行完整 CI。
- 无头驱动调用真实菜单处理函数并触发列表激活信号。尚未在独立桌面验证菜单点击、位置、键盘焦点、Esc 和实体键鼠。未改官方引擎，也不宣称原生快捷键支持范围替换。

仓库根复跑：

```sh
python3 -Bu -c 'import dev; dev.build()'
python3 -B parity/editor_source_root_completion.py --case script-template --case helper-self --case stock --log-dir binding/build/template-stock/verified
python3 -Bu -c 'import dev; dev.build(release=True); dev.export_macos(); dev.export_macos(release=True); dev.export_macos()'
python3 -B logs/development/stable-4.8-script-template/verify.py
```
