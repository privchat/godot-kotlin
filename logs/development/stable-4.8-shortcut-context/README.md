# Godot 4.8-stable · 同键多面板的焦点和销毁

2026-12-14，Apple M3 Max，基线 00defa5a4。锁定 Godot 6b1d9928d。官方普通版和 .NET 版都能在无头环境中复现两个问题。真实后台窗口用同一源码提交的可选构建，对比修复前后的 Kotlin 和 C#。官方二进制及 Kotlin/Native 绑定未替换。

## 复现和判定

背包、技能和全局动作共用 F2。Kotlin 和 C# 分别通过各自的脚本绑定同一个 Shortcut，在 Viewport 内成对派发按下及释放。下表按背包、技能、全局的顺序列出实际 Button.pressed 累计次数。官方版的退出码 0 只表示复现了预期的旧行为。

|焦点或事件|官方版和修复前|修复后|
|---|---|---|
|背包子控件|1,0,0|1,0,0|
|技能面板自身|1,1,0|1,1,0|
|其他控件|1,1,1|1,1,1|
|释放技能面板，按钮仍存在|1,2,1|1,1,2|
|移除两个局部绑定，事件派发中将全局改为其他面板专用|1,2,2|1,1,2|
|切换焦点到该面板|1,2,3|1,1,3|
|显式清空上下文后回到背包|1,2,4|1,1,4|

SceneTree::_call_input_pause 延迟投递无上下文的快捷键。显式清空上下文和上下文已销毁时，getter 都返回空。旧逻辑在第二次投递时只检查对象存在，因此已失效或刚变为局部的动作也会触发。[可选修复](../../../patches/godot-4.8-stable/shortcut-context-lifetime.patch)在调用前重新核对节点移除记录、在树状态、处理开关及当前焦点作用域。没有改变键位、优先级和官方包。正式版仍需跟随上游复验。

## 证据和范围

- [构建与合成补丁](build.zip)及[制品摘要](inputs.json)。四份实际源码差异均与合成结果逐字节一致。构建参数沿用[上一次的四个目标](../stable-4.8-shortcut-routing/README.md#复跑)。
- [修复前后](comparison.zip)覆盖 Metal Mobile 和 Forward+ 共 8 个窗口。[焦点对照](pair.zip)及[原生提示回归](tooltip.zip)各覆盖两种 Metal 后端和 OpenGL Compatibility 的 safe、separate 两种线程模式，两种语言各六组。首次提示测试的三个窗口因桌面变化未通过，退出码均为 0，保留[首轮](first-tooltip.zip)并重新跑完全部组合。只有程序正常退出且未激活、桌面状态变化的样本可重试。
- [双档应用](apps.zip)由官方编辑器无头导出，采用同批本地模板，LaunchServices 在后台启动。按渲染模式核对原生提示图像及按键触发图像，另核对应用点击、拖放、七项回收、回调平衡、绑定身份和本地签名。计数条按每次 40 像素独立读回，应用画面按 960×540 全图与 C# 的 480×260 原图加背景逐像素比较。仅测试进程内事件，不操作系统指针。
- 本批复核[官方八阶段无头记录](../stable-4.8-main-ci/README.md)，包含两档各 65 个包内探针、36 个共享探针和 209 个对照组。本次针对可选引擎重新构建和导出，未重跑整个八阶段流程。

通过 32 个对照窗口和 26 个应用窗口，共核对 160 张快捷键画面和 96 张原生提示画面。双档各排除 429 份 Kotlin 源文件，PCK 摘要一致。验收样本均未激活窗口，前台与系统指针保持不变。

## 复跑

ENGINE 为锁定的引擎源码，OLD 为上批可选构建，P 为本批四份可选构建，MONO_APP 为锁定的官方 .NET 应用。

~~~sh
set -e
D=$(mktemp -d)
export GODOT_KOTLIN_WAIT_QUIET=1
python3 -B parity/metal_profile.py --editor-preview --interactions --local-device --button-shortcuts "$ENGINE" "$D/combined.patch"
python3 -B parity/shortcut-context/run.py --before "$OLD/ordinary" --before-mono "$OLD/mono" --after "$P/ordinary" --after-mono "$P/mono" --official-mono-app "$MONO_APP" --logs "$D/comparison"
python3 -B parity/shortcut-context/run.py --compatibility --engine "$P/ordinary" --mono "$P/mono" --official-mono-app "$MONO_APP" --logs "$D/pair"
python3 -B parity/shortcut-tooltip/run.py --threads --compatibility --engine "$P/ordinary" --mono "$P/mono" --official-mono-app "$MONO_APP" --logs "$D/tooltip"
python3 -B parity/macos_launchservices.py --debug-engine "$P/debug" --release-engine "$P/release" --shortcut-tooltip "$D/tooltip/result.json" --shortcut-context "$D/pair" --logs "$D/apps"
E=logs/development/stable-4.8-shortcut-context
(cd "$E" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/shortcut-context/verify.py "$E"
~~~

## 发布条件

[预检](preflight.log)得到 0 个有效签名身份，公证配置 godot-kotlin 查询退出 69，GitHub CLI 认证检查退出 1。正式分发仍需 Developer ID Application 证书及私钥、可用的公证配置和私有仓库 Actions 读取权限。本地签名和 SSH 推送均不能验证上述条件。
