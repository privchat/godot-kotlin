# Godot 4.8-stable · 文本编辑框的词语提示

2026-12-14，macOS arm64，Godot 6b1d9928d，项目基线 0cda3cfb9。修改仅用于[可选引擎补丁](../../../patches/godot-4.8-stable/text-edit-word-tooltip.patch)。官方二进制与 tools.lock.json 未变。

## 实际影响

在游戏内技能编辑器使用 CodeEdit 时，鼠标停在同一位置，将 Fireball 改为 Blizzard 后旧提示会继续显示。滚动到 Frostbolt 后甚至会沿用原词。补丁在改词、整段替换、清空、滚动和更换提示函数后，延迟到当前编辑操作结束再请求视口重新命中。只刷新已经显示的提示，不为没有弹窗的控件主动开窗。

[共用驱动](../../../parity/word-hover/probe.gd)用 GDScript 向 CodeEdit 注册词语回调，通过 Control 的公开 get_tooltip 取得 Kotlin 或 C# 虚方法返回的文本。检查活动弹窗标签、被替换的实例、清空和控件释放，以及未再次移动时不会自行弹窗。此用例验证运行时控件，不涵盖 IDE 符号解析或编辑器调试悬浮值。

| 对照 | 观测 |
|---|---|
| 官方普通版和 .NET 无头 | 两端首次编辑均保留旧词。仅这两路传入 --expect-stale，退出 0 表示成功复现。 |
| 上轮可选引擎，无头 | before 两端各 8 项失败，退出 1。横向滚动另测 TextEdit 和 CodeEdit，各残留一次，退出 1。 |
| 初版补丁，Metal Mobile 独立线程 | first 两端各 1 项失败，退出 1。绑定参数由 Spell 改为 Skill 没有生效。锁定源码 core/variant/callable_bind.cpp 的 _equal_func 只比原回调与绑定参数数量。最终版保留原始赋值语义，不按相等性跳过替换。 |
| 最终补丁，无头 | headless 两端各 0 项失败，横向滚动 6 次命中均正确。包括滚动后立即释放及同帧多次滚动。 |
| 最终补丁，原生窗口 | Metal Mobile、Forward+、OpenGL Compatibility 分别运行 safe 和 separate。Kotlin、C# 和经 LaunchServices 启动的 Debug、Release 应用各采集改词前、改词后、纵向滚动、改绑、全文替换五帧，共 120 张。每组四端图像一致。 |

所有计入结果的窗口均未激活，系统指针和前台应用在观察期间保持不变。discarded 以及 desktop-change 目录保留因桌面活动而排除的尝试。输入为进程内事件，抓取的是弹窗纹理，不代表实体鼠标或系统合成遮挡验收。

## 复核与重跑

```sh
e=logs/development/stable-4.8-word-hover
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/verify_control_hover.py "$e" --word-hover
python3 -B parity/metal_profile.py --editor-preview --interactions --local-device --button-shortcuts --control-hover --word-hover "$ENGINE" "$OUT/combined.patch"
```

将 combined.patch 应用到锁定的 Godot 源码。build.zip 中含合成补丁与四份 SCons 日志，inputs.json 记录三个源目录的 Git 差异摘要与四个二进制摘要。按源码目录分别构建普通编辑器、开启 module_mono_enabled 的编辑器以及 template_debug 和 template_release。使用 BUILD_NAME=kotlin_passive、platform=macos、arch=arm64、metal=yes、vulkan=no、optimize=none、debug_symbols=no、scu_build=yes、scu_limit=12。仅使用支持非激活窗口的构建运行下列命令。

```sh
set -e
export GODOT_KOTLIN_WAIT_QUIET=1 GODOT_KOTLIN_LONG_QUIET=1
for method in mobile forward_plus gl_compatibility; do
  for mode in separate safe; do
    python3 -B parity/macos_video_reference.py --case word-hover --engine "$EDITOR" --mono-engine "$MONO" --official-mono-app "$OFFICIAL_APP" --logs "$OUT/refs/$method-$mode/word-hover" --renderer "$method" --render-thread "$mode"
  done
done
python3 -B parity/macos_launchservices.py --debug-engine "$DEBUG" --release-engine "$RELEASE" --word-hover "$OUT/refs" --logs "$OUT/apps"
"$EDITOR" --headless --path test-project --audio-driver Dummy --quit-after 1500 --script "$PWD/parity/word-hover/horizontal.gd"
```

[全量无头记录](../stable-4.8-main-ci/README.md)属于 12 月 13 日。此次另行离线核对 8 步、130 个包内用例、36 个共享探针和 209 组对照。未将历史运行计入本轮实跑。

## 发布条件

preflight.log 记录本机有效签名身份 0 个，公证历史查询退出 69，GitHub CLI 认证检查退出 1。双档仅作本地签名验收。正式签名需要 Developer ID Application 证书和私钥，公证需要有效的 godot-kotlin 配置。核验远端 Apple Silicon CI 还需要私有仓库 Actions 读取授权。
