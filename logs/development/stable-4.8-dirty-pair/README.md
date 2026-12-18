# 4.8-stable · 未保存依赖同时换签名

基线 ddf4285b6，官方 macOS 6b1d9928d 无头编辑器。执行 `python3 -Bu parity/editor_source_root_completion.py --log-dir binding/build/dirty-pair-4`。工作流和输入摘要随附。首次测试尝试加载两个未注册的临时脚本，无法打开，改用已编译的 chain_base.kt 和 chain_middle.kt 标签，仅在内存中更换内容。没有改动生产编译器或运行时。

1. 在实际 ScriptEditor 打开两个依赖和调用方，确认两个依赖均在未保存列表。调用方使用两个导入别名和命名参数 level = 7。
2. 等编译宿主生成 ceremonyReady 后暂缓交付。在两个后台 CodeEdit 中把 Int 与 String 签名交换为跨行声明。调用方文本、活动标签和光标保持原样。放行后监测 1.7 秒，不得显示旧名称。
3. 在同一位置重新请求，唯一候选为 ceremonyChanged。调用 CodeEdit.confirm_code_completion(true) 核对整份源码，再撤销并逐字比较。恢复两份依赖的首轮声明，同位置再次得到唯一候选 ceremonyReady。
4. 还原并关闭标签，比较磁盘内容。只验证已注册 Kotlin 文件的双依赖补全，不代表未注册脚本加载、真实窗口键盘操作或多文件导航已经通过。

本轮仍只有一个 console 登录，未打开图形窗口。有效签名身份 0，公证配置 godot-kotlin 查询退出 69，gh auth status 退出 1。上述条件继续阻塞相应验收。

六组共 25 项通过。双依赖 10 项、项目默认根 4 项、Gradle 根 6 项、授权外部根 2 项、未授权根 1 项、索引不完整 2 项。最后两组验证未出现候选。unregistered-failure.log 是初次夹具失败记录，未计入通过数。
