# Godot 4.8-stable · 单个自定义还原钩子

2026-12-14，macOS arm64，基线 7a46e8563。复用 [工具脚本还原场景](../stable-4.8-inspector-tool/README.md)。分别构建只实现一个回调的 Kotlin @Tool 和 C# [Tool] 脚本，测试继承根 Derived 和场内实例 Unit。父场景 lives 为 12、stance 为 CHARGE，子场景原有值是 27 和 IDLE，脚本初值是 3 和 GUARD。场景中独立的 speed 覆盖 41 和 42 必须保留。

| 实现 | 修复前点击原生按钮 | 修复后双语实测 | 修改父场景再开游戏 |
|---|---|---|---|
| [仅提供值](before-getter.zip) | Kotlin 取 17、GUARD，两节点点击与重做共错 8 次 | [12、CHARGE](after-getter.zip) | 19、IDLE |
| [仅判断 lives 可还原](before-predicate.zip) | Kotlin 取初值 3，两节点点击与重做共错 4 次 | [0、CHARGE](after-predicate.zip) | 0、IDLE |

Godot 的 EditorPropertyRevert 先询问 property_can_revert。只有取值钩子时，编辑器直接查询仍可取得 17，但两种语言都报告不可自定义还原，点击使用场景值，保存时删除这两个覆盖。

只有判断钩子时，C# 对 lives 返回空 Variant，整数 setter 写入 0。Kotlin 在编辑器对没有提示的整数属性直接提供类型化的 0，不改变通常的 NIL 赋值拒绝规则。两端都保存 lives = 0，撤销能回到 27。C# 仍显示还原图标，Kotlin 的当前值与还原值相等，图标消失。对 predicate 拒绝的 stance，直接查询 Kotlin 返回 1、C# 返回空，点击仍走父场景。枚举、带提示的整数和其他类型没有新增归零规则。游戏进程默认查询语义保持原样。建议配对实现两个钩子。

## 复验方式

从仓库根目录运行。out 是全新的临时输出根目录，mono_app 是官方 .NET 应用，ordinary 和 mono 为带后台窗口保护的同源编辑器。窗口参数沿用 [被动窗口约束](../stable-4.8-passive-desktop/README.md)。不要将未加保护的应用用于窗口驱动。

```sh
u=parity/inspector-revert
for hook in getter predicate; do
  python3 -B "$u/build_tool.py" "$out/fixture-$hook" --single "$hook" &&
  python3 -B "$u/run.py" --official-mono-app "$mono_app" --mono "$mono" \
    --engine "$ordinary" --logs "$out/logs-$hook" --tool-fixture "$out/fixture-$hook" || exit 1
done
python3 -B "$u/verify_single.py" logs/development/stable-4.8-inspector-single
```

官方普通版和 .NET 版 6b1d9928d 无头编辑器通过属性行写入目标值，验证保存与重载。该路径在修复前也通过，无法发现原生按钮取值问题。可选同源被动 Metal 编辑器通过进程内事件点击原生图标。图标比较只核对属性行指定区域的亮像素掩码，不能代替整窗视觉检查。两条路径均用官方游戏进程读回两版父文件。

## 发布条件

本机签名身份检查返回 0 个有效身份，godot-kotlin 公证配置查询退出 69，GitHub CLI 认证检查退出 1。尚需 Developer ID Application 签名身份、有效公证配置和私有仓库 Actions 读取权限。SSH 推送不证明远端 CI 通过。

## 回归范围

四种工具脚本组合与非工具脚本占位实例合计 560 个编辑状态、80 张 Metal 属性行截图、240 条游戏读回。无钩子见 [plain.zip](plain.zip)，配对钩子见 [both.zip](both.zip)，占位实例见 [roundinherit.zip](roundinherit.zip)。配对钩子第一次启动时输出目录已存在，驱动在启动编辑器前中止。改用新的日志目录后，首轮窗口期间监测到桌面状态变化，保留在 [builds.zip](builds.zip) 的 desktop-change 目录，整轮不计通过。桌面空闲后重跑，两种语言均未激活窗口，前台应用与指针位置保持不变。普通非继承场景另验每种语言 20 个无头、36 个窗口和 8 个读回状态。没有模拟系统层鼠标，也未验收实体键鼠。

## 最终产物与对照

[首轮记录](builds.zip)的 first 目录保留第一次对照。虽然进程退出 0 且首尾相同，部署库 b6684b3d 与构建库 90677d4e 不一致，离线复核判失败。本次 build-release 前置部署 Debug，后续构建再次链接了 Debug。原生门禁及导出时重新部署，最终以 Debug 导出输入为准。主项目占位实例和普通场景、官方对照全部重跑。期间另一次窗口检查因桌面状态变化未计入，见 desktop-inherit。所有接纳的窗口日志均显示未激活、前台与指针未变化。

- [最终官方对照](csharp-reference.json)退出 0。部署与构建及普通场景、占位实例、Debug 导出输入均为 `90677d4e08e90b15b95e6e9ba95d70f311a99ef62cd8cc81324a16539b89e95e`。36 对探针、209 组专项通过。342 行相同，13 个探针共 30 行已知差异。
- [原生门禁、导出、输入文件摘要与原始轨迹](headless.zip)包含 dev.py verify-native-only、export-macos、export-macos-release 的输出及产物核对。两档各 65 个包内场景退出 0，回调平衡，清理计数归零。Debug UUID 为 1FD29B51-A7A3-38AB-B6AA-DF239BCC0920，Release UUID 为 78034572-273A-3015-86A3-6AD2763426AC。PCK SHA-256 均为 `c668bc60353b4889a283c2a8e2afed37c383a909275824850ce236a76305a5ab`。临时签名与原生链接已核对。
- 本次针对 Inspector 改动重跑上述各组。此前[完整八步无头 CI](../stable-4.8-main-ci/README.md)的主回归和示例结果属于原提交，未计入本次复跑。
