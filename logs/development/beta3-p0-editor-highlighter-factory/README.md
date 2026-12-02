# EditorSyntaxHighlighter 的逐标签工厂

基线 `4db09edf2416cba7c3ce8b88fe55ca175d3f51e6` 的已构建 Kotlin/Native 库无法编译引用 `EditorHighlighterFactoryResult` 和 `createTabHighlighter` 的候选作者脚本。Godot 的脚本文档容器为每个新标签调用已注册高亮器的原生 _create。普通 Kotlin RefCounted 返回在给引擎构造引用后保留原有 Kotlin 票据。新类型会在返回 Variant 取得原生引用后归还工厂的票据。它限定于工具脚本的 _create，并创建新的原生高亮器。

锁定的官方标准与 .NET beta3 无头编辑器用同一驱动打开两个真实 GDScript 标签，通过当前原生 Syntax Highlighter 菜单选择工厂结果，再核对不同 CodeEdit 上的实例 ID、工厂配置和行高亮颜色。通过 ScriptEditor.close_file 关闭首个标签，确认它的实例释放且另一个实例、工厂原型仍存活。

再打开两个文件，分别提交可实例化但原生父类不符的工具脚本及拒绝配置的实例。失败都不会出现在高亮菜单中，已创建的临时实例会释放。注销原型后，已有标签仍可使用其独立实例。新标签不再调用工厂，关闭最后标签后确认全部释放。

从已部署 Debug 的独立合入工作树运行。输出目录须尚未存在。

```sh
python3 -B parity/editor-highlighter-factory/run.py /tmp/highlighter-factory-result --mono-archive /path/to/Godot_v4.8-beta3_mono_macos.arm64.zip
```

`result.json` 包含签名、构建和部署摘要、退出码、诊断、逐字追踪及 Kotlin 引用计数。两侧通过时退出 0，`passed` 为 true。
