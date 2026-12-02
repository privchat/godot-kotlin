# TileMapLayer 瓦片区域快照和粘贴

基线 `44ac8064ca90265cf170d36e369b7eba389f356c` 已构建 Kotlin/Native 库编译候选探针时，无法解析区域类型和新增捕获、替换函数。原有 `set_cell` 的公开入参仍可接受超过 16 位的 ID。两个引擎实测给源、图集坐标及替代瓦片输入加上 65536 后，原生直接调用报告了回绕后的三个值。新入口按有符号 16 位校验持久化坐标及内部字段。

官方 beta3 标准版与 .NET 版使用同一个无头场景。场景读取图集瓦片的实际自定义 TileData，捕获翻转和转置标记，并验证场景集合瓦片已实例化且保留镜像变换。旧的源 Layer 和它的 TileSet 与两种瓦片源可在快照存活期间释放。将快照粘贴到新 Layer，空格清除，区外瓦片保留，场景瓦片在目标格重新实例化。文本场景与二进制场景分别保存、重新加载并验证同样的表现。清空时场景实例释放。

捕获验证 4,096/4,097 格、零宽区域、负尺寸和有符号 16 位边界。替换拒绝偏移越界、重叠记录、回绕 ID、不存在的资源、同数字 ID 但源类不同、超限区域、释放后的 Layer 和工作线程调用。拒绝前后的目标 PackedByteArray 相同；同 ID 的异类对照明确拥有对应的替代 ID。

从已部署 Debug 的独立合入工作树运行。输出目录须尚未存在。

```sh
python3 -B parity/tile-map-region-snapshots/run.py /tmp/tile-region-result --mono-archive /path/to/Godot_v4.8-beta3_mono_macos.arm64.zip
```

`result.json` 包含签名、源和部署摘要、引擎退出码、逐字追踪、诊断与 Kotlin 引用计数。两侧通过时退出 0，`passed` 为 true。
