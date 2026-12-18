# P0-01 · 模板内显式选区替换

2026-12-19，main 基线 525b16bb0，macOS arm64，官方 4.8-stable 6b1d9928d。仅在普通 Kotlin 标签显式选择跨行尾部并请求替换时启用。测试选区从 player 之后到末尾右括号。

```kotlin
fun inspect(actor: Actor) = """🧪 ${actor.playerOld(1)
    ?.obsolete(
        nested(items[0], ")/"), 2)} keep"""
```

编辑器检查括号、下标、引号、行注释和嵌套块注释，原生宿主核对选区原文及长度，移除选区后交给 K2 求候选。确认得到 playerName，保留模板外文本，撤销恢复原文。另测注释链、错配括号、未闭合块注释、反向选择、取消及异步期间改写。删除区仅检查结构，不要求废弃方法可编译。限 64 行、4096 字符，不支持含花括号或美元符的尾部。无头编辑器不证明原生桌面交互。

复核归档用 python3 -B logs/development/stable-4.8-tail-call/verify.py。采集命令如下。

```sh
python3 -Bu -c 'import dev; dev.build()'
python3 -Bu parity/editor_source_root_completion.py --case script-tail --case script-keys --case script-template --case helper-self --case stock --log-dir binding/build/tail-call/verified
python3 -Bu -c 'import dev; dev.build(release=True); dev.export_macos(); dev.export_macos(release=True); dev.export_macos()'
```
