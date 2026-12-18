# 4.8-stable 草稿窗口替换范围

2026-12-18，基线 a95155f59，macOS 官方无头编辑器。保留已有 debug_store.kt 空白差异。以下命令均退出 0，日志与 JSON 在本目录。

1. `python3 -Bu dev.py build` 部署 Debug d5432ab13bf15e1f。
2. `python3 -Bu parity/editor_source_root_completion.py --log-dir binding/build/helper-pair-range2` 八组 55 项。helper-self 在 CodeEdit 调用确认并验证全文，含非 BMP 字符后的函数名、简单模板、花括号模板和带空格的反引号命名参数。四例均去掉光标右侧 Junk、保留周边文本并一次撤销。移动光标后确认未修改文本。每组检查磁盘原文。
3. `python3 -Bu parity/editor_async_navigation.py --log-dir binding/build/template-multi-5 --case dependency-template-static --case dependency-template-any --case dependency-template-replace --case switch-tab --case close-tab --case disable-editor --case shutdown` 七组通过。
4. `python3 -Bu parity/editor_helper_source.py binding/build/helper-9.log` 保存与冲突检查通过，警告来自预期冲突。该插件专项在新绑定构建期间运行。

范围仅为插件草稿窗口，未修改官方 CodeEdit 或普通脚本页的替换能力。无实体键盘、窗口、GPU、Release 或全量 CI 结论。P0-01 索引预算拒绝仍待验。
