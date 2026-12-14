# 4.8-stable · 悬停提示的归属与布局变化

2026-12-14，macOS arm64，Godot `6b1d9928d`。在角色装备栏等父子控件中，指针停在子控件上时，父控件更换提示必须立即生效。子控件取得同文案的自定义提示时应更换弹窗所有者，随后修改父控件不能销毁子提示。清空子提示恢复继承，主动隐藏不应留下父弹窗。折叠容器标题移到底部或随尺寸变化离开指针时，旧提示应消失。

| 路径 | 本次观测 |
|---|---|
| 官方普通版 Kotlin 与官方 .NET C#，无头 | 两端都保留旧父提示和已移走标题的提示。`--expect-stale` 仅用于复现这两项，退出 0 表示缺陷成立。 |
| 补丁前非激活窗口，Metal Mobile 独立线程 | 两端各 11 条断言失败，退出 1。见 windows.zip 的 before。 |
| 补丁后普通版与 .NET，无头 | 同一脚本去掉旧行为预期，父提示更新、标题清理及所有权路径均通过，退出 0。见 headless。 |
| 补丁后 Kotlin、C#、Debug 和 Release 应用 | Metal Mobile、Forward+ 和 OpenGL Compatibility，各跑 safe、separate。每组四端各抓取 5 张原生弹窗内容图，共 120 张，组内像素一致。双档导出及本地签名检查退出 0，应用经 LaunchServices 启动，驱动退出后核对清理。 |

窗口使用引擎内部注入，验收样本均未激活窗口，前台应用、系统指针位置不变。desktop-first 保留桌面状态变化而排除的早期尝试。未验证实体指针或系统合成后的遮挡。补丁仅用于可选构建，不改变官方二进制或工具锁。

## 复核

在仓库根目录执行以下命令。离线复核需要 Pillow。

```sh
e=logs/development/stable-4.8-control-hover
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/verify_control_hover.py "$e"
```

inputs.json 记录仓库起点、引擎与模板摘要。build.zip 保存四份 SCons 日志及组合补丁，三套源码工作目录的实际差异摘要均与组合补丁一致。使用干净的锁定引擎源码生成补丁，按 build.zip 中的目标构建后，用以下参数复测。变量分别指向源码、两种非激活编辑器、官方 .NET 应用、两种非激活模板及新日志目录。

```sh
set -e
python3 -B parity/metal_profile.py --editor-preview --interactions --local-device --button-shortcuts --control-hover "$ENGINE" "$OUT/combined.patch"
export GODOT_KOTLIN_WAIT_QUIET=1
for method in mobile forward_plus gl_compatibility; do
  for mode in separate safe; do
    python3 -B parity/macos_video_reference.py --case control-hover --engine "$EDITOR" --mono-engine "$MONO" --official-mono-app "$OFFICIAL_APP" --logs "$OUT/refs/$method-$mode/control-hover" --renderer "$method" --render-thread "$mode"
  done
done
python3 -B parity/macos_launchservices.py --debug-engine "$DEBUG" --release-engine "$RELEASE" --control-hover "$OUT/refs" --logs "$OUT/apps"
```

[全量无头回归](../stable-4.8-main-ci/README.md)为 12 月 13 日完成的八步记录。本次离线复核 130 个包内探针、36 个共享探针和 209 组对照，另复核旧提示翻译与 XR 双读者归档。上述历史运行不计入本次专项。

## 发布条件

preflight.log 显示有效签名身份为 0，公证配置检查退出 69，GitHub CLI 检查退出 1。正式发布仍需 Developer ID Application 证书及私钥、有效的 godot-kotlin 公证配置，以及私有仓库 Actions 读取授权。推送成功不能证明远端 Apple Silicon CI 已通过。
