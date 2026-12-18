# P0-02 · 双标签泛型继承重载导航

2026-12-19，基线 700c6c1fb，macOS arm64 官方 Godot 4.8-stable 无头编辑器。只扩展验收驱动，沿用现有绑定。19 次独立会话包括原有同文件和跨文件属性导航 12 组，新增 7 组真实 CodeEdit symbol_lookup。

两份未保存文本中，Leaf 通过 Left 和 Right 同时继承 Root<Int>。在声明标签核对实际光标行及声明文本。未收窄 Any 选择第 3 行，安全调用传入整数、提前返回后收窄为 Int、局部函数同名形参遮蔽外层 Any 均选择第 4 行泛型声明。互不兼容的可空类型同时接受 null、仅有私有声明、缺少必要参数均在 22 秒观察期内留在调用标签原位置。核对两个缓冲区、关闭结果和磁盘摘要。未覆盖最终校验到打开文件之间的并发写入。

```sh
python3 -Bu parity/editor_dirty_property_navigation.py --log-dir binding/build/nav-proof-full
python3 -B logs/development/stable-4.8-diamond/verify.py
```
