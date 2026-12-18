# P0-03 · 可空数值下标与内联复合写回

基线 26330d680。在同一个测试源码里，第二个下标表达式返回 Long? 的 null，读写参数均为 J?，J 的唯一上界是非空 Number。getter 使用 J::class 验证类型实参为 Long，两端检查下标仍为 null。未修复时 Native 编译失败，后端报告 NoSuchElementException: List is empty。

调试插件从同一个缓存下标和已解析的 setter 核对类型。只在读写声明都具有上述约束时，去掉类型实参的可空标记，保持实参表达式和值不变。已有类型和重复下标必须一致。此处不覆盖任意可空泛型、跨文件访问器、其他上界或无调试插件的构建。

```sh
d=binding/build/nullable-index
python3 -Bu parity/debugger_board_modes.py nullable-reified "$d/after"
python3 -Bu parity/debugger_board_modes.py reified-get "$d/control"
python3 -B logs/development/stable-4.8-nullable-index/verify.py
```

[编译及远程调试原始记录](logs.zip)保存修复前后的相同测试源码、非空对照、构建及调试日志。在官方 Godot 4.8.stable.official.6b1d9928d 无头核对停点行号、调用栈、局部变量、运算结果和副作用顺序。只构建专项 Debug 绑定，不替换正式工程部署库。此次没有复跑全量 CI、双档导出或窗口。

两组各 30 个用例，游戏和调试接收端均退出 0。verify.py 独立复核 480 个停点通过。
