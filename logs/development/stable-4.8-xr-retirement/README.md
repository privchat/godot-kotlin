# Godot 4.8-stable · 活跃视口中的 Metal XR 纹理退役

2026-12-14，main 基线 5ca977358，Apple M3 Max。官方普通版和 .NET 版 6b1d9928d 执行无头对照。渲染窗口和应用采用[同源非激活构建](../stable-4.8-shortcut-context/inputs.json)。模拟 XR 主接口，真实 Metal Mobile 设备。

## 应用侧资源所有权

[共享场景](../../../parity/xr-vrs-metal/probe.gd)负责资源生命周期。Kotlin 和 C# 脚本借用 RID，配置被替换本身不足以证明旧纹理可以释放。此前仅在移除视口后回收。本次按以下顺序保持同一视口持续渲染。

1. 在渲染线程导入新的原生 rate map，保留当前纹理。确认两者均有效、新句柄未使用已退役的值。
2. 在主线程发布新格式和 RID。等待新一帧绘制结束，调用 RenderingServer.force_sync，核对新配置已经在分配设备的线程收到纹理回调。缺少交付就停止轮换。
3. 在渲染线程释放上一张纹理，逐个查询全部历史 RID 已失效。当前图与独立全密度图必须仍然有效。这里证明的是 RenderingDevice 句柄失效，不承诺物理显存立即回收。
4. 连续八轮在全密度和半密度间切换。每次等待六帧并核对条纹图、视口实例和 XR 主接口。之后继续测试空 RID、撤销主接口和最终释放。仅覆盖一个同步的渲染读者，不推断多读者、无同步释放、Vulkan 或实体头显。

## 结果与反例

[窗口及无头日志、截图和反例补丁](windows.zip)记录 safe 和 separate 两种模式。Kotlin、C#、Debug 应用、Release 应用各跑两个模式，各 16 帧，共 128 帧。同一步骤的 PNG 和原始像素摘要一致。八次运行各有八条连续的旧、新 RID 记录，线程与分配和清理线程一致，无绑定中删除的警告。两个应用另经 LaunchServices 验证基础交互。全部 14 个窗口进程均未激活，前台应用和指针位置保持不变。

- late 的临时共享脚本在首次检查之后才释放旧 RID。两边截图都与通过组一致，均报告一次 stale RID revived 并退出 1，随后完成清理。
- negative 的临时 C# 脚本在交付时重新读取当前配置。错误交付一次，C# 退出 1，Kotlin 退出 0。两组反例的官方无头进程均正常退出 0，未触发 GPU 回调。
- 官方无头路由六个场景正常退出 0，要求 GPU 时均退出 1，清理计数归零。两档专项应用重新导出并运行。离线核对[同一绑定的官方导出和 Native 门禁](../stable-4.8-worker-debug/README.md)中的 UUID、部署摘要、130 个包内场景与 9 项 JVM 拒绝。未重跑全量 CI。

## 复验

P 指向非激活引擎目录，MONO_APP 指向官方 .NET 应用，D 指向空目录。沿用已匹配的双档绑定。

~~~sh
set -e
export GODOT_KOTLIN_WAIT_QUIET=1
python3 -B parity/check_render_router.py --logs "$D/router"
for mode in separate safe; do
  python3 -B parity/macos_video_reference.py --case xr-vrs-metal --engine "$P/ordinary" --mono-engine "$P/mono" --official-mono-app "$MONO_APP" --logs "$D/refs/mobile-$mode/xr-vrs-metal" --renderer mobile --render-thread "$mode"
done
python3 -B parity/macos_launchservices.py --debug-engine "$P/debug" --release-engine "$P/release" --xr-rate-map "$D/refs" --logs "$D/apps"
E=logs/development/stable-4.8-xr-retirement
(cd "$E" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/verify_xr_threads.py "$E"
~~~

如需重建反例，仅对临时副本应用归档内的 XrRateMapReference.patch 或 late.patch。分别将 macos_video_reference.SOURCE 指向替换后的参考项目，或让 driver_path 返回临时共享脚本。使用 separate 模式、独立输出目录，两个反例驱动均应退出 1。

## 发布条件

[本机检查](preflight.log)有效签名身份为 0，公证配置 godot-kotlin 查询退出 69，GitHub CLI 认证退出 1。Developer ID Application 证书和私钥、公证凭据与私有仓库 Actions 读权限仍待提供。应用完整性检查不包含正式签名公证或远端 CI。
