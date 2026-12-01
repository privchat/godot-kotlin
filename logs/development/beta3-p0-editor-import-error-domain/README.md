# 导入回调错误码验收

官方 beta3 的 EditorFileSystem 真正重新导入六个畸形返回的资源。旧版有两个文件被记录为有效却缺产物；修复后全部生成无效元数据，暂存平台和生成文件均无发布，出参退出后不可写。直接脚本分派核对错误码为 FAILED。

同一流程用官方 .NET 与 Kotlin 查询正常产物、选项修改、源文件修改和 macOS 特性选择。两侧正常资源及生成文件摘要相同。

```sh
python3 dev.py build
python3 parity/editor-import-error-domain/run.py --out /tmp/import-errors-kotlin
python3 logs/development/beta3-p0-editor-import-error-domain/reproduce-csharp.py /tmp/import-errors-csharp /path/to/Godot_v4.8-beta3_mono_macos.arm64.zip
```
