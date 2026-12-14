# Godot 4.8-stable 合成器导出应用验收

2026-12-14，main 基线 0fa6bab30，macOS arm64，Apple M3 Max。官方普通版和官方 .NET 版 6b1d9928d 运行无头对照。真实窗口及验收应用采用[同一源码版本的非激活引擎和模板](../stable-4.8-shortcut-context/inputs.json)。应用通过 LaunchServices 启动。仅在验收副本增加入口，未替换正式发行模板或修改绑定。

## 结果

- 共享探针原先只按窗口类型判断是否跑 GPU，显式要求设备的无头调用也可能返回成功。现在检查实际 RenderingDevice。官方无头的五个场景均正常退出 0，要求设备时各退出 1。合成器两个分支均释放实例并清零清理计数。
- Metal Mobile、Forward+ 各跑 safe 和 separate。每组官方双语无头通过配置、零绘制与回收。后台 Kotlin 和 C# 窗口核对真实回调线程与附件。同组两份导出应用也从场景路由触发后透明回调，8 次退出 0。双档 PCK 相同，绑定 UUID 不同，签名完整性检查成功。
- 每次捕获 6 张 960×540 图。未挂载、停用、移除为蓝底中央 140×140 绿块，挂载、2× MSAA 已解析颜色层、重新启用为全红。共 48 张双语参考图和 48 张应用图。按 PNG 和原始像素摘要比较，并对 C# 和双档应用解码后逐像素核对。停用及移除后计数停止，重新启用后继续增长，释放后弱引用为空。
- [原始证据](windows.zip)中 refs 保留 6 份桌面状态变化的额外尝试，进程均未激活，未计入 96 帧。计入的窗口均未激活且前台应用与指针位置不变。两个基础应用窗口还验证了单击、拖放和清理。
- 复核[八步全量回归](../stable-4.8-main-ci/README.md)与[上一轮官方双档及 Native 门禁](../stable-4.8-xr-thread/README.md)归档。本轮新执行上述专项。

## 复验

P 指向上述非激活引擎目录，MONO_APP 指向官方 .NET 应用，D 指向空的输出目录。

~~~sh
export GODOT_KOTLIN_WAIT_QUIET=1
python3 -B parity/check_render_router.py --logs "$D/router"
for method in mobile forward_plus; do
  for mode in separate safe; do
    python3 -B parity/macos_video_reference.py --case compositor-callback --engine "$P/ordinary" --mono-engine "$P/mono" --official-mono-app "$MONO_APP" --logs "$D/refs/$method-$mode/compositor-callback" --renderer "$method" --render-thread "$mode"
  done
done
python3 -B parity/macos_launchservices.py --debug-engine "$P/debug" --release-engine "$P/release" --compositor "$D/refs" --logs "$D/apps"
E=logs/development/stable-4.8-compositor-products
(cd "$E" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/verify_compositor_products.py "$E"
~~~

## 发布限制

[本机预检](preflight.log)显示有效签名身份为 0，公证配置 godot-kotlin 查询退出 69，GitHub CLI 认证检查退出 1。正式签名需要 Developer ID Application 证书和对应私钥，公证需要有效的公证凭据，远端 CI 核对需要私有仓库 Actions 读取权限。未验证正式签名公证后的应用或远端 CI。
