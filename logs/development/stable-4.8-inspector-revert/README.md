# 4.8-stable · Inspector 还原与整数存档

2026-12-14，macOS arm64。基于 main 的 dfa363d92。两端使用 ExportScalarStore、同一入口和数值。官方普通版和 .NET 版均为 6b1d9928d，检查版本及签名后以无头编辑器打开普通场景。通过原生 EditorProperty.emit_changed 送入整数，验证脚本默认值、撤销和重做。保存为独立 tscn 后，另起游戏进程同时核对 Object.get 和脚本字段读数。此路径可以送入超出控件常规选项的值，未声称能用键盘或下拉菜单选入所有非法值。

| 属性 | 存入场景 | C# 新实例 | Kotlin 新实例 | Kotlin 编辑器 | 修正后两端 |
|---|---:|---|---|---|---|
| lives，Int | 4294967296 | 0 | 3，默认值 | 警告 | −2147483648 |
| stance，脚本枚举 | 3 | 3 | 1，GUARD | 警告 | 2，CHARGE |
| speed，提示 0 到 100 | 101 | 101 | 101 | 无警告 | 100 |
| count，Long | 4294967296 | 4294967296 | 4294967296 | 无警告 | 4294967296 |

新旧插件均以本轮绑定复测。旧插件缺少两条越界提示，新版从生成表读取可写范围，保留原生编辑控件和历史。警告随撤销或修正消失，重做后恢复。保存仍可进行。运行时两次非法写入被拒，销毁后存活实例为零。另核对 Byte、Short、UInt、ULong 编译表查询，未将其计作逐类型的窗口操作。既有对象列表提示在两端各复测 20 个无头状态和 8 条读回。

## 窗口与无头边界

两端无头各 20 个编辑状态和 8 条运行时读回。另用同源被动窗口版在 Apple M3 Max 上经 Metal 各核对 36 个状态。进程内事件点击属性行的真实还原图标，检查默认值、撤销和重做，再全部还原保存。两份 reverted.tscn 均无四个属性的覆盖行。两次 C# 采样因前台应用变化排除，最终双语观察均未激活、前台不变、指针不变。未覆盖实体输入、继承场景和工具脚本。Inspector 还原和运行时 property_can_revert 属于不同入口。

[编辑器日志、场景和截帧](inspector.zip)中 prior 使用旧插件，current 为最终驱动，slots 为列表回归。attempts 保留初轮读回脚本类型推断错误及补测还原后保存前的中间轮。脚本错误时进程仍可能退出 0，验收还要求完整轨迹并拒绝错误日志。

![Int 越界警告](lives.png)

![枚举越界警告](stance.png)

## 发布条件

本机预检有效签名身份为 0，notarytool 使用 godot-kotlin 配置查询退出 69，gh auth status 退出 1。Developer ID 签名、公证与 Apple Silicon 远端 Actions 结果尚未核验。需要相应身份、公证配置和有仓库 Actions 读取权限的认证。临时签名与 Git 推送不满足这些条件。

## 同批回归

Debug、Release 均重新构建并部署。[官方 C# 对照](csharp-reference.json)退出 0，36 个共享探针、209 组专项通过。342 行相同，13 个探针各有已审查的差异，合计 30 行。Kotlin/Native 依赖检查通过。双档导出各 65 个包内场景退出 0，回调平衡、清理计数为零、没有打包 Kotlin 脚本源码。严格签名检查、库依赖和摘要均已核对。Debug 库 UUID 为 F7A21377-525C-33FF-B4A9-B4A499DEE8D7，Release 为 48807948-1804-34E2-94C2-1CA4F9EEA2FB，PCK 摘要一致。

[同批日志](headless.zip)包含构建与部署、共享探针对照、导出及当前输入摘要。[连续八步无头 CI](../stable-4.8-main-ci/README.md)是此前基线，本次重新核对了其归档，未在 Inspector 改动后重跑八步中的完整主回归及示例。

从项目主目录离线复核，或指定签名通过的官方 .NET 编辑器复跑无头专项。窗口复跑另传同源被动编辑器的 --engine 和 --mono 路径。

```sh
e=logs/development/stable-4.8-inspector-revert
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/inspector-revert/verify.py "$e"
python3 -B parity/inspector-revert/run.py --official-mono-app "$mono_app" --logs "$(mktemp -d)/results"
```
