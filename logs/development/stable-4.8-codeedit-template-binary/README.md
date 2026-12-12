# Godot 4.8-stable 模板内二进制库成员补全

在可选 4.8-stable 引擎的后台 Metal 窗口验证。K2 先从实际接收者的作用域发现候选名称，然后在原位置把候选逐个代入并编译。第二遍保留接收者、命名实参、空安全运算符、后续访问和模板文本。只交付成功编译且对应位置由 FIR 解析到候选的结果。

| 用例 | 验收 |
|---|---|
| 标准库 `List.size` 与 `List.subList` | 回车和 Shift+Tab 确认，只改成员词，撤销恢复原缓冲区 |
| 只有 KLIB 的第三方类型 | 质检工程按摘要加载二进制，清单没有源码归档。空安全调用及属性读取均可补全并撤销 |
| 错型实参、私有属性、错误接收者 | 等待编译器请求完成后候选为空，草稿和磁盘文件保持原样 |
| 现有 CodeEdit 路径 | 同轮复验源码成员模板、普通候选的键盘选择、撤销和取消 |
| 官方 4.8-stable 无头 | 普通接收者补全交付通过缓存命中、旧结果拒绝及新结果恢复 |

部分二进制扩展依然缺少候选发现，例如标准库 `String.substring` 在模板内的补全。窗口范围功能沿用可选引擎补丁，官方 4.8-stable 无头回归覆盖原有接收者补全交付。

三次窗口运行中，观察器均未见测试进程激活或系统指针移动。二进制补全与普通补全运行的开始和结束时，系统前台应用不同。原始观察值保留在清单。

```sh
python3 -B parity/macos_passive.py --engine /path/to/passive/Godot --logs /tmp/template-binary \
  --case codeedit-template-binary --case codeedit-template-call --case codeedit-completion
python3 -B parity/editor_completion_delivery.py --mode receiver --phase warm-cache --log-dir /tmp/template-binary-delivery
```

[结果与输入摘要](manifest.json) · [原始日志和窗口帧](raw-logs.zip)
