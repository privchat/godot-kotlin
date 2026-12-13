# Godot 4.8-stable 编辑器快速退出

基于 godot-kotlin a13d1c836 和引擎 6b1d9928d，macOS arm64。修复在[可选补丁](../../../patches/godot-4.8-stable/editor-help-deferred-shutdown.patch)，官方二进制及 tools.lock.json 保持原样。[结果、输入摘要和符号映射](result.json)与[逐次原始日志](logs.zip)分开保存。

## 崩溃定位

[上批官方进程](../stable-4.8-metadata-shutdown/README.md)两次重载均返回成功，退出阶段仍收到信号 11。两份系统记录的故障线程均为 25，前三个 Godot 镜像偏移均为 41244384、38830504、38830064。官方二进制调试附加不可用。这些偏移仅标识同一官方故障，不能套用自编译版本的符号。

从锁定源码仅加入诊断输出并生成链接映射。无 Kotlin、无扩展的空白工程启动八帧即退出，三次中一次在成功标记后收到相同信号。诊断处理器记录信号后以 139 退出。取 traces/blank-0/editor.log 中的指令地址减去运行时加载基址，再加链接基址 0x100000000，得到 0x10358d1c4 和 0x10358d0b0，分别落在 EditorHelp::_reload_scripts_documentation 和 _regen_script_doc_thread。旧库与当前库各三次在此构建上均未触发信号。原版的两次失败及空白工程反例说明不能只看进程内成功标记。

EditorHelp 清理时等待缓存线程，该线程仍可投递主线程回调。EditorNode 销毁后 is_cmdline_mode() 在单例为空时返回 false，导致本应跳过的脚本文档生成可能在退出期间启动。补丁在文档已释放时跳过缓存重试和扩展文档生成，脚本文档加载及重建还检查编辑器和文件系统是否存在。仅延后测试退出不能保护用户快速关闭。

## 复验结果

- 仅应用退出保护补丁，空白、旧库、当前库各三次全部退出 0。绑定工程启动六帧，连续重载两次，每次只等待一帧，读取原生类注册、工具属性、方法和默认参数后立即退出。旧库每次仍报告 3783 个孤立名称，仅作进程退出对照。当前库三次清理均无孤立名称。
- 测试专用 forced.patch 在文档销毁后直接触发四种回调。空白和当前绑定均报告 doc_null=true、worker_idle=true、loader_idle=true。诊断和强制回调均未进入交付补丁。
- 后台窗口构建额外带上[上批五个补丁](../stable-4.8-integrated-input/README.md)。Apple M3 Max 上 Metal Mobile 和 Forward+ 各绘制 13 帧，通过两次重载和退出检查。watch.swift 报告没有激活、前台未变、指针未变。无头模式默认跳过脚本文档缓存，另用 Metal 首次生成 402 字节缓存，第二次打开读取成功，详见 cache-metal1.log、cache-metal2.log。
- 官方未修改的 4.8-stable 复跑 metadata_shutdown.py，八组官方 .NET 共享探针、三个运行时场景和等待异步任务结束的双重载均通过。官方快速退出仍待上游修复。未重跑全量 CI 或重新导出游戏，绑定库与[上一批双档导出](../stable-4.8-metadata-shutdown/exports.json)相同。正式签名、公证和 Actions 认证仍缺，见[权限记录](../stable-4.8-metadata-shutdown/README.md#发布条件)。

## 复跑

在锁定引擎源码上应用退出保护补丁，执行下列构建。后台窗口另用归档内 metal.patch 从干净锁定源码构建，该文件已经包含退出保护。引擎沿用 Godot MIT 许可。仅将包含后台窗口、指针保护的构建传入 --passive。

```sh
BUILD_NAME=kotlin_passive scons platform=macos arch=arm64 target=editor metal=yes vulkan=no optimize=none debug_symbols=no scu_build=yes scu_limit=12 -j4
```

从 godot-kotlin 主目录运行，日志目录应为新路径。

```sh
python3 -B parity/editor_quick_exit.py --engine "$FIXED" --passive "$METAL" --logs "$OUT/windows"
python3 -B parity/metadata_shutdown.py --mono-archive "$MONO_ZIP" --logs "$OUT/official"
```
