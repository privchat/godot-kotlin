# 4.8-stable · C# 与 Kotlin 场景迁移

2026-12-18，基线 ff709fbd4。使用[上轮官方共享对照](../stable-4.8-depth/README.md)相同的 Godot、.NET、Kotlin Debug 绑定和 C# 程序集。运行前后核对四个文件的 SHA-256。只在无头运行时验证可信、无继承的文本场景。未测试编辑器撤销、二进制资源或游戏发行包。

两种语言各写一个普通场景和一个边界场景。使用 PackedScene.pack 和 ResourceSaver.save，接收端只替换两个脚本路径，逐字核对其他内容。每次新建进程重新加载、实例化、从脚本读回并释放。4 次写入和 8 次读取均退出 0。

| 输入 | 交叉读取结果 |
|---|---|
| 普通场景 | 非 ASCII 文本、64 位计数、枚举、生命值、资源和节点的重复引用及空位全部保留。C# 重载后节点空位为 TYPE_OBJECT 空引用，Kotlin 为 TYPE_NIL。均等于 null，整个数组的比较结果不同。 |
| 两个非空列表尾部加 null | Kotlin 拒绝写入并保留原值。C# 存入空槽。直接把此场景交给 Kotlin，两个列表都退回空列表。 |
| 枚举写入 −1 | Kotlin 保留原值 2。C# 保存 −1，Kotlin 重载后变成默认值 1。 |
| Int 写入 1 左移 40 位 | Kotlin 保留 7。C# 写入时已变成 0。接收端读到合法的 0，无法反推原值。 |
| 空字符串参数与非空节点参数 | 对 null，C# 方法分别收到空串和空引用。Kotlin 保留可空字符串的 null，拒绝非空节点的 null。六次拒绝逐条对照既有诊断，后续合法节点调用均成功。 |

预检读取 SceneState，9 次进程均创建 0 个 Kotlin 脚本实例。普通与 Kotlin 边界场景、Int 两端各通过。C# 边界场景一次报告三个风险。另拒绝上下界外各一例和缺失字段一例。拒绝退出 1，仅为量化损失才在独立测试进程加载被拒绝的受控样例。初测使用通用对象承载资源脚本造成残留，改为 Resource 挂载后六次 Kotlin 写读均创建、释放各三个实例，退出无泄漏诊断。

复跑时先执行 `python3 -B parity/csharp_reference.py --only-shared`，再执行 `python3 -B parity/scene-transfer/run.py 新的输出目录`。离线复核在仓库根目录执行以下命令。

```sh
out=$(mktemp -d)
unzip -q logs/development/stable-4.8-scene-transfer/runs.zip -d "$out"
python3 -B parity/scene-transfer/verify.py "$out/verified"
```
