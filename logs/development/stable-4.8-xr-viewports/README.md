# 4.8-stable · 两个 SubViewport 共享 XR rate map

2026-12-14，主目录 main 基线 fbbcaa44c。macOS arm64，Godot 6b1d9928d。改动限定于共享场景驱动、报告判定与离线复核。复用[同源非激活引擎及模板](../stable-4.8-shortcut-context/inputs.json)，窗口走真实 Metal Mobile，XR 接口由 Kotlin 和 C# 分别实现。

## 观察到的行为

两个独立 World3D 通过同一主接口取图，主视口显示红绿条纹，副视口显示蓝绿条纹。两个颜色目标 RID 不同。每轮只请求一次更新，同时切换到新 rate map，后续空闲帧检查没有额外纹理回调。两个目标读回后才允许释放上张图。八轮中第 4 轮仅对副视口停用 VRS，主视口仍使用半密度图。第 5 轮恢复。释放副视口并切回全密度后，主视口保留原实例，继续取图，画面与单视口全密度基线一致。

- 两路 VRS 每轮共 4 次纹理回调，单路为 2 次。锁定版本的 Forward Mobile 在选择渲染管线和获取帧缓冲时都调用 get_vrs_texture。每轮待交付查询归零。计数约束只适用于这里的锁定版本与场景。
- 副视口的完整 RGBA 必须等于单视口对应密度参考图交换红、蓝通道的结果。检查覆盖所有像素，不能用同一张主视口截图冒充两路绘制。
- 证据限定为同一设备和同一渲染线程调度两个视口。没有测量 GPU 指令是否物理并行，也没有证明跨设备并行、无同步释放、Vulkan 或真机头显行为。

## 本轮结果

- safe 和 separate 各跑 Kotlin、C#、Debug 应用、Release 应用。每次 25 张图，合计 200 张。两路画面逐像素核对通过，所有计入的窗口均未激活、前台应用和指针位置未变。两档应用均重新导出，分别通过基础交互与两种 XR 线程模式。PCK 一致，库 UUID 不同，清理计数归零。
- 官方无头 Kotlin 与 C# 对照检查注册、无设备不派发与释放。六个无头路由正常退出 0、要求设备时退出 1，清理通过。实际绘制仅在非激活构建验证。
- [前批官方模板包](../stable-4.8-xr-cancel/products.zip)各 65 个探针和九类 JVM 拒绝仅做归档复核，库摘要、UUID 和脚本哈希与本轮一致。另复核[八步无头记录](../stable-4.8-main-ci/README.md)。本轮未重跑整套 CI。

## 初次失败和反例

首次驱动以为 UPDATE_ONCE 绘制后 SubViewport 的 getter 会返回 UPDATE_DISABLED，两端各失败八次。锁定版 scene/main/viewport.cpp 的 get_update_mode 返回节点保存的设置，servers/rendering/renderer_viewport.cpp 在渲染器内部关闭单次更新。故改为验证空闲帧的实际回调数、每次交付次数、两路像素、资源有效性和关闭后的存活实例。初次失败保留在 windows.zip 的 draft 目录。

shifted 反例把副视口停用 VRS 的时机从第 4 轮改到第 6 轮。两端进程均正常退出，外层按固定时序拒绝。25 张图只有 peer-3 和 peer-5 改变。另复跑读者键冲突、工作线程遗漏撤销及旧图延迟释放三个反例。反例代码仅在临时测试副本生效。

## 窗口与日志修复

桌面变化的窗口尝试单独保留，不计入验收。macOS 监视器为后台应用增加可选的长等待模式。开启后，连续 5 秒前台应用和指针位置稳定才启动，最长等 180 秒。超时退出，不启动子进程。运行期间仍检查未激活、前台应用不变、指针不变、无超时与退出码。

apps-buffered 中，Release 的 safe 和 separate 两档都保存了 25 张图片，但应用标准输出中的 peer-7 行被 Kotlin 退出日志分成两段，只有 24 条完整记录。引擎文件日志保留全部 25 条。Godot main/main.cpp 中 application/run/flush_stdout_on_print 的默认值在 Debug 为真、Release 为假。现仅对临时导出验收项目两档同时设置为真，不改正式项目或发行模板。离线复核同时比对标准输出与引擎文件中的 25 条帧记录。

## 复验

使用[撤销测试的命令和工具路径](../stable-4.8-xr-cancel/README.md#复验)，运行 macos_launchservices.py 时同时设置 GODOT_KOTLIN_WAIT_QUIET=1 与 GODOT_KOTLIN_LONG_QUIET=1。临时反例调用本目录 windows.zip 内的 mutant.py，参数依次选 negative、late、abandoned、shifted。每组使用独立日志目录。离线核对需保留相邻的 stable-4.8-xr-cancel 与 stable-4.8-shortcut-context 证据。

~~~sh
E=logs/development/stable-4.8-xr-viewports
(cd "$E" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/verify_xr_threads.py "$E"
~~~

## 发布条件

[预检](preflight.log)显示有效签名身份 0，公证配置检查退出 69，GitHub CLI 认证检查退出 1。正式发布仍需 Developer ID Application 证书和私钥、有效的 godot-kotlin 公证配置、私有仓库 Actions 读取权限。远端 Apple Silicon CI 未核验。
