# 4.8-stable · 窗口和导出包的纹理验收范围

2026-12-18，基线 b1b259907。窗口驱动和 LaunchServices 的 --compute-readback 入口原来只执行 13 种基础用例。现在两者与无窗口驱动均要求 13 项基础、33 项扩展及 Kotlin 对应的 46 条分级快照。同步和异步初始值、更新、旧快照、层越界、资源回收、设备关闭均逐行核对。C# 核对共同输出，不要求 Kotlin 独有的分级回调。

用[原有局部设备构建](../stable-4.8-bc/README.md)在 Apple M3 Max 运行。两种语言、两种线程模式、原始和修正算法合计 8 次启用设备的运行，每次 46 项。原始算法每次直接异步读回 40 项不符，作为负对照；修正后每次 46 项一致。Kotlin 分级快照两组均一致。另 8 次为官方普通版与 .NET 版无头无设备、局部构建显式禁用设备的对照。官方普通版 --check-only 成功解析已注入的 mouse_probe.gd。280 个删行、重复和字节数错误对照全部拒绝。

复跑设置 M 为本地构建目录，APP 为官方 .NET 应用。输出目录须不存在。

```sh
d=parity/texture-async-mip-readback
python3 -B "$d/check_package.py"
python3 -B "$d/headless_metal.py" --editor "$M/before" --mono "$M/before-mono" --official tools/Godot.app/Contents/MacOS/Godot --official-mono-app "$APP" --logs before --expect-incorrect-mips
python3 -B "$d/headless_metal.py" --editor "$M/after" --mono "$M/after-mono" --official tools/Godot.app/Contents/MacOS/Godot --official-mono-app "$APP" --logs after
python3 -B logs/development/stable-4.8-window-mips/verify.py
```

## 未验

真实窗口及安装后的双档应用尚未运行。独立登录桌面上确认使用启动保护构建后，才可声明 GODOT_KOTLIN_DEDICATED_DESKTOP=1。该声明不创建独立桌面。分别运行上述目录 run.py 和 parity/macos_launchservices.py --compute-readback，传入对应的保护引擎和模板，分别用 --render-thread safe 和 separate，核对 Mobile、Forward+、前台与指针记录。保护构建的结果不能代替官方原版窗口验收。未获得签名公证或远端 CI 新证据。
