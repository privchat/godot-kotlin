# 4.8-stable · 引擎枚举和 64 位掩码

2026-12-14，基线 b9596f3e2，macOS Apple Silicon。使用锁定的官方 6b1d9928d 普通版和 .NET 版无头编辑器，以及[同源非激活 Metal 构建](../stable-4.8-word-hover/inputs.json)。窗口内注入点击，观察器记录两个进程均未激活，前台与系统指针不变。未使用实体指针。

## 如何使用

对可写的生成位标志属性使用 `@Export(exactInt64Inspector = true)` 并启用 Kotlin 编辑器插件。插件用声明的非零掩码生成复选框，点击时读取当前 Int64 值，保留其他位。原有未选择该功能的位标志仍只存储。[脚本示例](../../../docs/SPEC.md)使用 ImageFormatLoader.LoaderFlags。

## 点击、撤销和保存

修复前 Kotlin 没有 imageFlags 控件，工具脚本仅实现还原判断时，loadError 还原查询返回脚本初值 44。修复后，GodotError 与选择精确编辑的位标志在本例中点击还原均写入 0，与 C# 点击结果一致。直接查询时 Kotlin 返回 0，C# 返回 NIL。脚本枚举仍检查有效序号。普通赋值路径不接受额外的 NIL。

| 同一输入与操作 | 官方 C# 脚本 | Kotlin 工具脚本 |
|---|---:|---:|
| 初始掩码，设置第 61、40、1、0 位 | 2305844108725321731 | 2305844108725321731 |
| 取消第 0 位 | 2 | 2305844108725321730 |
| 撤销 | 2305844108725321731 | 2305844108725321731 |
| 重做后保存并避开缓存从磁盘读回 | 2 | 2305844108725321730 |

该差异来自 4.8 的 editor/inspector/editor_properties.cpp 中 EditorPropertyFlags::_flag_toggled 使用 uint32_t。Kotlin 刻意保留高位。另在 Kotlin 以符号位单独置位开始，验证只读禁用、恢复后打开最低位得到 −9223372036854775807。未把未知位显示为额外选项。

官方无头使用控件信号和 EditorProperty 写入，后台 Metal 使用复选框和原生还原图标点击。四路都检查 2 个字段的加载、还原、撤销、重做，合计 32 个状态。两版父场景重载后逐字段检查 16 次，派生根保留 0，未编辑实例跟随父场景。8 张图核对还原前后有变化，未要求双语文字相同。flags.zip 收录修复前、工具构建和最终运行证据。trial 至 trial3 保留驱动取用过期控件、错误刷新入口与撤销合并的失败日志，最终驱动直接设置测试输入、从当前 EditorProperty 刷新并在控件重建后重新取行。

## 并发回归与构建

第一次并行检查中，dev.py 的反例临时改写了主目录 API 生成器，同时编译的标量工具读到 JVM 注解，导致 1600 条拒绝。见 headless.zip 的 interference.log。现在反例复制实际脚本、生成器、API 和锁文件，独立生成构建输出，主目录在前后各执行一次正常检查。主目录和副本基线都核对 3373 个 Kotlin 文件。parallel.py 在副本持有错误注解时启动主目录标量构建，正常构建退出 0，反例退出 1，注入前后原文件摘要均未变。九项拒绝分别检查诊断和退出码。两份库均未链接 JVM。

标量对照的前两次窗口测试检测到桌面变化，被排除。control.zip 中最终双语四路各 36 个编辑状态均通过，包括原有脚本枚举。签名位、只读与高位复选框在 flags.zip 中单独复验。

早期一次包内检查使用了构建尚未完成时的旧 Release 库，已排除，见 excluded-release.out。最终从 verify_native_only 开始完整重跑，三步前后检查 Debug、Release 部署库和扩展描述符摘要。两档分别运行 65 个包内场景并检查退出码、回调和清理。包内 PCK 摘要相同，动态库 UUID 各异。构建后的 KotlinScript.kt 只更正了一行注释，构建时原文保留在 tested-KotlinScript.kt。

## 发布条件

[预检](preflight.log)记录本机有效签名身份数 0，需带私钥的 Developer ID Application。notarytool 以 godot-kotlin 配置查询历史退出 69，需可用公证配置。gh auth status 退出 1，需私有仓库 Actions 读取授权才能核对 Apple Silicon CI 和远端产物。包内本地签名完整性检查不代替签名公证。

## 官方同工作流对照

完整对照首轮退出 1。唯一红项 xr_suggestions 的 C# 日志在退出时报告 Scan thread aborted。驱动在收集释放状态后要求文件系统连续 120 帧空闲，12 秒超时仍判失败。全套从头复跑退出 0，两个 XR 日志无该警告。36 个成对探针、209 组对照通过，342 行完全一致，13 个探针中 30 行已知差异。上面的 64 位专项差异单独记录，未混入历史对照计数。未将上次[全量八步 CI](../stable-4.8-main-ci/README.md)当成本次重跑。

## 复核

从项目根目录运行。离线复核需 Pillow。专项复跑使用官方 .NET 应用和同源非激活编辑器。headless.zip 内含两轮对照记录、并发复现脚本、导出命令和输入摘要，运行时须保留项目根目录为工作目录。

```sh
i=parity/inspector-revert
e=logs/development/stable-4.8-inspector-flags
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B "$i/verify_flags.py" "$e"
out=$(mktemp -d)
python3 -B "$i/build_tool.py" "$out/fixture" --flags
GODOT_KOTLIN_LONG_QUIET=1 python3 -B "$i/run.py" --tool-fixture "$out/fixture" --engine "$ordinary" --mono "$managed" --official-mono-app "$mono_app" --logs "$out/run"
python3 -B parity/csharp_reference.py --mono-archive "$tools/Godot_v4.8-stable_mono_macos.arm64.zip"
```
