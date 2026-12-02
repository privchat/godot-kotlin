# AStarGrid2D 类型化格点快照

基线 `05ae5137e87ee47b2fddb0f2d5de5051075d22c3` 的已构建 Kotlin/Native 库可用通用 `List<Map<String, Any?>>` 读取 `get_point_data_in_region`。用候选脚本直接编译到该库，编译器拒绝新增的 `AStarGridPointSnapshot` 与 `getPointSnapshotsInRegion`。候选仍实测通用入口返回引擎字段。

官方 Godot 4.8-beta3 标准编辑器与签名 .NET 编辑器用同一个无头场景。两边从原生 `Array[Dictionary]` 读取负坐标、非整数世界位置、阻挡格、零和非整数权重，比较顺序、裁剪、空区和整区。裁剪后 4,096 格可读，总共 4,097 格的选区在请求 Godot 构建字典数组前拒绝，余下 1 格可单独读取。修改并释放源网格后，将快照应用到新网格，实测 Godot ID 路径和世界路径一致，选区之外的数据保留。几何不匹配的目标拒绝后保留原值。

官方 beta3 原生 API 能通过该场景中的 setter 存入 NaN 或正无穷权重，也能因正无穷偏移返回非有限格点位置。Kotlin 扩展与 C# 对照各自读取引擎的值并拒绝整份快照，旧快照仍可重放。C# 对照使用引擎公开的 `Godot.Collections.Array<Godot.Collections.Dictionary>`。Godot 编辑器扩展计数及场景 weakref 共同验证释放。

在独立合入工作树已部署 Debug 库后运行以下命令。输出目录需要尚未存在。

```sh
python3 -B parity/astar-grid-snapshots/run.py /tmp/astar-grid-result --mono-archive /path/to/Godot_v4.8-beta3_mono_macos.arm64.zip
```

`result.json` 包含两侧退出码、相同追踪、引擎诊断、扩展发现和 Kotlin 释放计数。退出 0 表示 `passed=true`。证据包附锁定引擎签名、真实构建和运行输出。
