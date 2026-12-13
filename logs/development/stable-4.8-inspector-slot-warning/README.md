# Godot 4.8-stable · Inspector 非空对象列表提示

2026-12-14，macOS arm64。基线 main 075f47a18。普通与 .NET 版均为官方 6b1d9928d，额外用同提交的可选后台引擎运行真实 Metal 编辑器窗口。后台窗口通过 Godot 进程内事件单击原生数组控件，未操作实体鼠标。编辑器截图来自窗口视口自身。两次正式窗口均未激活、未改变前台或指针位置。

## 故障与修复

`List<LabelSettings>` 与 `List<LabelSettings?>` 在 Godot 都显示为 Array[LabelSettings]。非工具脚本的编辑器占位对象允许暂存 null，场景文件也会写入 null。但 Kotlin 运行时对非空元素会拒绝整次写入。用同一新绑定分别加载旧插件和新插件，旧插件没有提示。已有属性值的非空拒绝行为另见[方法回调批次的共享场景对照](../stable-4.8-method-callback/README.md)。

新增 KotlinScript.kotlin_requires_object_elements 查询，读取脚本绑定的生成表，静态和动态两种调用都验证了两种对象类别、可空、非空、未知名称及原生属性。旧绑定缺少入口时插件保留原生编辑器。警告控件只弱引用被编辑目标，不持有数组元素。Inspector 自己管理数组和历史。首个空位使用从 0 开始的索引。修复后仍允许临时空位和保存，开发者要填满、删除，或按业务需要把元素声明为可空。

| 实测步骤 | Kotlin 与 C# 对照 |
|---|---|
| 官方无头编辑器，每端 20 项 | 四个属性分别写入三格、撤销、重做、部分填充、全部填充。Kotlin 非空列的提示在索引 1 和 2 之间更新，撤销或填满后隐藏。可空列和 C# 没有这个 Kotlin 警告。 |
| 可选 Metal 编辑器，每端 36 项 | 除上述 20 项外，单击四行的数组展开和 Add Element，分别撤销、重做、恢复。两个非空属性初始新增后提示索引 0。切换节点后原提示控件销毁。 |
| 官方运行时，每端 8 项 | 从编辑器占位对象打包出完整与中间空位两份文本场景，在独立进程重新加载。空位版本 Kotlin 两个非空属性均保留默认长度 0，prop_set_fail 为 2。其余各列均为 3。完整版本两端四列均为 3，并保持重复引用与新树的 Child 节点身份。 |

![资源列表警告](strictLooks.png)
![节点列表警告](strictSquad.png)

[编辑器、场景、运行时及失败归档](inspector.zip)中 prior 使用旧插件，current 使用当前插件。attempts 保留早期脚本类型错误、两次撤销警告滞留、一次等待未重绘的编辑器导致仅执行六项、一次桌面前台变化的无效运行。现在提示同时监听 Inspector 的 property_edited 和全局版本变化，解决直接调用场景历史撤销时只通知前者的问题。截图前显式请求绘制。验收要求完整步骤、零失败、退出 0，退出码本身不足以判定通过。

## 复验命令

在仓库根目录运行。mono_app 是官方 .NET 编辑器，archive 为对应官方归档，p 指向普通和 .NET 被动引擎，out 使用新绝对路径。

```sh
python3 dev.py build-staged
python3 dev.py build-release
git show 075f47a18:test-project/addons/godot-kotlin/kotlin_exact_int64_inspector.gd > "$out/original.gd"
python3 -B parity/inspector-slot-warning/run.py --baseline "$out/original.gd" --official-mono-app "$mono_app" --logs "$out/prior"
python3 -B parity/inspector-slot-warning/run.py --official-mono-app "$mono_app" --engine "$p/ordinary" --mono "$p/mono" --logs "$out/current"
GODOT_KOTLIN_CSHARP_WORK="$out/managed" python3 -B parity/csharp_reference.py --mono-archive "$archive"
python3 dev.py verify-native-only
python3 dev.py export-macos
python3 dev.py export-macos-release
```

## 发布条件

security find-identity -v -p codesigning 返回 0 个有效身份。notarytool 使用 godot-kotlin 配置查询历史退出 69。gh auth status 退出 1。正式分发需 Developer ID Application 身份和公证配置，核对远端 Apple Silicon CI 需可读取本仓库 Actions 运行和产物的授权。临时签名和 Git SSH 推送不能代替这些验收。

## 回归及离线审计

本轮两档重新编译部署。完整[官方 C# 对照](csharp-reference.json)退出 0，36 个共享探针 342 行相同、13 个探针 30 行已知差异，209 组专项通过。Kotlin/Native 门禁退出 0，拒绝 JVM 依赖和目标。Debug 和 Release 官方导出各 65 个场景退出 0，未打包 Kotlin 脚本源码，回调平衡且七项清理为零。PCK 摘要相同，arm64 库 UUID 分别为 20E41840-EA2F-3812-8147-BFC0C72C3AC0 和 59CF7BF5-0A95-32AC-891A-F400B22EDB7D。已核对临时签名、依赖、PCK 和库摘要。[无头日志](headless.zip)含构建、导出、36 对原始日志及输入摘要。本轮没有重新执行此前[连续八步 CI](../stable-4.8-main-ci/README.md)的全部步骤。

在仓库根目录用 Python 3.11+、Pillow 和启用的断言复核。

```sh
e=logs/development/stable-4.8-inspector-slot-warning
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/inspector-slot-warning/verify.py "$e"
```
