# 4.8-stable · 场景实例、继承覆盖与 Int32 写入

2026-12-18，b58a352a2 加本批脚本。复用[官方双语实跑](../stable-4.8-scene-transfer/README.md)的 Debug 运行库、C# 程序集和 4.8-stable 编辑器，运行前后核对四份二进制摘要，见 branches3/inputs.json。未改动运行库。全部无头，未验证原生窗口、导出包或二进制场景。

- 4 次保存前，分别对 Kotlin 和 C# 的 lives 属性用 checked_int32.gd 写入 Int32 两端，拒绝 7 种非法值及 2 个错误属性，核对旧值保持和后续合法写入。另保留绕过保护的受控反例，以确认源端截断风险仍在。
- 8 次平面场景重载和 9 次平面预检通过。另以两种语言保存的普通场景为基类，构造继承场景并在同一父节点下复用两次。四种写读组合均得到 Left 的继承值 13 和 Right 的覆盖值 21，枚举分别为 2 和 0。核对各自子节点引用、资源重复引用及释放。每次 Kotlin 实例创建与释放各 4 个。
- 12 次组合预检中两次正常，十次拒绝。右侧越界、无效枚举和空槽仅报 Right，基类错误同时报告 Left 和 Right，未解析占位单独拒绝。全部预检均未创建 Kotlin 实例。
- 初跑时两处 GDScript 类型推断失败，进程仍退出 0。显式声明布尔类型后重新执行全部测试，校验器要求成功标记、实际读值、诊断、生命周期与退出码同时吻合。

在仓库根目录运行以下命令。前两行用于实跑，后四行独立验证存档。

```sh
python3 -B parity/csharp_reference.py --only-shared
python3 -B parity/scene-transfer/run.py binding/build/new-branches-run
out=$(mktemp -d)
unzip -q logs/development/stable-4.8-scene-branches/runs.zip -d "$out"
python3 -B parity/scene-transfer/verify.py "$out/branches3"
python3 -B parity/scene-transfer/composed.py "$out/branches3"
```
