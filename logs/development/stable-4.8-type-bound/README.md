# P0-02 · 类型遍历与项目索引边界

2026-12-19，main ce0608018，官方 macOS arm64 Godot 4.8-stable。正式插件 31 组无头 CodeEdit 导航通过。只扩充驱动，未改产品。

- dirty-limit 从 Int 生成 11 层二叉 Pair 树再包 List，点击定位到第 4 行 List<*> 重载。dirty-over 再包一层 List，观察 22 秒未跳转。独立计数插件仅在访问到第 4096 个及以上对象时追加计数。两次合计的记录为 4096、4096、4097，均非错误类型，两次导航结果分别与正式插件一致。
- dirty-wide 在同包增加 800 个独立 Kotlin 文件，跨文件重命名导入的类型别名仍选择 Int。dirty-wide-cycle 使用同等项目规模，循环别名不跳转。两者均保留编辑缓冲区及磁盘内容。此处超出的是项目索引预算，未要求把所有文件都送入编译器。
- 仍需验证并发写入。CompilerCompletion.kt 在重放 symbol_lookup 前检查目标，4.8-stable 的 editor/script/script_text_editor.cpp 在第 1209 行调用 lookup_code，约第 1296 行才加载目标并发出 request_open_script_at_line。两个步骤之间缺少原子版本校验。需在此处修改目标并验证不会打开旧坐标。

从仓库根目录复验，计数脚本依赖本地 Gradle 缓存和 JDK 17，临时 JAR 存在 binding/build/nav-instrument。

```sh
python3 -Bu parity/editor_dirty_property_navigation.py --log-dir binding/build/nav-bound-full
python3 -Bu logs/development/stable-4.8-type-bound/probe.py
python3 -B logs/development/stable-4.8-type-bound/verify.py
```
