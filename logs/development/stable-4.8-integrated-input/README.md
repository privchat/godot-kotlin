# 4.8-stable 官方双档导出与后台应用交互

基线为 godot-kotlin 7b0b08bd0 加本次驱动修改，Godot 6b1d9928d，Apple M3 Max。[标准导出摘要](exports.json)和[构建、链接与探针日志](export-logs.zip)记录官方模板运行。[窗口结果](result.json)和[窗口日志、失败样本与原始帧](window-logs.zip)记录后台模板、双语对照与输入摘要。

## 官方模板

在项目主目录先运行 `python3 -B dev.py export-macos-release`，再运行 `python3 -B dev.py export-macos`。两次退出 0。第一档发现旧 Debug 对应不同输入，第二档确认当前两档项目指纹和 PCK 相同。两档各 65 个探针均为零失败，回调平衡且七项清理值归零。两份 ARM64 库 UUID 不同，链接清单无 JVM，428 个 Kotlin 源文件均跳过。应用内缺库负例由日志检查识别。未重新运行全部编辑器和调试器 CI。

## 后台模板和 C# 对照

同一份锁定源码加 macos-passive-window、macos-passive-pointer、control-stale-focus-paths、subviewport-stretch-mapping 和 render-thread-device-shutdown 五个补丁。普通及 Mono 编辑器与两种模板的源码差异逐字一致，详见归档 debug-source.patch。编译参数为 `BUILD_NAME=kotlin_passive scons platform=macos arch=arm64 target=template_debug metal=yes vulkan=no optimize=none debug_symbols=no scu_build=yes scu_limit=12 -j4`，其余分别用 template_release 和 editor，Mono 编辑器附加 module_mono_enabled=yes。

```sh
python3 -B parity/macos_input_pair.py --engine "$FIXED/Godot" --mono "$FIXED/GodotMono" \
  --official-mono-app "$MONO_APP" --logs "$OUT/pair"
python3 -B parity/macos_launchservices.py --integrated-input --debug-engine "$DEBUG" \
  --release-engine "$RELEASE" --logs "$OUT/apps"
```

- 首次 Debug 后台试跑显示落点为 (-518,276)，原检查只匹配载荷前缀。Viewport 在松手时读取目标控件的本地鼠标位置。测试现在显式指定窗口和后台设备 512，并要求目标收到 payload@20,30->50,40。只对启用后台指针的进程设置设备。
- 首轮对照的编辑器仅含子视口与停机修复，键盘导航复现失败。C# 首轮因 /var 与 /private/var 路径不同未找到脚本，观察器超时终止。改用同源补丁并在构建前解析临时目录真实路径。最终双语各两次运行退出 0。C# 使用签名验证通过的官方 .NET 应用所带 SDK，运行时为后台源码构建。
- 官方编辑器向临时项目副本加入额外驱动后导出两档后台应用。它们与标准包按档匹配绑定 UUID，两个后台包之间 PCK 一致。四次 LaunchServices 启动均注册并创建 960×540 窗口，未激活，前台与指针首尾保持不变。Metal Mobile 和 Forward+ 均通过点击、精确拖放、键盘路径失效回退、子视口边缘像素、双指交叉和取消。每窗释放 6 个 Kotlin 实例，存活 0。两档各两帧与对应后端 Kotlin、C# 帧摘要一致。输入由进程内事件注入，未操作实体鼠标或触屏。
- 两份后台包的详细导出日志均报告 3735 个未回收的 StringName，包含 Kotlin 方法名。发生在编辑器导出退出时，需单独定位。运行时清理账本不能证明导出器已清理这些名称。

## 发布条件

本次后台应用通过本机 ad hoc 签名校验。preflight.log 显示有效签名身份 0 个，公证配置 godot-kotlin 缺失（退出 69），gh 认证检查退出 1。Developer ID 发布包、Apple 公证及私有 Actions 产物仍待相应凭据。
