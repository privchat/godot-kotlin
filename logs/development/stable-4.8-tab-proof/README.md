# P0-01 · 未保存脚本与未知标签

2026-12-19，macOS arm64，基线 bcc2bfcba。官方 Godot 4.8-stable、本地对照和子类宿主各通过九项。三个宿主的 SHA-256 见 hosts.txt。只改测试驱动，不改产品或发布包。

将 chain_base.kt 的编辑缓冲区改为声明 tabProof，磁盘内容保持不变。另一标签通过别名 tabProbe 请求补全。官方与本地对照都派发给编译器并仅返回 tabProbe。测试宿主仅为此路径创建继承 ScriptTextEditor 的 ProbeScriptTab，仍有实际 CodeEdit 和脏文本。此时未派发该前缀，五秒内无候选，两份缓冲区不变。恢复并关闭依赖后普通候选可用，退出后核对所有输入文件。仅未知类拒绝使用自定义宿主，不计为官方版可注册第三方标签，也不证明桌面交互。

在本地对照引擎源码副本内应用 host.zip 的 probe.patch 后执行以下构建命令。build.log 为实际增量构建记录。

```sh
BUILD_NAME=kotlin_passive scons platform=macos arch=arm64 target=editor metal=yes vulkan=no optimize=none debug_symbols=no scu_build=yes scu_limit=12 -j4
```

在仓库根目录复跑。

```sh
b=binding/build/tab-proof
python3 -Bu parity/editor_source_root_completion.py --case tab-type --log-dir "$b/final/official"
python3 -Bu parity/editor_source_root_completion.py --case tab-type --tab-host binding/build/metal-dec18/passive/roundtrip/removal/engine/bin/godot.macos.editor.arm64 --tab-control --log-dir "$b/final/control"
python3 -Bu parity/editor_source_root_completion.py --case tab-type --tab-host "$b/engine/bin/godot.macos.editor.arm64" --log-dir "$b/final/local"
python3 -B logs/development/stable-4.8-tab-proof/verify.py
```
