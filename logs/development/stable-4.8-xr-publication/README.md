# 4.8-stable · XR 格式和纹理的并发交付

2026-12-14，main 基线 1442bc7e8，macOS arm64，Apple M3 Max。锁定引擎 6b1d9928d。官方普通版和 .NET 版运行无头对照。真实 Metal Mobile 使用[同源非激活引擎及模板](../stable-4.8-shortcut-context/inputs.json)，通过模拟 XR 主接口向真实设备交付原生 rate map。

## 问题和修复

Forward Mobile 在 `servers/rendering/renderer_rd/forward_mobile/render_forward_mobile.cpp` 的 get_vrs_texture 中先查询格式，匹配后才索取 RID。原来的 Kotlin 与 C# 示例在两次回调中分别读取最新配置。即使每次都读取一个完整的原子快照，第二次也可能拿到未经格式检查的新纹理。

现在由同一个渲染读者在格式查询时保存快照，在索取纹理时取出并清空。被拒绝的查询没有交付回调，由下一次查询覆盖。一次绘制可发生多组查询，保证范围是每一对回调。资源所有者仍需保留旧 RID，等待视口移除、渲染同步后才能释放。测试没有让工作线程调用 Godot，也没有在使用期间销毁纹理。

## 如何区分正确和错误

1. 先提供有效半密度图。在格式回调取得快照后，让独立线程发布不匹配的格式和全密度图，等待线程结束才返回原格式。Kotlin/Native 仅在探针显式请求时启动 Worker，C# 使用 Thread。常规配置更新不创建线程。
2. 原快照应收到一次交付。新快照应收到格式查询、零次交付。稳定画面恢复基准。再提供有效的半密度图，画面应恢复到之前的半密度条纹。
3. 负对照只在临时 C# 输入副本还原一次读取。归档 negative.patch 标出改动。独立渲染线程下出现 paired=0、declined_calls=1，进程退出 1。八张稳定帧与正确版本逐字节相同，说明只检查最终画面会漏报。
4. 首轮 Debug 编译被 Kotlin/Native 拒绝。调试插桩使 Worker.execute 的匿名任务捕获了外层局部值。改用文件级无绑定函数引用，保留插桩。普通多行 Worker 任务的自动插桩问题仍需单独解决。

## 窗口结果

[窗口、无头路由及负对照](windows.zip)中，正常组的 Kotlin 和 C# 窗口以及 Debug 和 Release 应用都在 safe 和 separate 模式各捕获 8 个状态，共 64 帧。每组的图像和回调均一致。主线程模式的设备工作与主线程同号，独立模式在另一线程分配、回调和释放。每个正常组均报告 paired=1、declined_calls=0、queried=true、fallback=true。一次 Kotlin 窗口采样检测到指针位置变化，保留在 desktop-change 目录，未计入通过帧。最终计入的窗口均未激活，前台应用与指针位置不变。

负对照在临时目录执行。复制 parity/csharp-reference 下的项目文件、project.godot、scripts/BuildProfileLifetime.cs 和 scripts/XrRateMapReference.cs，仅在副本的 _GetVrsTexture 中将读取快照的一行替换为 `var offer = Volatile.Read(ref current);`。使用下方 separate 命令的参数，将入口换为 `PYTHONPATH=parity python3 -B -c 'import sys,macos_video_reference as m;m.SOURCE=m.Path(sys.argv.pop(1));sys.exit(m.main())' "$D/negative-src"`，日志目录换到 "$D/negative"。两份官方无头对照及 Kotlin 窗口通过，C# 窗口应退出 1。

## 官方模板与 Kotlin/Native

[构建、导出及门禁日志](products.zip)包含首次编译失败与修复后的双档日志。官方 Debug 和 Release 分别通过 65 个包内场景，排除 429 份 Kotlin 源文件，两包的 PCK SHA-256 均为 `2684e1a95186de1926acf918143a19d336b8ec13c2374585cbda54facc0c25e8`。绑定 UUID 分别为 `3AF4C756-4F6B-333B-B80D-0D36110C47E4` 与 `6EE3FB52-D4D2-3652-861C-8A605029318A`，与后台模板对应档一致。缺少绑定库时导出进程仍退出 0，日志校验识别了加载失败。9 个 JVM 输入均被拒绝，还原后门禁通过，双档均未链接 JVM。

## 复验步骤

P 指向非激活引擎目录，MONO_APP 指向官方 .NET 应用，D 指向空目录。专用导出使用后台模板，官方导出另行运行。

~~~sh
set -e
export GODOT_KOTLIN_WAIT_QUIET=1
python3 -Bu dev.py build-release
python3 -B parity/check_render_router.py --logs "$D/router"
for mode in separate safe; do
  python3 -B parity/macos_video_reference.py --case xr-vrs-metal --engine "$P/ordinary" --mono-engine "$P/mono" --official-mono-app "$MONO_APP" --logs "$D/refs/mobile-$mode/xr-vrs-metal" --renderer mobile --render-thread "$mode"
done
python3 -B parity/macos_launchservices.py --debug-engine "$P/debug" --release-engine "$P/release" --xr-rate-map "$D/refs" --logs "$D/apps"
python3 -Bu -c 'import dev; dev.export_macos(); dev.export_macos(release=True)'
python3 -Bu -c 'import dev; dev.verify_native_only()'
E=logs/development/stable-4.8-xr-publication
(cd "$E" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/verify_xr_threads.py "$E"
~~~

## 范围与发布条件

[本机预检](preflight.log)显示有效签名身份 0，公证配置 godot-kotlin 查询退出 69，GitHub CLI 认证检查退出 1。正式发布需要 Developer ID Application 证书和私钥、有效公证配置及私有仓库 Actions 读取权限。Vulkan attachment 和真机 XR 仍待设备验证。未重跑八阶段全量 CI。
