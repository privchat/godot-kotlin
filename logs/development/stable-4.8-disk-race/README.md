# P0-02 · 未打开脚本的磁盘替换

2026-12-19，基线 ed87a6549，macOS arm64 Godot 4.8-stable。官方未改动版正常打开第 29 行。只在测试项目内，加载后用 rename 替换目标，前置一行注释。旧本地宿主仍打开 29，修正版拒绝 29 且未切换标签。两者均保留调用方草稿和外部替换后的完整文件。替换组 disk_preserved 指与预期新文件一致。移除钩子后本地五组通过。

可选补丁对未打开的 Kotlin 目标比较调用方移动前的磁盘文本、加载的 Script 源码和发信号前重读的磁盘文本。已有标签仍以编辑缓冲区为准。不能排除最后读取之后的写入，未修改官方二进制。测试只覆盖加载完成到发送打开信号前的替换。

沿用[标签竞态构建方法](../stable-4.8-tab-race/README.md)。旧版使用 ed87a6549 的 kotlin-navigation-tab.patch 叠加 hooks.zip 中 disk-before.patch，新版使用本批同名补丁叠加 disk.patch，无钩子版仅使用本批补丁。以下命令均在项目根运行，旧版注入预期失败。

```sh
python3 -B parity/editor_dirty_property_navigation.py --case closed --log-dir binding/build/race-proof/disk-official
python3 -B parity/editor_dirty_property_navigation.py --case closed --control-engine "$BEFORE" --disk-swap --log-dir binding/build/race-proof/disk-red
python3 -B parity/editor_dirty_property_navigation.py --case closed --control-engine "$AFTER" --disk-swap --log-dir binding/build/race-proof/disk-final
python3 -B parity/editor_dirty_property_navigation.py --control-engine "$CLEAN" --case closed --case dirty --case saved --case dirty-alias --case dirty-cycle --log-dir binding/build/race-proof/disk-clean
python3 -B logs/development/stable-4.8-disk-race/verify.py
```
