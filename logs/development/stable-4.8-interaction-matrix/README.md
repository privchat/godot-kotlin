# Godot 4.8-stable · 四项交互跨渲染器验收

2026-12-14，macOS Apple M3 Max，main 基线 58bb552db，Godot 6b1d9928d。本批扩展验收驱动，未改运行库。[结果和输入摘要](result.json) 内两档绑定的 UUID 和部署 SHA-256 已逐一核对[上一轮无头导出](../stable-4.8-inspector-single/headless.zip)。两档应用各排除 429 份 Kotlin 源文件，PCK 同为 1,390,300 字节且摘要相同。本轮没有重跑完整八步 CI。

| 归档 | 五个观察点 |
|---|---|
| [触控](touch-resize.zip) | 双指按下、缩放交叉拖动、取消、编号复用、释放，核对每个目标的事件序列和色块落点 |
| [资源与节点数组](slot-roundtrip.zip) | 初始、文本重载、重排、二进制重载、清空，核对空槽、重复引用、字号和节点身份 |
| [方法回调](method-callback.zip) | 单个、两个、另一个、全部断开、单次连接，两路累计值依次为 (10,0)、(20,10)、(20,20)、(20,20)、(30,20) |
| [脚本换绑](script-rebind.zip) | 派生实例、重复访问、错型、换绑、释放。无头用信号，窗口用进程内按钮点击，检查释放后无法再调用 |
| [Debug 和 Release](apps.zip) | 两档均通过 LaunchServices 启动、输入、回调、逐帧比较及退出清理 |

官方普通版及 .NET 版无头共 8 次，逐项核对行为和退出码。窗口用同源码后台引擎和模板。Metal Mobile、Metal Forward+、OpenGL Compatibility 各跑 safe 和 separate。双语 48 个窗口，双档应用 48 个场景窗口，另有两个启动拖放冒烟。计入的 98 次均未激活、前台和指针未变且退出 0。另有 2 次前台变化和 2 次指针变化，排除后重跑。仅使用应用内事件，实体多点输入仍待设备验证。

每项 120 张图，共 480 张。以同一渲染器和线程的 C# 480×260 原图对照 Kotlin，应用按左上角 1:1 放置并用右下背景色扩至 960×540，逐字节核对。首次离线检查发现触控背景在 OpenGL 为 76，Metal 为 77，改为按后端分别精确校验。OpenGL 额外核对 RGBA 的不透明通道。离线复查需 Python 3.10+ 和 Pillow，在仓库根目录运行以下命令。

~~~sh
(cd logs/development/stable-4.8-interaction-matrix && shasum -a 256 -c SHA256SUMS)
python3 -B parity/verify_interaction_matrix.py logs/development/stable-4.8-interaction-matrix
~~~

重跑需部署与摘要匹配的两档库，p 指向专用不激活窗口的四份被动引擎，t 指向官方工具目录，d 指向空日志目录。仅在桌面空闲时执行。不可替换为普通前台模板。

~~~sh
set -e
for suite in touch-resize slot-roundtrip method-callback script-rebind; do
  python3 -B "parity/$suite/run.py" --compatibility --engine "$p/ordinary" --mono "$p/mono" --official-mono-app "$t/csharp/editor/Godot_mono.app" --logs "$d/$suite"
  (cd "$d/$suite" && zip -qr evidence.zip .)
done
GODOT_KOTLIN_WAIT_QUIET=1 python3 -B parity/macos_launchservices.py --debug-engine "$p/debug" --release-engine "$p/release" --touch-resize "$d/touch-resize" --slot-roundtrip "$d/slot-roundtrip" --method-callback "$d/method-callback" --script-rebind "$d/script-rebind" --logs "$d/apps"
~~~

[发布预检](preflight.log) 发现 0 个有效代码签名身份，godot-kotlin 公证配置查询退出 69，gh auth status 退出 1。正式分发仍需 Developer ID Application 证书及私钥、可用公证配置和正式包启动记录。远端 CI 仍需可读取 Actions 的授权或对应提交的运行报告。未执行正式签名、公证或远端 CI 核销。
