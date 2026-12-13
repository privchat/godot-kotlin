# Godot 4.8-stable 扩展卸载和名称回收

基线为 main 的 aba3fad239 加本次变更。引擎为 6b1d9928d。输入指纹、.NET 归档来源、运行状态及日志摘要见 [result.json](result.json)。[原始记录](window-logs.zip)包含修复前日志、异常退出、三次复跑、双语输出及窗口帧。

## 复现与修复

原先方法元数据和线程加载场景退出码均为 0，详细日志却分别留下 3727、3733 个 StringName。官方编辑器为两种后台模板导出时分别留下 3735 个。修复将脚本名称、方法和属性表、默认 Variant、提示字符串及 NativeHello 注册数据的所有权限定在 SCENE 生命周期内。先注销回调，再释放表和默认值，最后归还共享字符串。重新注册时按需重建。详细导出日志必须只有一次清理记录，孤立名称和未回收名称必须为零。

## 官方无头验收

在仓库根目录执行以下命令。OUT 为新的日志目录，MONO 为锁定的官方 .NET ZIP。

```sh
python3 -B dev.py export-macos-release
python3 -B parity/metadata_shutdown.py --logs "$OUT/probes" --mono-archive "$MONO"
python3 -B dev.py export-macos
```

官方 .NET 归档大小、SHA-256、签名、引擎版本通过。macOS 临时工程使用物理路径，避免 MSBuild 的 /private/var 和源生成器的 /var 路径不一致。八组共享元数据探针通过，四组输出逐行相同。方法、枚举、绑定和访问器按原有语言差异逐项核对。C# 对省略默认参数和按位置传入可变参数返回空并给出两条指定错误，Kotlin 分别返回 8、6。两端实际运行同一驱动，只替换脚本路径。

Main 场景验证 NativeHello 直接调用、Variant 调用、两万实例和五万次创建释放。线程加载在工作线程执行。phase1b 保留原有三条预期诊断，手工注销后重注册的 NativeNode2D 仍无法在运行中实例化。该项只验证清理。

编辑器只检查非工具类的方法注册。工具脚本在每轮核对属性、方法列表和默认参数。两次真实重载及退出分别清理 6、4、4 个已初始化的表或缓存，释放 150、99、99 个名称和各一个非空提示。独立复跑三次，随后整套专项再跑一次。每轮均退出 0。

**快速退出仍待查**。在插件启动后只等待六帧，每次重载后只等待一帧，第二次重载后立即退出，出现过 TABLE_RESULT passed=true 后进程退出 −11，日志含 EditorNode 单例已空。详见 early-quit/reload.log。稳定路径等待异步更新、文件扫描完成及下一帧。该结果不涵盖任意时刻强制关闭，也没有证明崩溃归属。后续应对官方空白编辑器、旧绑定和当前绑定分别采集退出栈。

## 发布条件

本次只复验变更相关工作流。此前的[分段全量记录](../stable-4.8-graph-drag-targets/full-ci.json)沿用原提交。签名预检仅找到 0 个有效身份，公证配置 godot-kotlin 缺失，notarytool 退出 69，gh auth status 退出 1。未做 Developer ID 签名、公证或私有 Actions 运行核验。详见压缩包中的 preflight.log。

## 双档导出和后台 Metal 窗口

[官方导出](exports.json)与[完整导出日志](export-logs.zip)记录两档各 65 个包内探针、相同项目指纹及 PCK、不同绑定库 UUID、无 JVM 链接和零打包 Kotlin 源码。后台模板沿用[上批五个补丁和编译方式](../stable-4.8-integrated-input/README.md)，两档绑定库 UUID 与官方模板各自一致。官方编辑器详细导出日志均只清理一次，释放 85 个共享名称，未回收数从 3735 降至 0。两种模板经 LaunchServices 在 Metal Mobile 和 Forward+ 后台窗口运行，逐一核对两张帧图与 Kotlin、C# 对照哈希。四次窗口检查均通过。此项使用进程内事件，不涵盖实体键鼠手感。

```sh
python3 -B parity/macos_input_pair.py --engine "$FIXED/Godot" --mono "$FIXED/GodotMono" \
  --official-mono-app "$MONO_APP" --logs "$OUT/pair-fixed"
python3 -B parity/macos_launchservices.py --integrated-input --debug-engine "$DEBUG_TEMPLATE" \
  --release-engine "$RELEASE_TEMPLATE" --logs "$OUT/apps"
```
