# 自定义导出的文件流

Godot 4.8 的 `EditorExportPlatform.export_project_files` 在当前文件回调中传递元数据字典与原生 PackedByteArray，另可传递共享对象的路径、标签及目标目录。返回 Error 会由引擎用于中止文件流。现有 Kotlin `makeCallableArgs` 的返回值为 NIL，此次验收保留了原调用通过首个文件后继续执行的对照。

`streamProjectFiles` 在已注册的自定义导出平台和原生 `_export_project` 回调中从 Godot 取得数据。文件字节一次复制到独立 ByteArray，超出可配置的单文件预算时在作者文件回调前拒绝。文件或共享对象回调的错误原值返回引擎，非法 Error 转为 FAILED。同步导出返回后两个临时 Callable 立即释放。

锁定的官方标准和 .NET beta3 使用同一 GDScript 驱动，走公开 `export_project` 及导出插件 begin/end。七个用例核对 0/127/128/255 原始字节、空文件、附加文件、生成的 project.binary 及其源路径、共享元数据、取消和坏错误值、参数及复制预算拒绝、同步重入拒绝、略去共享通知和重试。标准版再运行现有 Unit 回调的对照。加入托管项目后，直接调用底层文件流会触发官方 Dedicated Server 导出插件的未设置 preset 诊断。公开自定义平台导出入口会正常设立并清理该生命周期。

基线使用 R146 已构建库，和本次源基线的绑定源、生成器与锁定扩展 API 文件相同。同一 Kotlin 作者脚本缺少 `streamProjectFiles`，独立编译按预期失败。

从已部署 Debug 的合入工作树运行，输出目录须尚未存在。

```sh
python3 -B parity/editor-export-files/run.py /tmp/editor-export-files-result --mono-archive /path/to/Godot_v4.8-beta3_mono_macos.arm64.zip
```

`result.json` 记录签名、构建和部署摘要、两端退出码、诊断、逐字追踪和 Kotlin 所有权账本。两端通过时退出 0，顶层 `passed` 为 true。
