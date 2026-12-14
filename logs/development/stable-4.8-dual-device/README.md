# Godot 4.8-stable · Metal 双队列交接与后台窗口

2026-12-14，Apple M3 Max，项目基线 ac0790627。使用[上一轮同源非激活构建](../stable-4.8-word-hover/inputs.json)的普通版与 .NET 版以及 Debug 和 Release 模板。引擎锁为 6b1d9928d。官方无头程序仅验证没有渲染设备时的拒绝路径。

## 可复用的交接顺序

1. 两个脚本宿主各自创建本地 RenderingDevice。通过 DRIVER_RESOURCE_COMMAND_QUEUE 确认非零且互异，通过 DRIVER_RESOURCE_LOGICAL_DEVICE 确认共用同一个 Metal 设备。跨设备不传原生句柄，各自仅操作本地 RID。
2. 生产端创建 RGBA8 颜色附件。接收端在生产端仍存活时用 texture_create_from_extension 导入相同格式、尺寸和用途的纹理，核对返回的原生纹理句柄一致。锁定源码的 Metal 驱动在同格式导入时保留对象引用。
3. 两端分别画红蓝和绿蓝双色图。两次 submit 都在首次 sync 之前。生产端同步并核对像素，销毁其资源和设备。接收端暂未调用 sync，随后核对自身绿蓝图并改画黄蓝图。先前导入的生产端纹理仍须完整读出红蓝图。用该纹理重建帧缓冲，重绘成品红与蓝，核对后释放。交换 37×31 和 59×31 的生产顺序再做一次。
4. 新增驱动共用 GDScript 录制绘制命令。Kotlin/Native 和 C# 各自负责创建、关闭及重复关闭拒绝，并运行原有双语计算读回。最后核对共享设备仍在。该顺序只证明独立队列在应用层同时有未等待的提交，未测量 GPU 指令物理重叠。跨队列访问同一纹理前已等待生产端完成，不支持无同步并发写入。

## 实测

- Metal Mobile 与 Forward+ 各跑 safe 和 separate。Kotlin、C#、Debug 和 Release 四条路径共 16 个窗口，32 次交接、160 次 RGBA 读回全部匹配。每张图前 17 列为指定颜色，其余为蓝色。离线脚本独立重算每行 RGBA 十六进制文本及完整图像摘要。
- 两档应用经 LaunchServices 启动，核对单击、拖放、菜单、连线、纹理、回调计数及清理。每种线程模式内两档 PCK 相同，库 UUID 不同。包内使用本地签名。接受的窗口均记录未激活、前台未变、指针未变及退出 0。safe 下 Debug 有两次桌面变化，未计入通过数，原始日志保留在 attempt 子目录。
- 使用官方普通版与 .NET 无头程序共四次拒绝检查。此前的[官方 36 个探针与 209 组对照及 130 个包内场景](../stable-4.8-inspector-math/README.md)和[全量 CI](../stable-4.8-main-ci/README.md)按原批次保留。本轮新增验收驱动，未修改产品库。没有验证跨物理 GPU、XR rate map 跨队列、Vulkan 或头显。

## 复验

项目根目录下使用同源非激活构建。为每次运行提供新的输出目录，官方 .NET 应用路径指向已校验的 Godot_mono.app。

```sh
e=logs/development/stable-4.8-dual-device
(cd "$e" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/compute-readback/verify_dual.py "$e"
set -e
export GODOT_KOTLIN_WAIT_QUIET=1 GODOT_KOTLIN_LONG_QUIET=1
for mode in safe separate; do
  python3 -B parity/compute-readback/run.py --engine "$EDITOR" --mono-engine "$MONO" --official-mono-app "$OFFICIAL_APP" --logs "$OUT/pair-$mode" --render-thread "$mode" --dual-draw
  python3 -B parity/macos_launchservices.py --debug-engine "$DEBUG" --release-engine "$RELEASE" --compute-readback --render-thread "$mode" --logs "$OUT/apps-$mode"
done
```

## 发布条件

本机 [预检](preflight.log) 显示有效签名身份为 0，公证配置 godot-kotlin 查询退出 69，GitHub CLI 认证查询退出 1。正式签名需 Developer ID Application 证书和私钥，公证需有效凭据，Apple Silicon 远端 CI 需私有仓库 Actions 读取授权。
