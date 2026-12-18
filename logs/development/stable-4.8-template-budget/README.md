# P0-01 · 同前缀顶层声明占满模板补全预算

2026-12-19，基线 8890505d7，官方 Godot 4.8-stable 6b1d9928d 无头编辑器，macOS arm64。

普通脚本标签在官方版缺少 supports_single_line_completion_edits，两次试验（带后缀和无后缀）均未给出候选。本次通过的入口是 Kotlin 插件的辅助源码 CodeEdit，它具备独立的替换范围实现。未声称普通标签或原生窗口已通过。

在闭合字符串模板内，十个同前缀的顶层函数和十个同前缀的顶层属性导致旧宿主在分析接收者前退出。新宿主在简单接收者和已知包名不相符或安全访问时，跳过无接收者的顶层声明。保留类成员、构造器属性、显式扩展与可能的包限定访问。八个候选上限及原表达式编译核验保持不变。

同一编辑器驱动与输入，old.json/old.log 对应基线宿主，退出 1，仅 extension_call 和 extension_alias 失败。helper.json/helper.log 对应修复版，退出 0，18 项通过。两项均校验唯一候选、替换光标右侧 Junk、保留 emoji 与模板尾文、撤销还原，磁盘内容不变。check.log 为独立宿主测试，另核对未导入、错误接收者、真实扩展超限拒绝及包限定函数保留。仅改变编辑器 Python 宿主，本轮未重建游戏运行库。

仓库根运行：

```sh
b=binding/build/template-dec19
mkdir -p "$b"
git show 8890505d7:binding/compiler-tools/editor-completion/host.py > "$b/host.py"
chmod +x "$b/host.py"
python3 -B parity/editor_source_root_completion.py --case helper-self --host "$b/host.py" --log-dir "$b/old"
python3 -B parity/editor_source_root_completion.py --case helper-self --log-dir "$b/helper"
python3 -B logs/development/stable-4.8-template-budget/verify.py
```
