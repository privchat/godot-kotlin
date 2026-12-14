# Godot 4.8-stable · Inspector 数学属性还原与导出隔离

2026-12-14 在 macOS Apple Silicon 的 main 上验证。引擎版本锁为 `6b1d9928d`。本次覆盖 Inspector 专项、官方跨语言套件、原生门禁和双档包内场景。[上次全量 CI](../stable-4.8-main-ci/README.md)单独保留，不将它计入本次运行。

## 从编辑器按钮到游戏重载

复现条件为工具脚本仅提供可还原判断，允许还原，不自定义还原值，属性无额外提示。脚本初值和第一个父场景值均特意与类型默认值不同。原代码在官方无头编辑器直接写入时能通过，但在后台 Metal 窗口点击原生还原图标时未取到正确的类型默认值。16 个字段的点击、撤销、重做和重做后值检查合计 64 处失败，见 `before.zip` 中的 `kotlin-window.log`。

现在在上述条件下通过 Godot 原生构造器取得还原值。向量、整数向量、矩形、平面、AABB 取零值，Color 为不透明黑色，Quaternion、Basis、Transform2D、Transform3D 和 Projection 使用单位值。普通属性写入路径未放宽。

- `after.zip` 保存修复后的 C# 与 Kotlin 工具脚本、场景、日志和图像。官方无头编辑器用 EditorProperty 写入，同源后台 Metal 编辑器注入窗口内点击。两种路径合计核对 256 个编辑状态，保存派生场景后用两版父场景在官方游戏进程重载，逐字段读取 128 次。另核对 64 次运行时空值写入。
- 64 张图像检查覆盖与还原后的按钮。后台窗口使用[同源非激活构建](../stable-4.8-word-hover/inputs.json)，检查进程未激活、前台和系统指针未变。此项未使用实体鼠标。另以 `control.zip` 复验九项标量的 144 个编辑状态及 72 次游戏读回。
- 还原值一致，直接查询仍有差异。C# 返回 NIL，Kotlin 在编辑器返回类型默认值，游戏中返回脚本初值。还原后只有 C# 保留按钮。普通 NIL 写入在 Kotlin 被拒绝，在 C# 转成类型默认值。未推断枚举、位标志或引用类型的行为。

## 并行回归与导出

首轮官方对照退出 1。`headless.zip` 中 `first-reference.json` 保留首轮结果。Inspector 批量属性测试复制到了导出反例临时写入的缺库路径，见 `first-batch.log` 和 `first-export.log`。此外首轮构建替换了 Debug 库。现在缺库反例在私有临时副本内写描述符，产物也隔离，仍要求出现指定档位的缺库诊断且包内无对应库。六项 Python 测试通过，含并发读取与异常清理。另一个失败为 C# 加载器检查在文件扫描时退出，出现 `Scan thread aborted`。双语探针现在等待连续 120 帧空闲，12 秒内未完成则失败，保留原诊断判据。

在固定的两份部署库上按 `recheck.sh` 直接运行 dev.py 的原生检查和导出函数，避免命令入口重复构建。每步前后均核对两库及描述符的 SHA-256。九项 JVM 注入均被拒绝。Debug 和 Release 各运行 65 个包内场景，逐项检查退出码、回调与释放。两包 PCK 相同，动态库 UUID 不同。另核对本地签名完整性、架构和动态依赖。

官方 Godot 4.8-stable 普通版与 .NET 完整对照复跑退出 0。36 个成对探针、209 组工作流通过。逐行比较得到 342 行完全一致，13 个探针中的 30 行为既有差异，未出现未预期差异。两项首轮失败均已复核原始日志。最终套件始末部署库未变且与构建一致，详见 [对照报告](csharp-reference.json) 和 `headless.zip` 中的 `official.log`、`gates.log`、`artifacts.log`。

## 复核

在项目根目录运行。离线检查需要 Pillow。复跑专项时将三个引擎路径指向锁定的官方 .NET 应用和同源后台编辑器可执行文件，使用独立输出目录。

```sh
e=logs/development/stable-4.8-inspector-math
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/inspector-revert/verify_math.py "$e"
python3 -B -m unittest -v parity.test_macos_export_isolation parity.test_csharp_workspaces parity.test_csharp_trace_contracts

d=$(mktemp -d)
python3 -B parity/inspector-revert/build_tool.py "$d/fixture" --math
python3 -B parity/inspector-revert/run.py --tool-fixture "$d/fixture" --engine "$ordinary" --mono "$mono" --official-mono-app "$official_mono_app" --logs "$d/results"
python3 -Bu parity/csharp_reference.py --mono-archive "$mono_archive"
```

## 发布条件

`preflight.log` 记录本机零个有效签名身份，公证配置 `godot-kotlin` 查询退出 69，GitHub CLI 身份检查退出 1。分发签名仍需 Developer ID Application 证书和私钥，公证需要有效的公证配置。核对同一提交的 Apple Silicon 远端 CI 和产物仍需私有仓库 Actions 读取权限。本地签名验证和 SSH 推送均无法证明上述发布条件成立。
