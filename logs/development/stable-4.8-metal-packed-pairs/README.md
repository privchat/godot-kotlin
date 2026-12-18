# 2026-12-18 · 双档包内 Metal 读回

基于 3685a2018，Apple M3 Max。使用[本地四补丁](../stable-4.8-headless-metal/patches.sha256)的 6b1d9928d 源码重编 template_debug 和 template_release。官方编辑器导出临时项目，入口使用共享 tail_pair.gd，正式项目和官方引擎未改动。C# 使用相同修正的本地 Mono 编辑器。离屏结果不覆盖官方窗口、发行证书或公证。

调用 parity/texture-async-mip-readback 下的 tail_pair.py BUILD APP LOGS 和 export_metal.py --debug DEBUG --release RELEASE --mono MONO --official-mono-app APP --logs OUT。BUILD 含[双语对照](../stable-4.8-metal-pair/README.md)所列四个程序，MONO 为 after-mono。日志和模板编译输出保存在 logs.zip。运行 python3 -B verify.py 离线检查。

两个包的 PCK 摘要相同，各排除 429 个 Kotlin 源文件。通过本地签名检查，逐次核对实际加载的模板及绑定 UUID。safe 和 separate 共四次设备运行，32 轮同值及异值末像素与修正后的 C# 输出一致，52 个 mip 用例通过。另核对计算结果、跨队列像素、设备释放、4 次在途回调退出和 2 次关闭设备的负对照。单独复跑的双语编辑器 64 轮含原始读回逻辑预期错误。
