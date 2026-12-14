# 4.8-stable · XR 纹理查询按读者隔离

2026-12-14，main 基线 efe94dc79，macOS Apple Silicon。官方普通版和 .NET 版 6b1d9928d 只承担无头对照。非激活窗口和导出测试模板使用[同源构建](../stable-4.8-shortcut-context/inputs.json)。模拟 XR 接口向真实 Metal Mobile 交付原生 rate map。

## 修复和适用范围

原实现对每个 XR 接口仅保留一个待交付快照。单独的原子读写能保证一个快照内的格式和 RID 一致，无法保证另一个读者不会替换或取走这个快照。

- [Kotlin 示例](../../../binding/src/scripts/kotlin/kotlin_xr_rate_map.kt)用 Worker ID 区分读者，通过原子比较交换更新不可变映射。每次格式查询只覆盖本读者上一次被拒绝的请求，交付只移除自身记录。[C# 参考](../../../parity/csharp-reference/scripts/XrRateMapReference.cs)用托管线程 ID 和并发字典实现相同规则。两者都不跨回调持锁。
- [共享驱动](../../../parity/xr-vrs-metal/probe.gd)让真实渲染读者取得半密度图的格式，在返回前等待另一个线程。第二读者先查询，发布不兼容格式，再查询并取走自己的快照。此时只应留下原读者的快照。真实渲染器必须拿到原来的半密度图，随后拒绝不兼容配置。
- 第二读者使用同一状态对象，不在工作线程调用 Godot 或操作 GPU。这里检验的是两个未完成请求交错时的归属。格式查询和交付必须在同一线程，单线程内只保留最后一次查询。未交付的拒绝项由该读者下次查询替换或随实例释放。尚未覆盖多个 GPU 消费者并行绘制、读者退出前主动撤销、跨线程交付或无同步释放。

## 实跑结果

- 两种线程模式下，Kotlin 和 C# 参考窗口以及 LaunchServices 启动的 Debug、Release 应用均报告 isolated=true、handoffs=1、declined_calls=0。每次连续替换八张原生纹理并核对旧 RID 失效，8 个正常渲染进程各 16 帧，共 128 帧一致。后台模板另测两个基础交互窗口。9 次桌面状态变化的尝试单列，未计入通过数。全部窗口均未激活，计入验收的进程前台应用与指针位置不变。
- 官方双语无头运行验证注册、无渲染派发及释放。六个无头路由均正常退出 0，要求设备时退出 1，清理计数归零。另用[官方模板导出并重跑双档](products.zip)，每档 65 个包内探针全部通过，未打入 429 个 Kotlin 源文件。两包 PCK SHA-256 均为 2684e1a95186de1926acf918143a19d336b8ec13c2374585cbda54facc0c25e8，绑定 UUID 分别为 AD622300-267B-34DC-8736-5DC969B6324A 和 B5431E7C-647A-3686-A841-58EFF3261426。应用与官方模板测试使用对应的同一组绑定。
- Kotlin/Native 的三种 Worker 任务编译及 IR 检查通过，直接捕获外部值仍被拒绝。九类 JVM 输入均被拒绝，恢复后通过，未链接 JVM。[此前 8 步全量记录](../stable-4.8-main-ci/README.md)已离线复核。本轮只重跑以上构建、专项、导出和门禁。

## 反例

[窗口归档](windows.zip)中的 shared.patch 只在临时 C# 项目将读者键固定为 0，复现共享槽。separate 模式下原快照交付 0 次，错误格式交付 1 次，进程退出 1。Kotlin 仍通过。late.patch 让共享驱动首次释放晚于检查，两个语言均检出旧 RID 仍有效并退出 1。反例最终稳定画面与正常组逐帧相同，故同时核对回调与资源状态。临时副本以外的源文件未应用这两个补丁。

## 复验

P 指向非激活引擎目录，MONO_APP 指向官方 .NET 应用，D 指向空的输出目录。每次导出独占项目清单。

~~~sh
set -e
export GODOT_KOTLIN_WAIT_QUIET=1
python3 -Bu dev.py build-release
python3 -Bu -c 'import dev;dev.verify_worker_debug()'
python3 -B parity/check_render_router.py --logs "$D/router"
for mode in separate safe; do
  python3 -B parity/macos_video_reference.py --case xr-vrs-metal --engine "$P/ordinary" --mono-engine "$P/mono" --official-mono-app "$MONO_APP" --logs "$D/refs/mobile-$mode/xr-vrs-metal" --renderer mobile --render-thread "$mode"
done
python3 -Bu -c 'import dev;dev.export_macos();dev.export_macos(release=True);dev.verify_native_only()'
python3 -B parity/macos_launchservices.py --debug-engine "$P/debug" --release-engine "$P/release" --xr-rate-map "$D/refs" --logs "$D/apps"
E=logs/development/stable-4.8-xr-readers
(cd "$E" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/verify_xr_threads.py "$E"
~~~

两次反例分别把 macos_video_reference.SOURCE 指向应用 shared.patch 的临时参考项目，或让 driver_path 返回应用 late.patch 的临时脚本。使用 separate 模式、独立日志目录，预期驱动退出 1。

## 发布条件

[预检](preflight.log)显示有效签名身份为 0，公证配置 godot-kotlin 查询退出 69，GitHub CLI 认证检查退出 1。正式签名和公证仍需 Developer ID Application 证书及对应私钥、有效公证凭据。远端 CI 需私有仓库 Actions 读取权限。SSH 推送成功不能证明远端 CI 通过。
