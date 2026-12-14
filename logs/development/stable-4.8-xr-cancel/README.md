# 4.8-stable · XR 读者退出与拒绝请求撤销

2026-12-14，主目录 main，起点 adbdcbd17。锁定 Godot 6b1d9928d。官方普通版和 .NET 版用于无头对照，非激活编辑器和应用模板来自[同源构建](../stable-4.8-shortcut-context/inputs.json)。使用模拟 XR 接口和真实 Metal Mobile 设备，不要求头显。

## 何时撤销

[示例](../../../binding/src/scripts/kotlin/kotlin_xr_rate_map.kt)和 [C# 对照](../../../parity/csharp-reference/scripts/XrRateMapReference.cs)均以调用线程保存格式查询对应的借用快照。读者确定不再取纹理时，在原线程调用 `cancel_rate_map_query()`。只有确实移除本线程记录时才返回 true。不能在查询和仍将到来的纹理回调之间撤销，不能用它释放或替换 GPU 资源。取消是显式操作，不会自动发现异常终止的线程。

- 真实渲染器拒绝格式后，[驱动](../../../parity/xr-vrs-metal/probe.gd)先禁用该视口的 VRS 并同步，阻止新查询，再在渲染线程撤销。另一次在并发发布不兼容格式后执行。两轮待交付数均为 1 → 0，重复撤销返回 false。独立渲染模式下从主线程尝试撤销也返回 false。两张原生图仍有效，启用后可继续绘制。
- 工作线程在真实渲染器查询和取纹理之间发布配置，完成自身交付后留下最后一次查询，退出前在 finally 中撤销。原读者仍交付一次原图，错误格式交付零次。八轮换图后解绑接口，未交付数归零。原生 RID 仍由所有者在绘制与同步后回收。

## 本次实跑

- 两种线程模式 safe、separate 下，Kotlin、C# 和经 LaunchServices 启动的 Debug、Release 非激活应用各 16 帧，合计 128 帧一致。验收样本均未激活窗口，前台应用及系统指针位置不变。两档应用另通过基础交互。官方无头双语仅检查接口注册、无设备时不派发与释放。六个路由均正常退出 0，要求设备时退出 1，清理计数归零。
- 重新编译部署两档，官方模板各运行 65 个包内探针。Debug 首次比较识别到上次 Release 并跳过，Release 重导出时完成跨档核对。两档 PCK SHA-256 均为 `2684e1a95186de1926acf918143a19d336b8ec13c2374585cbda54facc0c25e8`，不含 429 个 Kotlin 源文件。Worker 三个正例及捕获拒绝通过，九类 JVM 输入均拒绝，恢复后通过，两库未链接 JVM。
- [八步全量验收](../stable-4.8-main-ci/README.md)本次离线复核，未将此前 36 个对照探针计入本轮实跑。

## 反例

windows.zip 保存三个临时反例的差异和原始输出，均使用 separate。三种反例的 C# 16 张稳定帧都与正常组相同，依靠行为断言检出错误。

| 改动 | 结果 |
|---|---|
| abandoned 省略工作线程撤销 | 原图仍交付一次，但第二轮请求为 2 → 1，解绑后仍有残留。C# 退出 1，Kotlin 退出 0。 |
| negative 将 C# 读者键固定为 0 | 主线程两次错误撤销别人的请求，错误格式交付一次，C# 退出 1，Kotlin 退出 0。 |
| late 首张旧图延迟释放 | 两端都检出旧 RID 仍有效，退出 1。 |

## 复验

沿用[双读者验收命令](../stable-4.8-xr-readers/README.md#复验)，输出目录须为空。要复现反例，从 windows.zip 解出 mutant.py 至临时目录，在仓库根目录设置 PYTHONPATH=parity，分别以 negative、abandoned、late 为首参数调用该脚本，后接相同的 macos_video_reference.py 参数，指定独立日志目录与 separate。每次外层预期退出 1。未修改正式 C# 参考或项目清单。

~~~sh
E=logs/development/stable-4.8-xr-cancel
(cd "$E" && shasum -a 256 -c SHA256SUMS)
python3 -B parity/verify_xr_threads.py "$E"
~~~

## 发布条件

[预检](preflight.log)显示有效签名身份 0，公证配置检查退出 69，GitHub CLI 认证退出 1。需要 Developer ID Application 证书及私钥、可用的 godot-kotlin 公证配置和私有仓库 Actions 读取权限。正式签名、公证、远端 Apple Silicon CI、实体输入、多 GPU 消费者并行绘制、无同步回收、Vulkan 和真机 XR 均不在此次通过范围。
