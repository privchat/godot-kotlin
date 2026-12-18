# 4.8-stable · 从未注册项目文件发起 K2 查询

基线 a5ce5e1b5，官方 macOS 无头编辑器，Debug 绑定 699c724c101e1d06。已有 debug_store.kt 空白差异保留。没有运行原生窗口、Release 或全量 CI。

- 八组 50 项。helper-self 通过 CodeEdit 请求候选，确认写入 helperName 并撤销。通过 Go to Definition 按钮信号跳到当前草稿第二行，跨文件时按命名实参精确预览 Tools.kt 的 Int 重载，未改变后台标签。退出时 5 个连接全部断开。混合草稿和根目录授权回归通过。
- 初次使用上项测试遗留的未解析调用作后台草稿，K2 无法证明两个补全候选，见 incomplete-caller.log。改用有效的未保存依赖验证正常补全。没有跳过后台草稿校验。
- 七组异步导航通过，包含嵌套模板、等长替换、切换和关闭标签、停用内置编辑器与退出。另验文件保存和冲突草稿保护，helper-8.log 中备份警告为预期。
- 只提交可按普通前缀插入的 K2 候选，不支持要求专用替换范围的选项。跨文件显示只读源码预览；未验证系统按键、鼠标点击或独立窗口取焦。

```sh
python3 -Bu dev.py build
python3 -Bu parity/editor_helper_source.py binding/build/helper-8.log
python3 -Bu parity/editor_source_root_completion.py --log-dir binding/build/helper-pair-self4
python3 -Bu parity/editor_async_navigation.py --log-dir binding/build/template-multi-4 --case dependency-template-static --case dependency-template-any --case dependency-template-replace --case switch-tab --case close-tab --case disable-editor --case shutdown
```
