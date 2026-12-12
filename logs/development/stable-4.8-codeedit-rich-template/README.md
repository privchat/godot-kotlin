# Godot 4.8-stable 多美元模板与成员读取补全

复用已验收的[原生范围和字符串过滤补丁](../stable-4.8-codeedit-string-template/README.md)。识别多美元字符串的插值阈值，并完整保留字面美元、括号、引号及其他文本。代码补全只替换光标所在行的标识符。

花括号支持由普通标识符组成的点号和安全访问链，末端候选来自可索引源码的属性声明。每个候选都在原始接收者及模板上下文中编译，只有完成的属性读取才可交付。候选集合或来源无法核验时保持拒绝。

| 后台窗口用例 | 实测 |
|---|---|
| 普通多美元字符串 | 满足阈值才显示候选，额外的美元前缀保存 |
| 多行原始多美元字符串 | 保留其他行，花括号和填充文字均保持不变 |
| 普通属性访问和可空安全访问 | 候选通过编译证明，确认只改属性名，两种确认均可撤销 |
| 美元不足和接收者类型错误 | 不显示候选，草稿和磁盘内容保持原值 |

普通字符串模板、带反引号的参数、普通标识符和官方无头补全交付同轮回归。方法调用、运算等更复杂模板表达式、仅二进制候选与跨行替换继续待验。

```sh
python3 -B dev.py build-staged
python3 -B parity/macos_passive.py --engine /path/to/passive/Godot --logs /tmp/rich-template \
  --case codeedit-rich-string --case codeedit-string --case codeedit-quoted --case codeedit-completion
python3 -B parity/editor_completion_delivery.py --mode receiver --phase warm-cache --log-dir /tmp/rich-delivery
```

[结果与输入摘要](manifest.json) · [原始日志与窗口帧](raw-logs.zip)
