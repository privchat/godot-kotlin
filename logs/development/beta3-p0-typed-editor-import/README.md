# EditorImportPlugin 的类型化导入声明与选项

精确基线 `1488849b1e481151eb0a19f06761be9c1af789ce` 的 Kotlin/Native 库无法编译引用 `EditorImportSchema`、`EditorImportValue` 和 `EditorImportValues` 的候选导入器。独立原生对照给编辑器一个有效声明再给一个缺 default_value 的声明。两版官方 beta3 都在报告错误后仍将第一项写入 .import，并使用它生成 .res。

候选调用官方编辑器的真实文件扫描、资源导入和 Import Dock 选中参数对象。检查预设返回中 Array[Dictionary] 标签与枚举提示、.import 参数的顺序和 StringName 值、实际 .res 内容。重复声明拒绝整批，另一资源成功导入但不带任何声明前缀。切换当前选中资源与有效参数后，在无头 Import Dock 读取实际参数对象的属性表，验证两个可见性分支。移除真实导入注册后回收实例。

将有效资源 .import 的 StringName 值改成 Array，再从 EditorFileSystem 发起重导入。两侧均在源脚本回调前拒绝，旧 .res 字节和调用次数保持，只记录一条预期编辑器导入错误。恢复合法的 StringName、预设和布尔选项后，可重新导入并生成新资源。每次调用使用独立的值快照，首次导入值在恢复后仍可读。

从已部署 Debug 的独立合入工作树运行。输出目录须尚未存在。

```sh
python3 -B parity/typed-editor-import/run.py /tmp/typed-import-result --mono-archive /path/to/Godot_v4.8-beta3_mono_macos.arm64.zip
```

`result.json` 记录两个签名编辑器、部署摘要、退出码和逐字追踪。实际拒绝期间的已知编辑器错误单独核对，其余诊断须为空。
