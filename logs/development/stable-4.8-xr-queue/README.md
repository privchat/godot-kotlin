# 4.8-stable · Metal XR 连续换图与原生释放

2026-12-14，main 基线 07194ed25，macOS arm64，Godot 6b1d9928d。Kotlin 与 C# 使用同一模拟 XR 接口工作流。真实 Metal Mobile 环境使用[同源非激活引擎与模板](../stable-4.8-shortcut-context/inputs.json)。未修改官方二进制、项目清单或工具锁。

## 使用顺序与保证

在同一渲染队列上，两个不同的 SubViewport 持续绘制。每次 frame_pre_draw 在引擎排入本帧 draw 前，通过 call_on_render_thread 安排下一步。先确认上一帧的两路交付已经完成、未交付请求为零，再从两个颜色目标分别发起 texture_get_data_async，最后发布下一张图并释放旧 RID。连续 12 轮交替全密度和半密度，额外一次调用只安排末帧读回。此段不调用 force_sync、同步取图或每帧等待 GPU 完成。初始分配、此前的单帧专项、最终解绑回收仍有显式同步。

这个顺序依赖锁定版 servers/rendering/rendering_server_default.cpp 中 draw 的排队顺序、渲染线程串行执行和 RenderingDevice 的延迟销毁。只有读者不再请求旧图时才能释放旧 RID。未证明任意线程同时释放、跨设备并行、无序复用、Vulkan 或真机 XR 行为。

## 失败与证据口径

- first 中两端收到 24 张图。非透明 ViewportTexture 的背景不透明，底层 GPU 图的黑色清屏区 alpha 为 0。保留原始 RGBA，现场另按公开图像格式比对颜色。离线按单视口参考逐像素验证透明黑底、实色条纹和副视口的蓝红通道互换。
- 首次独立线程测量中，RID 已失效，但 11 个原生对象在观察期末仍可见。改为在创建 Metal 描述符和枚举对象时使用局部自动释放池，并以独立弱引用槽记录对象。该变化仅在测试扩展内，不据此认定引擎本身存在泄漏。
- 每轮独立检查旧 RID 已失效、新 RID 和保留的全密度图仍有效。弱引用只在渲染线程查询。回收后有界等待存活数降到 0。该检查覆盖原生对象生命周期，不测量 GPU 驱动堆实际返还给系统的字节数。

## 实跑与反例

- 两个线程模式 safe 和 separate 下各跑 Kotlin、C#、LaunchServices Debug 和 Release 应用。每次 25 张原有画面及 24 张异步原始图，合计 392 张。归档核对整个 PNG、解码像素、每步旧图与新图 ID、调用线程以及回收后的弱引用。两档包各次标准输出与引擎日志均有 49 条一致的画面记录。计入验收的窗口未激活，前台和指针保持不变。桌面状态变化的尝试单列排除。
- retained 临时扩展强持有第 11 张图直到扩展卸载。两端全部像素与正常组一致，末尾均报告 remaining=1，单独触发原生图仍存活断言并退出 1。另复测共享读者键、退出未撤销、延迟释放、错帧切换反例。
- 官方普通与 .NET 无头对照核对注册、无 GPU 派发及释放。六个入口的正常与缺设备拒绝分别退出 0 和 1。没有用无头测试代替真实 GPU 绘制。
- 主项目与 Kotlin 库未改动，按库摘要、脚本哈希与 UUID 复核[同库官方模板归档](../stable-4.8-xr-cancel/products.zip)中的双档各 65 个包内探针和九类 JVM 拒绝。另复核[八步无头记录](../stable-4.8-main-ci/README.md)。本次重跑了双档非激活模板的导出和窗口测试，没有重跑整套 CI。
- draft 保留测试扩展编译时发现未处理参数的错误。first 保存首轮运行，second 和 weak 是主线程与独立线程开发记录，外层仍按旧帧数检查。仅 refs 和 apps 中通过更新后完整检查的结果用于正例。

## 复核

沿用[双视口命令](../stable-4.8-xr-viewports/README.md#复验)，对编辑器和导出应用均设置 GODOT_KOTLIN_WAIT_QUIET=1 和 GODOT_KOTLIN_LONG_QUIET=1。windows.zip 包含正式探针、测试扩展源码、各组原始日志与反例脚本。反例使用本批 mutant.py，额外参数 retained 在临时目录内重新构建增加强引用的 Metal 测试扩展。

~~~sh
E=logs/development/stable-4.8-xr-queue
(cd "$E" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/verify_xr_threads.py "$E"
~~~

## 发布条件

[预检](preflight.log)有效签名身份 0，公证配置检查退出 69，GitHub CLI 认证退出 1。正式签名及公证需 Developer ID Application 证书与私钥和可用的 godot-kotlin 公证配置。Apple Silicon 远端 CI 尚缺私有仓库 Actions 读取授权。
