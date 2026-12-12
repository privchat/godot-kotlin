# Godot 4.8-stable 多行模板补全

模板词定位原先只越过空格和制表符。换行会让 CodeEdit 无法把已在插值表达式内的词送给编译器。现在定位可越过表达式内的空白，原始表达式仍由 Kotlin/Native 编译验证。回车和 Shift+Tab 使用同一条单行词替换范围，保留周围换行、缩进、实参和运算符。

窗口使用带 [CodeEdit 范围补丁](../stable-4.8-codeedit-completion-range/README.md)的 4.8-stable 引擎。

| 用例 | 窗口结果 |
|---|---|
| 原始字符串中换行的花括号标识符 | 回车只替换词，撤销恢复整份缓冲区 |
| 普通字符串中点号换行后的属性 | Shift+Tab 只替换词，属性所在行和表达式的其他行保持原样 |
| 原始字符串中分行的空安全选择器与实参 | 回车确认并撤销，保留空安全运算符、多行实参、尾逗号和 Elvis 分支 |
| 普通文本、未闭合插值和无效表达式 | 均无候选，缓冲区和磁盘源码保全 |

旧 Debug 绑定已在实际窗口复现前两项无候选。新绑定通过暂存部署的产物、源码和 dSYM 校验后复跑。现有源码模板与二进制扩展模板同步复验，官方引擎无头复验接收者补全交付。

本轮验收的是多行表达式里对单个词的补全。单次替换跨越多行仍待验。

多行用例的运行期间，观察器记录前台应用和系统指针未变。三个窗口探针均未见测试进程激活。原有成员调用回归的起止前台应用不同，原始观察值保留在清单。

```sh
python3 -B dev.py build-staged
python3 -B parity/macos_passive.py --engine /path/to/passive/Godot --logs /tmp/template-continuation \
  --case codeedit-template-continuation --case codeedit-template-call --case codeedit-template-extension
python3 -B parity/editor_completion_delivery.py --mode receiver --phase warm-cache --log-dir /tmp/template-continuation-delivery
```

[输入与实跑结果](manifest.json) · [构建日志、复现和窗口帧](raw-logs.zip)
