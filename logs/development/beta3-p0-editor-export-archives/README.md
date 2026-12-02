# 自定义导出归档结果

`EditorExportPlatform.saveProjectArchive` 为引擎的 PCK、ZIP、嵌入 PCK、PCK 补丁和 ZIP 补丁返回分离的共享对象条目以及可选的嵌入范围。现有四个生成调用入口仍可用。自定义平台在对应原生导出回调内使用此接口，补丁的基础路径由引擎加载和卸载。

同一驱动在锁定的官方标准和 .NET beta3 编辑器中真实注册平台和插件，校验 begin/end 对称及共享路径、标签顺序、目标目录和空返回。实际失败路径返回原生 ERR_CANT_CREATE 且不发布元数据。插件在两条合法记录后加入空路径条目时，原生保存仍产生文件。校验拒绝整份结果为 ERR_INVALID_DATA，先前取得的分离结果保持可读。原生错误在输出中必须精确匹配预期。

稀疏前缀从 2,147,483,663 字节开始，测试原始前缀哨兵、原生头尾、返回长度和独立进程实际装载。官方 beta3 的内部填充函数把偏移窄化为 int，因此这个输入处的包头与原先未对齐的文件末尾一致。测试从实际尾部计算包头位置并确认两版均能装载，不修改、补齐或掩盖引擎行为。ZIP 补丁仅包含变化的资源，普通 PCK 加载后再加载增量 PCK 会更新该资源并保留不变内容。

旧 Kotlin 调用将原生 PackedStringArray 标签退化为泛型 List。相同作者脚本在已有 R148 Kotlin/Native 库上也缺少新接口。标准版保留原始调用的实跑对照。原始证据包包含紧凑 PCK/ZIP、稀疏文件末端实测字节（省去稀疏前缀）、编辑器和装载日志及基线编译诊断。

从已部署 Debug 的合入工作树运行，输出目录须尚未存在。

```sh
python3 -B parity/editor-export-archives/run.py /tmp/editor-export-archives-result --mono-archive /path/to/Godot_v4.8-beta3_mono_macos.arm64.zip
```

`result.json` 中 `passed` 为 true 时进程退出 0。`cases.{csharp,kotlin}` 记录导出、产物摘要、资源包重新装载和诊断。Kotlin 的引用账本随编辑器导出用例记录。
