# P5-209 编辑器扩展边界

核对版本为 macOS arm64 官方 Godot 4.8-beta2，源码提交 `cafc17a192acf67903910a68aeb3c076c0907a4b`。本轮运行一个无窗口 GDScript 对照，另外核对三个候选的引擎入口。

## EditorResourcePreviewGenerator

运行 `python3 parity/editor_preview_boundary.py`。运行器在临时目录复制锁定编辑器，使用引擎的 `_sc_` 模式和一次性项目。编辑器配置与缓存留在临时目录，项目专用用户数据在退出后清理。

[实跑记录](p5-209-editor-preview-headless.log) 中，主线程经 `EditorInterface.get_resource_previewer()` 注册生成器、排队一个独立 `Resource`，放掉本地强引用。等待 0.5 秒后，队列仍持有资源，服务仍持有生成器，注销后生成器的弱引用失效。生成回调和接收回调均为零，编辑器退出 0。这证明无窗口时可以排队和注销。窗口线程、在途取消及像素产物仍待实跑。

锁定源码区分三种调度路径：

- 无窗口直接从 `start()` 返回。窗口模式由渲染后端决定是否启用工作线程。GLES3 的 `can_create_resources_async()` 为 false，走 SceneTree idle callback；RenderingDevice 为 true，走专用线程。见 `editor/inspector/editor_resource_preview.cpp:140–147,425–457,596–609`、`drivers/gles3/rasterizer_gles3.h:125` 和 `servers/rendering/renderer_rd/renderer_compositor_rd.h:149`。
- `_iterate()` 在出队后释放 `preview_mutex`，然后 `_generate_preview()` 遍历生成器并调用 `_handles`、`_generate` 或 `_generate_from_path`。注册和注销直接改同一列表。工作线程运行时，**列表改动与迭代需要单独的同步契约**。入口和元数据签名见 `editor/inspector/editor_resource_preview.cpp:175–224,287–316,542–558` 及同名头文件第 47–51 行。
- 冷请求的结果经 `call_deferred` 交付。热缓存命中时，排队 API 在持有缓存锁期间同步调用接收者。正常编辑器关闭先调用 `stop()`，再卸载 addon。工作线程停止时会唤醒线程、调用生成器原生 `abort()`，并在等待时处理渲染同步及消息队列。`abort()` 是原生虚方法，未列入脚本虚方法。见 `editor_resource_preview.cpp:149–173,489–540,611–639`、`editor_resource_preview.h:47–72`、`editor/editor_node.cpp:4306–4316`。

后续验收先用 GDScript 对照分别跑 Compatibility 与 RenderingDevice。使用独有资源和生成器标记，逐次记录生成线程、缩略图像素、冷交付和热缓存同步交付。再验证排队期间释放接收者、注销与退出并发、反复启停及所有权票据，工作线程安全证据是 Kotlin 实现的前置条件。若只有 Compatibility 路径具备安全契约，独立评审限定渲染后端的支持面。

## 其余三项的源码边界

| 扩展 | 锁定引擎入口 | 有界验收 |
| --- | --- | --- |
| `EditorVCSInterface` | 编辑器配置对话框与启动自动加载共同进入 `_load_plugin`。列表来自 `ClassDB::get_direct_inheriters_from_class`，实例来自 `ClassDB::instantiate`。脚本全局类位于 ScriptServer 的独立注册表，单靠 Kotlin `@GlobalClass` 无法进入此路径。成功初始化后引擎持有单例，关闭会断开文件系统信号、调用 `_shut_down` 并销毁实例。见 `editor/version_control/version_control_editor_plugin.cpp:71–80,146–156,186–209,971–999`、`core/object/script_language.cpp:399–429`。 | 先评审原生 ClassDB 适配器的注册及工厂清理。在无远端的临时仓库通过真实编辑器入口跑初始化、状态刷新和关闭。状态结果只需 `Array[Dictionary]` 中的 `file_path`、`change_type`、`area`，diff 的 hunk/line 嵌套数据单独验收。见 `editor/version_control/editor_vcs_interface.cpp:66–76,263–320`。 |
| `EditorExportPlatformExtension` | `EditorPlugin.add_export_platform/remove_export_platform` 均是公开绑定，分别调用平台初始化与清理，再安排预设刷新。项目导出要求 `_export_project`，PCK 和 ZIP 可回退到引擎的 `save_pack/save_zip`。配置校验、平台名、特征和预设等有独立虚方法。见 `editor/plugins/editor_plugin.cpp:477–485,676–677`、`editor/export/editor_export.cpp:139–153`、`editor_export_platform_extension.h:49–153`、`editor_export_platform_extension.cpp:283–309`。 | 先在临时项目验证平台注册、预设可见、无效配置拒绝、PCK 可载入和注销后清理。独立定义可运行平台产物、模板与签名，再验收项目导出路径。已有 `EditorExportPlugin` 证据涵盖的是修改现有导出的回调。 |
| `GridMapEditorPlugin` | GridMap 模块在编辑器初始化级注册虚类并通过 `EditorPlugins::add_by_type<GridMapEditorPlugin>()` 创建内置插件。公开绑定主要读写当前地图的选择与面板状态。见 `modules/gridmap/register_types.cpp:43–54` 和 `modules/gridmap/editor/grid_map_editor_plugin.cpp:2241–2249`。 | 归入内置编辑器。若实际工作流需要访问选择或调色板，先定位稳定的引擎自有实例入口，再验证选择、切换地图和释放时的行为。 |

VCS、导出平台与 GridMap 本轮完成源码核对。预览窗口分支和三个候选的 Kotlin 实现仍待对应验收。
