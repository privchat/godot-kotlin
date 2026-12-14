# Godot 4.8-stable · XR 变速着色的线程与资源回收

2026-12-14，macOS arm64，Apple M3 Max，基线 99dce5c57。官方普通版和 .NET 版使用锁定的 6b1d9928d。窗口和专项应用使用[同一提交的后台引擎与模板](../stable-4.8-shortcut-context/inputs.json)，只在 Metal Mobile 验证原生 rasterization rate map。

## 变更

此前仅接受 safe 模式。测试脚本在主线程调用全局 RenderingDevice，并对每次给出的格式、RID 和计数逐个赋值。若直接开启独立线程，渲染回调就可能读取正在修改的状态。Kotlin 用 AtomicReference 发布一份新的配置，每份独立保存原子计数和调用线程。C# 用 Volatile 和 Interlocked 执行同样的操作。首轮生成的调试访问器暴露了实验性原子类型，编译拒绝。将原子字段置于内部状态类后通过，未关闭调试器生成或扩大编译器 opt-in 范围。

共享驱动通过 RenderingServer.call_on_render_thread 在设备线程导入和释放两张原生图。切换配置前用 force_sync 等待上一轮绘制，避免两次独立回调跨越配置切换。原子读写本身不保证两个回调属于同一次绘制。手动切换只发生在测试驱动的帧边界，未验证任意线程并发替换。

|阶段|格式查询|纹理交付|画面|
|---|---|---|---|
|关闭 VRS|无|无|基准|
|格式不符|有|无|基准|
|全密度|有|有|基准|
|半密度|有|有|条纹改变|
|空 RID|有|有|基准|
|解除主接口|无|无|基准|

对有回调的每一步逐项比较分配线程与调用线程。同一配置只要出现第二条线程就记录失败。无回调时要求线程记录仍为零。两种语言均检查设备线程释放、RID 失效、恢复原 XR 接口和弱引用释放。官方无头仅验证注册、无设备时不派发和清理。模拟 XR 接口运行在真实 Metal 设备上，未使用头显。

## 本轮结果

[窗口记录](windows.zip)包括 Kotlin 与 C# 的官方无头、非激活窗口、Debug 和 Release 专项模板实跑及路由拒绝日志。四种 GPU 运行主体各跑两种模式，六个阶段共 48 张 PNG 及 RGBA 一致。safe 记录 main=1、allocate=1、release=1，separate 记录 main=1、allocate=5、release=5。编号来自本次运行，验收比较线程关系。另核对两档应用的点击与拖放。

[构建及官方导出](products.zip)保留首次编译错误与修复后的双档日志。官方模板各 65 个场景通过，同批 PCK 一致，均排除 429 份 Kotlin 源文件。两种模板使用相同的对应档位绑定。缺库反例由日志识别，不能只凭编辑器退出码判断。九种 JVM 回归被拒绝，恢复后门禁通过，双档均未链接 JVM。

## 复跑

P 指向上述四份后台引擎及模板，MONO_APP 指向官方 .NET 应用。D 为新的临时目录。测试窗口不请求激活，不产生系统输入。

~~~sh
set -e
D=$(mktemp -d)
export GODOT_KOTLIN_WAIT_QUIET=1
python3 -Bu dev.py build-release
python3 -B parity/check_render_router.py --logs "$D/router"
for mode in safe separate; do
  python3 -B parity/macos_video_reference.py --case xr-vrs-metal --engine "$P/ordinary" --mono-engine "$P/mono" --official-mono-app "$MONO_APP" --logs "$D/refs/mobile-$mode/xr-vrs-metal" --renderer mobile --render-thread "$mode"
done
python3 -B parity/macos_launchservices.py --debug-engine "$P/debug" --release-engine "$P/release" --xr-rate-map "$D/refs" --logs "$D/apps"
python3 -B -c 'import dev; dev.export_macos(); dev.export_macos(release=True)'
python3 -B -c 'import dev; dev.verify_native_only()'
E=logs/development/stable-4.8-xr-thread
(cd "$E" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/verify_xr_threads.py "$E"
~~~

## 发布条件

[预检](preflight.log)显示有效签名身份 0，公证配置 godot-kotlin 查询退出 69，GitHub CLI 认证检查退出 1。正式发布仍需 Developer ID Application 证书和私钥、公证配置及私有仓库 Actions 读取权限。Vulkan attachment 与真机 XR 需要相应设备。未重跑八阶段全量 CI。
