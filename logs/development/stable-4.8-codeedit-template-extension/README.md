# Godot 4.8-stable 模板内二进制扩展补全

K2 已能发现 `String.substring` 及同前缀的其他四个名称。旧模板路径复用了裸表达式的四名称上限，导致五个名称全部被拒。模板独立采用八名称上限，保留编译截止时间，并逐项在原接收者、命名实参和后续表达式中编译验证。超限时整组拒绝。

| 用例 | 结果 |
|---|---|
| 默认导入的 `String.substring` | 按命名实参 `startIndex` 选出唯一候选。保留后续访问和运算，回车确认，可撤销 |
| KLIB 扩展函数别名 | 空安全调用通过 Shift+Tab 确认和撤销，保留别名、原实参与 Elvis 分支 |
| 通配导入的 KLIB 扩展属性 | 无源码附件，按原属性表达式确认，可撤销 |
| 实参错型、扩展未导入、前缀超预算 | 编译请求结束后均无候选，缓冲区和磁盘源码保全 |
| 既有工作流 | 同轮复验 CodeEdit 二进制普通成员和源码成员模板，官方版无头复验接收者补全交付 |

窗口观察器在三次运行中均未见测试进程激活或系统指针移动。扩展补全运行的开始和结束时，系统前台应用不同。

```sh
python3 -B parity/macos_passive.py --engine /path/to/passive/Godot --logs /tmp/template-extension \
  --case codeedit-template-extension --case codeedit-template-binary --case codeedit-template-call
python3 -B parity/editor_completion_delivery.py --mode receiver --phase warm-cache --log-dir /tmp/template-extension-delivery
```

[输入与实跑结果](manifest.json) · [原始编译跟踪、日志和窗口帧](raw-logs.zip)
