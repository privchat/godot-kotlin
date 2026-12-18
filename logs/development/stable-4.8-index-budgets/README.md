# 4.8-stable · 索引预算与 GPU 离屏复验

2026-12-18，main 基线 ef64e97dc，Debug 绑定 d5432ab13bf15e1f。保留工作区已有 debug_store.kt 空白差异。本批增加真实 CodeEdit 边界测试，未改绑定。官方编辑器为 4.8.stable.official.6b1d9928d。

## 草稿及未保存依赖

在仓库根运行 `python3 -Bu parity/editor_source_root_completion.py --log-dir binding/build/helper-pair-budget4`，退出 0。9 组 66 项，源码与依赖磁盘原文保留。首次增加标签用例时驱动的布尔类型推断失败，编辑器 115 秒超时。显式声明 bool 并加启动前脚本解析检查后复跑通过。

新增 helper-budget 从未注册文件的 Go to Definition 按钮信号查询导入别名。以 UTF-16 计数，含非 BMP 字符。依次验证 256000、256001、256000 单元及 8、9、8 个未保存依赖。每轮合法查询均见一次宿主 lookup 及只读 Tools.kt 的 Int 声明。两次超限在 2.5 秒观察期均无 lookup、无预览。核对原文、标签关闭和范围元数据释放。日志见 editor-source-root-completion-helper-budget.log。

## 大型索引

```sh
mkdir -p binding/build/budget-stable1
python3 -Bu parity/editor_overload_jump.py --log-dir binding/build/budget-stable1 --session file-768 --session file-769 --session byte-50 --session byte-51 --session byte-8 --session small --session long-buffer --session multiline-enumerable --session multiline-unenumerable
```

退出 0，9 个会话 15 项。768 候选及 50 大文件命中 Int，769 候选截断与 51 大文件、8 个超大文件拒绝。769 文件的可枚举多行泛型仍命中第 3 行，候选不可枚举时拒绝。覆盖长缓冲区、歧义、私有、缺失和未保存重载，所有调用缓冲区不变。详见 runner.log。

## GPU

沿用[窗口探针离屏命令](../stable-4.8-window-106/README.md)，仅循环 after 和 vulkan，输出前缀改为 budget106-。两个驱动均退出 0。Metal 及 MoltenVK 修正构建各验证 Kotlin 和 C# 的 safe、separate 两种模式，每组 106 条，同后端逐行一致。另有 8 次无设备对照。官方无头版不提供渲染设备。未验原生窗口、Release 或正式分发。

在本目录运行 `python3 -B verify.py` 和 `shasum -a 256 -c SHA256SUMS`。当前只有一个控制台会话，未启用专用桌面。签名有效身份 0，公证配置 godot-kotlin 查询返回 69，gh auth status 返回 1。
