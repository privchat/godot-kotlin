# 4.8-stable · 可空节点和资源数组的存档与实际渲染

2026-12-14，macOS arm64。main c153c89a1。沿用[方法回调批次](../stable-4.8-method-callback/README.md)核对过的 Debug 和 Release 库。改动仅涉及专项驱动、文档和证据。官方普通版和 .NET 版 6b1d9928d 各跑一次无头场景。后台窗口与双档应用使用同一提交的可选被动引擎和模板，独立记录。

## 已确认的边界

[共享驱动](../../../parity/slot-roundtrip/probe.gd)用 Object.set 写入两个导出属性。Kotlin 声明 [List<Node2D?> 和 List<LabelSettings?>](../../../binding/src/scripts/kotlin/null_slot_store.kt)，C# 声明 [Array<Node2D> 和 Array<LabelSettings>](../../../parity/csharp-reference/scripts/NullSlotStore.cs)。节点属于同一场景根，样式是内嵌资源。每次 PackedScene.pack、ResourceSaver.save 后释放原树，核对四次实例创建和释放。用 CACHE_MODE_IGNORE_DEEP 从磁盘重新读取，删除临时文件，实例化并验证新树的节点引用和重复样式的对象身份。

| 阶段 | 槽位 | 检查 |
|---|---|---|
| 初始和 .tscn 重载 | 空、A、空、B、A、空 | 空槽不压缩，两个 A 引用同一样式与同一子节点 |
| 重排和 .scn 重载 | B、空、A、空、B、空 | 两个 B 共享样式，引用重新指向新树的 B |
| 全空再存 .tscn | 空、空、空 | 长度为 3，应用侧两个读取方法均返回三个空标记 |

实际 Label 使用重载后的 LabelSettings，A 是蓝底绿色 16 号字，B 是黄底红色 24 号字。底色来自实际节点的 modulate。每步新增一行。离线核对字色、槽位、全黑空格、所有背景和重载前后整行，再将相同后端及线程的 Kotlin、C# 和两档包内画面作逐像素对照。

[双语结果](pair.json)与[原始证据](pair.zip)覆盖官方无头和八次 Metal 窗口。Mobile、Forward+ 各跑 safe、separate。两档应用各运行一次单击拖放及四种渲染组合，签名校验和导出均退出 0，库 UUID 对应各自官方模板验收记录，清理七项为零。见[应用结果](apps.json)和[应用证据](apps.zip)。18 次有效窗口均未激活且前台与指针位置未变，另两次因前台发生变化而排除并重试，原始日志保留。共核对 80 张场景帧。

此前 null_slot_probe 的五行差异仍保留。对非空元素传 null 时 Kotlin 会拒绝整次写入，C# 可以保留空槽；原生数组类型信息、资源引用计数和释放时机也不同。可空声明下本用例没有丢失槽位。未覆盖跨语言互读同一文件、Inspector 手工操作或独立存档格式。发布所需身份、公证和 Actions 读取权限见[发布条件](../stable-4.8-method-callback/README.md#发布条件)。

## 复验

从仓库根目录执行。p 指向被动普通、.NET 与两档模板可执行文件目录，mono_app 为已验签官方 .NET 应用，out 为新绝对目录。

```sh
export GODOT_KOTLIN_WAIT_QUIET=1
python3 -B parity/slot-roundtrip/run.py --engine "$p/ordinary" --mono "$p/mono" --official-mono-app "$mono_app" --logs "$out/pair"
(cd "$out/pair" && zip -qr evidence.zip .)
python3 -B parity/macos_launchservices.py --debug-engine "$p/debug" --release-engine "$p/release" --slot-roundtrip "$out/pair" --logs "$out/apps"
```

离线复核使用 Python 3.11+ 和 Pillow。

```sh
e=logs/development/stable-4.8-slot-roundtrip
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/slot-roundtrip/verify.py "$e"
```
