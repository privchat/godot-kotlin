# 泛型内联下标写回

2026-12-19，基线 c5ba5e8ec，官方 Godot 4.8-stable 6b1d9928d，macOS arm64 无头。保留工作区已有 debug_store.kt 空白差异。

原版 minus_long 在进入写回时显示 observed=200。下标依次加 1、10、100，读回调加 2，右值加 1，因此此时应为 314，写回调结束为 316。第一次修改只检查显式类型实参，仍失败。ir.txt 显示 K2 合成的 get 两个类型实参为空。现在按方法类型参数身份匹配缓存下标，要求每次使用同一标量类型，保留读写双方临时变量身份和顺序检查。不会重复求值。

普通内联、泛型内联、混合 Int 和 Long 且写入方法反转类型参数顺序的 reified set 各 30 组，合计 720 个远程停点。检查五种运算、六种数值、调用栈、停点值与最终轨迹。官方 Debug 和 Release 各 65 个场景通过。未复跑完整 CI 或 C# IDE。

logs.zip 包含旧版 before、首次失败 fixed、三个最终运行及无插件样例。解压后使用 Kotlin/Native 2.4.21 的 kotlinc-native 单独编译 Getter.kt 和 Standalone.kt 均退出 2，后端出现 List is empty。Setter.kt 编译和运行均退出 0。含 reified get 的该复合下标样例仍待解决。

仓库根复跑命令如下。

```sh
for mode in inline generic-inline reified-set; do
  python3 -Bu parity/debugger_board_modes.py "$mode" "$(mktemp -d)" || exit 1
done
python3 -Bu -c 'import dev; dev.build(); dev.build(release=True); dev.export_macos(); dev.export_macos(release=True); dev.export_macos()'
python3 -B logs/development/stable-4.8-generic-index/verify.py
```
