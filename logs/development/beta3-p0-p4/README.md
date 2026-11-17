# Godot 4.8-beta3 无头验收

引擎提交 `c51ff06e8836a70ea905701c081bf94124dcd6ce`，macOS Apple Silicon，Kotlin/Native 2.4.21。各实跑报告记录对应状态和产物。

| 工作流 | 实跑证据 |
| --- | --- |
| 源码分析 | [索引](index-selection-final.json)、[局部导航](kanalysislookup.log)、[多参数](kanalysismanylookup.log)、[可空值](kanalysisnullablelookup.log)、[变参](kanalysisvarargarraylookup.log)、[String 空数组](kanalysisvarargstringarraylookup.log) |
| 大型项目导航 | [并行矩阵，总计 761 秒](codeedit-project.log)，[预算内精确及预算外拒绝的 15 个会话](overload-jump.log) |
| 调试与性能分析 | [断点与单步](debugger-break.log)、[成员与委托](debugger-members.log)、[线程与重启采样](script-profiler.log) |
| C# 共享驱动 | [29 场景，277 行相同](csharp-reference.json)，[原始日志](csharp-logs) |
| macOS 产物 | [Debug 60 场景](macos-debug-export.json)、[Release 60 场景](macos-release-export.json)、[独立应用筛选](macos-standalone.json) |
| 原生编辑器 | [VCS 面板、历史和丢弃](editor-vcs.json)、[GridMap 撤销重做与 UID](editor-tool.log) |
| 编辑器导入导出 | [两轮资源导入与三份导出](editor-pipeline.json)、[场景导入](editor-scene-importer.log)、[转换](editor-converter.log)、[命令面板](editor-script.log) |
| Kotlin/Native | [双配置链接门禁](native-product-linkage.json)，[脚本新增、改名、删除](path-lifecycle.log)，[示例源码与产物](demo.log) |
| 引擎边界 | [精度 ABI](abi-precision.json)、[CPU 预览和官方拒绝](preview-beta3.log) |

[干净副本九项退出码](clean-run/ci-resumed-results.json)与[逐步日志](clean-run)。前八项由统一入口执行。修复日志输出路径后，同一干净副本续跑 Analysis API。运行时和探针源码相同，续跑前只改动 CI 的日志文件名分支。
