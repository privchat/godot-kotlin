# 4.8-stable · Inspector 九项标量还原

2026-12-14，Apple Silicon，main 基线 e8f89d087，Godot 6b1d9928d。工具脚本仅实现可还原判断，未提供还原值。官方普通版与 .NET 版无头使用 EditorProperty 写入并检查历史和序列化。另用同源非激活式 Metal 编辑器向真实还原按钮发送进程内按下和抬起事件。两类测试分开计数。

| 属性 | 编辑值 | 修复前 Kotlin 点击后 | 修复后 Kotlin 和 C# |
|---|---|---|---|
| lives、count | 27、4294967296 | 0、0 | 0、0 |
| ratio、pace | 2.5、4.25 | 0.5、1.5 | 0.0、0.0 |
| armed | true | true，未产生可撤销操作 | false |
| speed | 41 | 10 | 0 |
| stance | CHARGE | GUARD | IDLE |
| label、tag | edited、changed | scalarstore、idle | 空 String、空 StringName |

[修复前](before.zip)的 Kotlin 窗口退出 1。七个字段点击及重做各错一次，布尔项还缺撤销和重做历史，共 16 次失败。该批 C# 窗口检测到指针变化，三次观察均未计通过。[修复后](after.zip)同一对脚本通过 144 个编辑状态、36 张属性行截图、72 个游戏读回。两种语言的载入、实际点击、撤销、重做和场景保存都检查了类型和值。修改父场景后再开游戏，保留九项零值及 Unit 的独立覆盖。浮点零的字符串表示允许 C# Single 为 0、Kotlin Float 为 0.0，实际值仍严格比较。

[仅允许 lives](limited.zip)再核对 112 个状态、16 张属性行和 48 个游戏读回。stance 未获准时点击使用父场景的 CHARGE，父文件改成 IDLE 后跟随。两个 speed 覆盖仍为 41 和 42。可还原判断控制 Inspector 是否采用自定义结果，手动直接查询不会隐式重调用户判断。接纳的窗口均未激活，前台应用及指针未变化。

C# 返回 NIL 并在属性写入时转换。Kotlin 在编辑器还原查询提供类型化零值，保持普通赋值的严格边界。只有生成的脚本枚举序号域明确包含 0 时才使用序号 0。没有扩展到原生枚举或位标志。九个属性还原后 C# 仍保留按钮，Kotlin 隐藏按钮。离线检查逐张核对了该差异，未计为完全一致。游戏运行期查询策略未改。

## 复验

在项目根目录使用已部署插件和官方 .NET 包。p 指向同源非激活式 ordinary 和 mono 编辑器，t 指向官方工具目录，d 为新日志目录。只使用桌面监视器保护的窗口，未注入系统鼠标事件。

~~~sh
set -e
for mode in scalars predicate; do
  if [ "$mode" = scalars ]; then set -- --scalars; else set -- --single predicate; fi
  python3 -B parity/inspector-revert/build_tool.py "$d/$mode" "$@"
  python3 -B parity/inspector-revert/run.py --tool-fixture "$d/$mode" --engine "$p/ordinary" --mono "$p/mono" --official-mono-app "$t/csharp/editor/Godot_mono.app" --logs "$d/$mode-results"
done
(cd logs/development/stable-4.8-inspector-scalars && shasum -a 256 -c SHA256SUMS)
python3 -B parity/inspector-revert/verify_scalars.py logs/development/stable-4.8-inspector-scalars
~~~

[发布预检](preflight.log)返回 0 个有效签名身份，godot-kotlin 公证配置查询退出 69，gh 认证检查退出 1。正式分发仍缺 Developer ID Application 身份及私钥、可用公证配置。远端 CI 需要 Actions 读取权限或该提交的运行报告。临时签名及 SSH 推送不覆盖这些验收。

## 官方对照的重复运行

首轮对照运行到 ShapeCast 时，旧工具缓存中已有 shape-cast-snapshots-kotlin 目录，创建目录抛出 FileExistsError，退出 1。保留原目录和失败日志。修复覆盖 ShapeCast、TileMap、InputMap、GraphEdit、AStarGrid2D 与扁平紧凑数组映射的脚本工程。每次使用临时子目录，退出时仅清理本次创建的数据。官方编辑器、NuGet 缓存以及 Git 主目录不变。

离线测试在每个入口都预建旧目录，连续两次中断准备流程，检查旧标记未改且临时目录消失。另测正常返回时的清理和共享轨迹拒绝规则。运行 `python3 -B -m unittest -v parity.test_csharp_workspaces parity.test_csharp_trace_contracts`，五项通过。失败和重跑日志、测试输出均在 [headless.zip](headless.zip) 内。

## 本批主项目验证结果

- dev.py build、build-release、verify-native-only、export-macos、export-macos-release 均退出 0。两档各 65 个包内场景通过，回调平衡，清理计数全零，未收录脚本源码。Debug UUID 为 1621F6FB-CEEB-3B7D-8E06-AE65D79D96F0，Release 为 F911D76A-0064-32E7-AA96-E08BF7F6529D。PCK 的 SHA-256 均为 c668bc60353b4889a283c2a8e2afed37c383a909275824850ce236a76305a5ab。两档通过本地签名、动态库架构、摘要及无 JVM 链接检查。
- 在保留首轮残留目录的同一缓存根目录逐项从头执行 [官方 C# 对照](csharp-reference.json)，退出 0。36 对探针、209 组专项通过，342 行相同，13 对探针有 30 行已知差异。部署库与构建库匹配并全程保持不变。归档核对了实际双语日志、产物摘要、试验库与构建输出的一致性。
- 本批为 Inspector 变更复跑以上验收，主回归和示例的[八步全量记录](../stable-4.8-main-ci/README.md)仍属历史版本。专项库由相同绑定源码加独立工具脚本生成，未替换主项目脚本。headless.zip 内 inputs.json 记录本批代码和测试输入摘要。
