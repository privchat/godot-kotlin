# Godot 4.8-stable 模板注释边界

CodeEdit 按 Kotlin 词法识别插值代码里的注释。候选编译保留原来的注释、换行、接收者和实参。确认只替换光标行的标识符。可选的 4.8-stable 引擎后台 Metal 窗口覆盖以下用例。

| 用例 | 窗口验收 |
|---|---|
| 前有嵌套块注释、后有注释的单独标识符 | 回车确认和撤销都保留注释 |
| 空安全选择器和属性之间的行注释 | Shift+Tab 替换下一行的属性词，撤销恢复草稿 |
| 空安全调用前的块注释 | 回车和撤销保留注释、实参和 Elvis 分支 |
| 光标在注释、内层字面字符串，以及含额外字面量的无效表达式 | 均无候选，草稿和磁盘源码保全 |

旧绑定已在实际窗口复现前两项无候选。新绑定完成暂存部署的产物、源码和 dSYM 校验，再复验多行和二进制扩展模板。官方 Godot 4.8-stable 同轮无头核对接收者补全的缓存与失效交付。

窗口探针将键盘事件送入 Godot 视口。注释专项的前台应用保持不变，观察器记录到系统指针位置变化和测试进程未激活。其他窗口的原始观察值见清单。

```sh
python3 -B dev.py build-staged
python3 -B parity/macos_passive.py --engine /path/to/passive/Godot --logs /tmp/template-comments \
  --case codeedit-template-comments --case codeedit-template-continuation --case codeedit-template-extension
python3 -B parity/editor_completion_delivery.py --mode receiver --phase warm-cache --log-dir /tmp/template-comments-delivery
```

## 发布条件复核

本机仍有零个有效签名身份，公证配置 `godot-kotlin` 缺失。GitHub CLI 尚无登录，无法用该 CLI 核对私有仓库 Actions。

[输入与实跑结果](manifest.json) · [原始日志、预检结果和窗口帧](raw-logs.zip)
