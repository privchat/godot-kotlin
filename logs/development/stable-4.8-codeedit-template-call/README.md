# Godot 4.8-stable 模板内成员调用与运算

复用[原生范围补丁](../stable-4.8-codeedit-completion-range/README.md)和[字符串过滤补丁](../stable-4.8-codeedit-string-template/README.md)。对花括号里的真实 Kotlin 代码识别成员候选。用源码声明生成有界候选集，每个候选都需要通过保留接收者、实参和运算符的完整编译，并由编译器返回对应的实际调用或属性。

| 窗口用例 | 结果 |
|---|---|
| 带命名参数的成员重载 | 保留实参及后续表达式，回车确认后可撤销 |
| 紧邻 Elvis 表达式的空安全调用 | 保留安全调用运算符和分支，Shift+Tab 确认后可撤销 |
| 原始字符串中参与算术的属性读取 | 只替换属性名，保留算式和括号 |
| 错型实参、歧义重载、嵌套引号内的类似文本 | 不出现候选，草稿和磁盘文件保持原样 |

仅二进制来源的成员以及未核验表达式和跨行编辑仍在 TODO。原有多美元模板补全、普通标识符补全与官方无头补全交付同轮回归。

```sh
python3 -B parity/macos_passive.py --engine /path/to/passive/Godot --logs /tmp/template-call \
  --case codeedit-template-call --case codeedit-rich-string --case codeedit-completion
python3 -B parity/editor_completion_delivery.py --mode receiver --phase warm-cache --log-dir /tmp/template-call-delivery
```

[结果与输入摘要](manifest.json) · [原始日志和窗口帧](raw-logs.zip)
