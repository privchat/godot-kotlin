# 4.8-stable · 嵌套模板的跨文件导航

2026-12-18，基线 2539ab546。官方 4.8.stable.official.6b1d9928d 无头编辑器，Debug 绑定 71a4a700f58c8418。本次扩展探针，未修改生产库。六个独立项目均退出 0。

从已注册脚本的未保存 CodeEdit 缓冲区发出 symbol_lookup。双美元原始字符串含非 BMP 字符，同一行同时出现单美元字面量及双美元插值，后者嵌套普通字符串插值。两个导入别名分别指向重载和生成命名实参的函数。单美元部分 700 ms 内未启动编译器。双美元部分按下表检查。

| 实参函数 | 源码校验 | 只读预览 |
|---|---|---|
| 返回 Int | 两次接受 | Target.kt 第 2 行 Int |
| 返回 Any | 两次接受 | Target.kt 第 3 行 Any |
| 真实答案生成后另一个文件将 Int 等长替换成 Any | 首次即拒绝 | 未打开 |

另复跑普通跨文件稳定与变更、普通模板。检查调用方缓冲区、索引文件恢复和声明行。未注册 Target.kt 通过只读预览打开，不证明可编辑、可实例化或真实系统点击。未覆盖最后一次校验之后的文件变化。

```sh
python3 -Bu parity/editor_async_navigation.py --log-dir binding/build/template-multi-2 --case dependency-template-static --case dependency-template-any --case dependency-template-replace --case dependency-static --case dependency-replace --case template-lookup
```
