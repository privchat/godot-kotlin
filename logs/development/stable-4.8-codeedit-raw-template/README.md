# Godot 4.8-stable 原始字符串与花括号模板补全

复用[显式候选范围与字符串过滤补丁](../stable-4.8-codeedit-string-template/README.md)。Kotlin 识别闭合原始字符串中的简单美元模板，以及普通或原始字符串中仅含单独标识符的花括号模板。编译器核对候选，CodeEdit 在原始文本上只替换当前标识符。

后台编辑器窗口经过下列操作：

- 普通字符串中，闭合花括号里的标识符可补全，括号外字面文本及原有引号状态保留。
- 多行原始字符串中，直接美元模板和花括号模板均可补全。结束分隔符、其他行和美元符号保留。
- 所有已验确认均可一次撤销。字面文本、转义美元、未闭合原始字符串和带运算符的未支持花括号表达式拒绝，草稿及磁盘保持原值。

同批回归普通标识符、带反引号的具名参数及官方无头补全交付。候选编辑仍位于同一行。涉及多美元前缀、跨行替换或更复杂模板表达式的入口继续留在 TODO。

```sh
python3 -B dev.py build-staged
python3 -B parity/macos_passive.py --engine /path/to/passive/Godot \
  --logs /tmp/raw-template --case codeedit-string --case codeedit-completion --case codeedit-quoted
```

[结果与输入摘要](manifest.json) · [原始日志与窗口帧](raw-logs.zip)
