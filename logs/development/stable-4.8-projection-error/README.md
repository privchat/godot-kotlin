# P0-02 · 泛型内部类型错误

2026-12-19，main 6ef3af397，官方 macOS arm64 Godot 4.8-stable。只改编辑器 K2 插件及驱动，未更改游戏运行库。

在两个未保存标签间点击 resolveRoute。候选参数分别为 Any 和 Map<String, Array<*>>。当实参为 Map<String, Array<out InputKey>>，且跨文件别名 InputKey 最终指向缺失类型或循环时，旧插件两次都跳到第 4 行。before 内 exact=true 指命中了禁止到达的声明。修正后两个反例在 22 秒内均保留调用位置。合法 Int 别名和直接星投影继续命中第 4 行。27 组均验证退出和磁盘内容。

插件迭代检查实参及展开类型的类型参数，按对象身份去重。星投影没有待解析的参数。单次调用超过 4096 个不同类型对象时拒绝导航，此保护边界未压测。此次未覆盖文件索引超预算或并发改写。

```sh
(cd binding && ./gradlew --offline editorCompletionPluginJar)
python3 -Bu parity/editor_dirty_property_navigation.py --log-dir binding/build/projection-full
python3 -B logs/development/stable-4.8-projection-error/verify.py
```
