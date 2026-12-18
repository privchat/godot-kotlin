# P0-02 · 目标标签在资源加载期间被改写

2026-12-19，基线 8fe65ee7c，本地 Godot 4.8-stable 6b1d9928d macOS arm64 无头宿主。补丁可选，官方二进制未变。测试在主线程同步模拟重入，不代表磁盘并发写入已解决。

- red 在 ResourceLoader::load 返回后、发出打开信号前向未保存目标插入一行。原版逻辑打开旧行 43，声明已移到 44，故退出 1。旧日志的 expected=43 是改写前的基准。
- final 在调用方光标移动之前记录 Kotlin 目标编辑器身份和文本。加载后复查，拒绝旧行 43，后续重新解析只放行 44。两个缓冲区均保留，磁盘未变。
- clean-control 移除写入及日志钩子后重编。未保存、已保存、类型收窄、别名、循环别名五组通过。已核对补丁应用结果与实测无钩子源码逐字节相同。

在三份本地引擎源码副本上分别应用 hooks.zip 内 before.patch、仓库 patches/godot-4.8-stable/kotlin-navigation-tab.patch 后叠加 trace.patch、仅仓库补丁。每份运行 BUILD_NAME=kotlin_passive scons platform=macos arch=arm64 target=editor metal=yes vulkan=no optimize=none debug_symbols=no scu_build=yes scu_limit=12 -j4。以下变量分别指向三个引擎可执行文件。

```sh
python3 -B parity/editor_dirty_property_navigation.py --case dirty --race-engine "$BASELINE" --log-dir binding/build/race-proof/red
python3 -B parity/editor_dirty_property_navigation.py --case dirty --race-engine "$PROBED" --log-dir binding/build/race-proof/final
python3 -B parity/editor_dirty_property_navigation.py --case dirty --case saved --case dirty-smart --case dirty-alias --case dirty-cycle --control-engine "$CONTROL" --log-dir binding/build/race-proof/clean-control
python3 -B logs/development/stable-4.8-tab-race/verify.py
```
