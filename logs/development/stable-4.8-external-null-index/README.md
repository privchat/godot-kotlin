# P0-03 跨文件内联访问器的可空字符串下标

基线 56228d3f0。break_store.kt 中的复合下标写回调用 board.kt 的内联 get、set，再由内联 forward 调用原文件的副作用回调。String? 下标返回 null，两个访问器都声明 J? 和唯一非空上界 J : CharSequence。修复前 Kotlin/Native 报 NoSuchElementException: List is empty。修复前后两份输入逐字节一致。插件只对已核对缓存符号和 setter 实参的字符串下标采用此上界，Number 对照保留。

```sh
d=binding/build/ext-null-index
python3 -Bu parity/debugger_board_modes.py external-null-text "$d/text"
python3 -Bu parity/debugger_board_modes.py external-null-number "$d/number"
python3 -B logs/development/stable-4.8-external-null-index/verify.py
```

[源码、失败和成功构建及远程调试日志](logs.zip)。官方 4.8.stable.official.6b1d9928d 无头，两个模式各 30 组，游戏和接收端全部退出 0。480 个停点的源码位置、栈、局部变量、运算结果和副作用顺序一致。离开运算符后停在原文件回调，mark 为 s，observed 为 314，返回时为 316。只验收这些特定的跨文件写回和回调，不覆盖内联辅助函数中任意行设断、多重泛型上界或无插件构建。本次为专项 Debug，未跑双档导出和完整 CI。
