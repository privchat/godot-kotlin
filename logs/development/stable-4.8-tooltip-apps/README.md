# Godot 4.8-stable 运行时 Control 悬停提示

2026-12-14，main 基线 5aeffd39b，macOS arm64，Apple M3 Max。官方普通版和 .NET 版 6b1d9928d 做无头对照。窗口和导出应用使用[同源非激活构建](../stable-4.8-shortcut-context/inputs.json)。验收场景仅写入打包副本。

## 判据与结果

- 之前在两个不同位置比较译文和禁用翻译的图，移动本身就能改变画面。保留两个区域的选择测试，新增同一局部坐标 (10, 10) 按法语、英语、法语分别重新悬停，三次均允许翻译。核对标签原文、显示字符数、回调次数、移出销毁和局部坐标。没有测已打开弹窗内原地切换语言。
- 6 组普通版和 .NET 版无头对照通过。官方无头场景路由另测 6 个场景，正常调用均退出 0，强制要求 RenderingDevice 均退出 1，清理计数为零。
- Metal Mobile、Forward+、OpenGL Compatibility 各跑 safe 和 separate。Kotlin 与 C# 参考窗口 12 次、LaunchServices 启动的 Debug 和 Release 提示窗口 12 次，各保存自定义提示、法语翻译、禁用翻译、英语原文和恢复法语 5 帧。每组四方 PNG 和原始像素摘要一致。解码核对 120 帧，同一点语言变化的 RGB 差异矩形按左闭右开计，Metal 为 (11,10) 至 (70,19)，OpenGL 为 (12,10) 至 (70,19)。恢复帧与首张法语帧逐像素相同。
- 两档应用另各验一个基础鼠标场景，PCK 相同，绑定 UUID 不同，各排除 429 份 Kotlin 源文件。26 次计入验收的窗口均未激活且前台应用与指针位置不变。[原始记录](windows.zip)另保留 3 次桌面状态变化的参考尝试，均未激活。只用进程内事件，未测实体鼠标。
- 本次复核[八步全量归档](../stable-4.8-main-ci/README.md)的 36 个共享探针与 209 组对照，以及[最近官方双档导出](../stable-4.8-worker-debug/README.md)的 130 个包内探针与 9 类 JVM 拒绝。以上全量数据沿用各自基线，本轮重新执行的是悬停专项与场景路由。

## 复验

P 指向上述非激活引擎目录，MONO_APP 指向官方 .NET 应用，D 指向空的输出目录。

~~~sh
export GODOT_KOTLIN_WAIT_QUIET=1
python3 -B parity/check_render_router.py --logs "$D/router"
for method in mobile forward_plus gl_compatibility; do
  for mode in separate safe; do
    python3 -B parity/macos_video_reference.py --case tooltip --engine "$P/ordinary" --mono-engine "$P/mono" --official-mono-app "$MONO_APP" --logs "$D/refs/$method-$mode/tooltip" --renderer "$method" --render-thread "$mode"
  done
done
python3 -B parity/macos_launchservices.py --debug-engine "$P/debug" --release-engine "$P/release" --control-tooltip "$D/refs" --logs "$D/apps"
E=logs/development/stable-4.8-tooltip-apps
(cd "$E" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/verify_tooltip_products.py "$E"
~~~

## 发布限制

[本机预检](preflight.log)显示有效签名身份为 0，公证配置 godot-kotlin 查询退出 69，GitHub CLI 认证检查退出 1。正式签名需要 Developer ID Application 证书和对应私钥，公证需要有效的公证凭据，远端 CI 核对需要私有仓库 Actions 读取权限。未验证正式签名公证后的应用或远端 CI。
