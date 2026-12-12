# Godot 4.8-stable CodeEdit 带反引号的具名参数

使用已验收的[可选范围入口](../stable-4.8-codeedit-completion-range/README.md)。Kotlin 将光标所在单词的尾部从编译探针移除，编译器仍核对完整候选参数、其余参数及类型。CodeEdit 仅替换已经证明的单词。反引号、标签中的前后单词和整个调用的其他部分保持原值。

- 函数调用的回车和 Shift+Tab 都把 `search keOLD tail` 改为 `search keys tail`。同一行之前有一个 Unicode 补充平面字符，用于检验列坐标转换。
- 注解参数走相同的单词范围，回车确认通过。三次编辑均可一次撤销。
- 把另一个参数改成错误类型后无候选，草稿和磁盘内容保持原值。
- 缺少范围入口的旧后台引擎仍拒绝无法安全合并的词尾。官方 4.8-stable 无头的既有带反引号参数名用例与后台普通标识符回归均通过。

窗口通过各自的输入队列验收。测试应用未激活，前台和系统指针的采样保持一致。未闭合字符串和跨行编辑仍待验收。

```sh
python3 -B parity/macos_passive.py --engine /path/to/passive/Godot \
  --logs /tmp/codeedit-quoted --case codeedit-quoted --case codeedit-completion
python3 -B parity/editor_tooling.py --compiler --only kquotedlabelmiddle
```

## 发布条件复核

本轮只读复核得到零个可用代码签名身份，钥匙串缺少 `godot-kotlin` 公证配置，GitHub CLI 未登录。Developer ID 签名、公证、私有 Actions 结果和远端产物追溯仍待对应身份与读取认证。

[结果与输入摘要](manifest.json) · [原始日志与窗口帧](raw-logs.zip)
