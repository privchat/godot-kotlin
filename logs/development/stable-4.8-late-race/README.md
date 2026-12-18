# P0-02 · 打开请求派发前的文件替换

基线 5000463bb，macOS arm64，Godot 4.8-stable。测试仅改临时项目。在发出请求前替换 debug_store.kt，添加一行注释，声明由 29 移到 30。LATE_OPEN 表示派发请求，实际落点取自 CodeEdit。

- late-clean 与 late-production 分别是原始源码和上批补丁的本地构建。两者都误跳 29，退出 1。30 帧后标签、Script、磁盘摘要一致，均已不同于定位时文本。
- late-fixed 在打开请求中携带原文本，接收时比较 Script 和磁盘，出现新标签也拒绝。22 秒内没有跳转，调用方草稿和替换后的文件均保留。未改变调试器跳转和已打开标签的信号。
- late-official 为未修改官方版正常导航，late-early 为上批宿主加载后替换，late-control 为本次无钩子构建。官方版未注入竞态。接收端校验后到应用光标间仍非原子操作。

按[宿主构建步骤](../stable-4.8-tab-race/README.md)分别在干净引擎、5000463bb 补丁、当前补丁上叠加 hooks.zip 内对应的 clean、production、snapshot 测试补丁。每份宿主在项目根执行以下第一条，移除钩子重编后执行第二条。早期替换参见[上一批](../stable-4.8-disk-race/README.md)。

```sh
python3 -Bu parity/editor_dirty_property_navigation.py --case closed --control-engine "$HOST" --late-swap --log-dir "$OUT"
python3 -Bu parity/editor_dirty_property_navigation.py --control-engine "$CLEAN_HOST" --case closed --case dirty --case saved --case dirty-alias --case dirty-cycle --log-dir "$CONTROL"
python3 logs/development/stable-4.8-late-race/verify.py
```
