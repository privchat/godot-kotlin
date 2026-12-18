# 4.8-stable · K2 混合草稿补全和跳转

2026-12-18，基线 eabf7d89c，官方 macOS 无头编辑器。Debug 绑定摘要见导航报告，构建保留已有 debug_store.kt 空白差异。未复跑 Release、原生窗口或全量 CI。

Kotlin 工具菜单打开的单文件 CodeEdit 在窗口存活时向脚本编辑器提供当前文本。发起请求与交付结果时都在主线程读取。与脚本页共用最多八份依赖和含调用方 256000 个 Kotlin 字符的上限。关闭时移除元数据。此方向是已注册脚本查询未注册依赖，未注册编辑器自身发起的语义查询不在本次范围。

- 七组 39 项通过，均验证项目源文件未变。混合组在真实编译器产出补全后交换两个函数的参数类型，旧候选未显示，新候选可确认、撤销、反向更新。
- 第二次延迟真实导航答案，确认目标为第一份内存覆盖。改变两个缓冲区后光标未跳，恢复并重新查询后光标落在未注册草稿第二行。关窗后命中仅磁盘存在的 diskRoute，元数据和控件都已释放。
- 普通与嵌套模板、依赖等长替换六组导航回归均通过。
- 另复验保存、冲突和取消丢弃，helper-7.log 的草稿备份警告符合预期。临时用户目录已清理。探针使用 CodeEdit 信号与编辑器 API，不涉及操作系统输入。

```sh
python3 -Bu dev.py build
python3 -Bu parity/editor_helper_source.py binding/build/helper-7.log
python3 -Bu parity/editor_source_root_completion.py --log-dir binding/build/helper-pair-2
python3 -Bu parity/editor_async_navigation.py --log-dir binding/build/template-multi-3 --case dependency-template-static --case dependency-template-any --case dependency-template-replace --case dependency-static --case dependency-replace --case template-lookup
```
