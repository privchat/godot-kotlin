# Godot 4.8-stable · XR 密度图在 Metal 队列间的交接

2026-12-14，main 基线 ebe647bec，Apple M3 Max。锁定 Godot 6b1d9928d，使用[同源非激活编辑器与模板](../stable-4.8-word-hover/inputs.json)。本轮只改验收驱动与测试扩展。XR 接口由 Kotlin 或 C# 脚本模拟，主视口、原生 MTLRasterizationRateMap、第二个 RenderingDevice 和 GPU 绘制均实跑。

## 交接与释放

1. 两个 XR 视口交替全密度与半密度并连续换图。主设备在渲染线程取得两张仍存活的原生对象句柄。完成交付前保持源 RID 有效。
2. 通过 force_sync 交接句柄。独立本地设备必须具有同一 Metal 设备和不同的非空命令队列。按相同格式、尺寸和附件用途重新导入，逐张核对原生对象身份。两个设备各自管理 RID，不跨设备使用对方的 RID。
3. 从主视口移除接口、销毁视口并释放源 RID，检查源 RID 均已失效。渲染线程每帧读取弱引用数，至少经过九帧，确认只剩这两张原生图。此时第二条队列才开始使用导入附件绘制，逐张读回，释放本地 RID 及设备。最后弱引用数必须归零。
4. 该顺序验证同步交接和延迟回收。未验证跨物理 GPU、无同步写入、两条队列在硬件上的执行时间重叠、Vulkan 或真机头显。底层驱动采用锁定源码的 Metal 引用持有语义，其他后端不得直接套用。

## 像素验证

顶点着色器传递逻辑横坐标，片元着色器在逻辑第 224 列切换红绿。测试扩展对 Metal 报告的物理采样中心调用 mapPhysicalToScreenCoordinates，独立取得有效宽度和颜色边界。按该几何逐像素生成期望图，再核对读回数据、标准输出摘要和归档 PNG。离线脚本额外固定本机实测值，不把 M3 Max 的取整规则推及其他 GPU。

| 密度 | 有效宽度 | 红色列数 | 绿色列数 |
|---|---|---|---|
| 全密度 | 320 | 224 | 96 |
| 右半区降密度 | 256 | 194 | 62 |

首次使用 gl_FragCoord 读取物理横坐标，两张图的边界均落在 224。改为插值逻辑坐标后，半密度边界为 194，仍与按名义比例计算的 192 不符。归档 physical 与 uv 分别保留这两轮双语失败，四次均退出 1。最终采样依据来自 Metal 原生 API。

## 实跑证据

- refs 和 apps 中的 Metal Mobile 采用 safe、separate 两种线程模式。Kotlin、C#、LaunchServices Debug 和 Release 共八个窗口，每个核对 49 张主设备图及两张本地设备图，合计 408 张。采纳的窗口均未激活，前台和系统指针未变。发生桌面变化的尝试另存，未计入通过数。
- 两种模式分别运行官方普通版与 .NET 无头对照，四次均验证注册、无 GPU 派发和释放。双档应用核对本地签名、引擎和绑定库身份、相同 PCK、不同库 UUID、回调释放与实际窗口。此前的[官方双档 130 个场景及 C# 套件](../stable-4.8-inspector-math/README.md)和[全量 CI](../stable-4.8-main-ci/README.md)保留原批次，本轮未重跑整套 CI。

## 复核

在项目根目录使用 Python 和 Pillow。再次实跑请设置同源非激活引擎、模板、官方 .NET 应用和新输出目录。

```sh
set -e
e=logs/development/stable-4.8-xr-dual
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/verify_xr_dual.py "$e"
python3 -B parity/verify_xr_threads.py logs/development/stable-4.8-xr-queue
export GODOT_KOTLIN_WAIT_QUIET=1 GODOT_KOTLIN_LONG_QUIET=1
for mode in safe separate; do
  python3 -Bu parity/macos_video_reference.py --case xr-vrs-metal --engine "$EDITOR" --mono-engine "$MONO" --official-mono-app "$MONO_APP" --logs "$OUT/refs/mobile-$mode/xr-vrs-metal" --renderer mobile --render-thread "$mode"
done
python3 -Bu parity/macos_launchservices.py --debug-engine "$DEBUG" --release-engine "$RELEASE" --xr-rate-map "$OUT/refs" --logs "$OUT/apps"
```

## 发布条件

[预检](preflight.log)显示有效签名身份 0，公证配置 godot-kotlin 查询退出 69，GitHub CLI 认证查询退出 1。分发签名需 Developer ID Application 证书与私钥，公证需有效配置，Apple Silicon 远端 CI 需私有仓库 Actions 读取授权。
